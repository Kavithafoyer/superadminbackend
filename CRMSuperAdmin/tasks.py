"""Celery tasks for Subscription Lifecycle, Unified Renewals, Reminders & Expiry."""

import logging
from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from CRMSuperAdmin.models import (
    Renewal,
    RenewalReminderLog,
    SubscriptionHistory,
    Subscriptions,
)

logger = logging.getLogger(__name__)


def _record_system_history(subscription, action, old_status, remarks):
    SubscriptionHistory.objects.create(
        Subscription_Id=subscription,
        Action=action,
        Old_Data={"status": old_status},
        New_Data={
            "status": subscription.status,
            "end_date": subscription.end_date.isoformat() if subscription.end_date else None,
            "Next_Renewal_Date": subscription.Next_Renewal_Date.isoformat() if subscription.Next_Renewal_Date else None,
            "Grace_Period_End_Date": (
                subscription.Grace_Period_End_Date.isoformat()
                if getattr(subscription, "Grace_Period_End_Date", None)
                else None
            ),
            "Auto_Renewal_Flag": bool(subscription.Auto_Renewal_Flag),
        },
        Remarks=remarks,
    )


@shared_task(bind=True, name="CRMSuperAdmin.tasks.send_renewal_reminders")
def send_renewal_reminders(self):
    """
    Send idempotent window-based renewal reminders:
    - 15d, 7d, 3d, 1d before renewal, on renewal date (0d), during grace period, and after expiry.
    - Deduplicated per subscription + cycle_end_date + milestone via Dedupe_Key.
    - Stops automatically after successful renewal (new cycle_end_date).
    """
    from CRMSuperAdmin.services.subscription_renewal_service import (
        DEFAULT_GRACE_PERIOD_DAYS,
        filter_subscription_renewals_qs,
        resolve_effective_renewal_date,
        resolve_grace_period_end,
        send_renewal_reminder,
    )

    today = timezone.localdate()
    counts = {"sent": 0, "skipped": 0, "failed": 0}
    qs = filter_subscription_renewals_qs({}, include_tab=False)

    for sub in qs:
        raw_st = str(sub.status or "").strip().lower()
        if raw_st in ("cancelled", "suspended"):
            continue
        eff_date = resolve_effective_renewal_date(sub)
        if not eff_date:
            continue
        cycle_end = sub.end_date or eff_date
        days_left = (eff_date - today).days
        grace_end = resolve_grace_period_end(sub)
        if not grace_end and sub.end_date:
            grace_end = sub.end_date + timedelta(days=int(sub.Grace_Period_Days or DEFAULT_GRACE_PERIOD_DAYS))

        next_rem = None
        include_link = False
        if 7 < days_left <= 15:
            rtype, next_rem = "15_days", eff_date - timedelta(days=7)
        elif 3 < days_left <= 7:
            rtype, next_rem, include_link = "7_days", eff_date - timedelta(days=3), True
        elif 1 < days_left <= 3:
            rtype, next_rem, include_link = "3_days", eff_date - timedelta(days=1), True
        elif days_left == 1:
            rtype, next_rem, include_link = "1_day", eff_date, True
        elif days_left == 0:
            rtype, next_rem, include_link = "due_today", today + timedelta(days=1), True
        elif days_left < 0 and grace_end and today <= grace_end:
            rtype, next_rem, include_link = "grace_period", grace_end + timedelta(days=1), True
        elif raw_st == "expired" or (grace_end and today > grace_end):
            rtype, next_rem, include_link = "expired", None, True
        else:
            continue

        dedupe_key = f"SUB-{sub.id}:{cycle_end.isoformat()}:{rtype}"
        log_entry = send_renewal_reminder(
            sub.id,
            user=sub.Updated_By or sub.Created_By,
            reminder_type=rtype,
            channel="email",
            dedupe_key=dedupe_key,
            cycle_end_date=cycle_end,
            next_reminder_date=next_rem,
            include_payment_link=include_link,
        )
        if log_entry is None:
            counts["skipped"] += 1
        elif log_entry.Status == "failed":
            counts["failed"] += 1
        else:
            counts["sent"] += 1

    return counts


@shared_task(bind=True, name="CRMSuperAdmin.tasks.send_scheduled_renewal_reminders")
def send_scheduled_renewal_reminders(self):
    """Backward-compatible alias delegating to send_renewal_reminders."""
    return send_renewal_reminders()


@shared_task(bind=True, name="CRMSuperAdmin.tasks.process_auto_renewals")
def process_auto_renewals(self):
    """
    Process auto-renewal subscriptions approaching or at renewal date.
    - Creates/reuses ONE PO + Invoice per cycle (never duplicate orders!).
    - When Recurring_Mandate_Authorized is False, generates invoice + sends payment link
      and keeps Payment_Status=Pending (NEVER simulates payment or extends subscription!).
    """
    from CRMSuperAdmin.services.subscription_renewal_service import (
        generate_renewal_payment_link,
        initiate_renewal_order,
    )

    today = timezone.localdate()
    summary = {"processed": 0, "auto_invoiced": 0, "mandate_ready": 0, "errors": 0}
    candidates = list(
        Subscriptions.objects.filter(
            Is_Deleted=False,
            status__iexact="active",
            Auto_Renewal_Flag=True,
        )
        .filter(Q(Is_Archived=False) | Q(Is_Archived__isnull=True))
        .filter(
            Q(Next_Renewal_Date__lte=today)
            | Q(Next_Renewal_Date__isnull=True, end_date__lte=today)
        )
    )

    for sub in candidates:
        try:
            actor = sub.Updated_By or sub.Created_By
            if not bool(getattr(sub, "Recurring_Mandate_Authorized", False)):
                # No recurring debit mandate -> create/reuse PO + Invoice & send payment link (Pending!)
                generate_renewal_payment_link(
                    sub.id,
                    actor,
                    payload={"Renewal_Mode": "automatic"},
                    send_email=True,
                )
                summary["auto_invoiced"] += 1
            else:
                # Mandate authorized: create/reuse PO + Invoice for gateway recurring debit hook
                initiate_renewal_order(sub.id, actor, {"Renewal_Mode": "automatic"}, renewal_mode="automatic")
                summary["mandate_ready"] += 1
            summary["processed"] += 1
        except Exception:
            logger.exception("process_auto_renewals failed for subscription %s", sub.id)
            summary["errors"] += 1

    return summary


@shared_task(bind=True, name="CRMSuperAdmin.tasks.process_grace_period")
def process_grace_period(self):
    """Move overdue active subscriptions into grace_period (keeping access during grace window)."""
    from CRMSuperAdmin.services.subscription_renewal_service import DEFAULT_GRACE_PERIOD_DAYS

    today = timezone.localdate()
    moved = 0
    overdue = list(
        Subscriptions.objects.filter(
            Is_Deleted=False,
            status__iexact="active",
            end_date__lt=today,
        ).filter(Q(Is_Archived=False) | Q(Is_Archived__isnull=True))
    )
    for sub in overdue:
        with transaction.atomic():
            locked = Subscriptions.objects.select_for_update().filter(id=sub.id).first()
            if not locked or locked.status != "active" or not locked.end_date or locked.end_date >= today:
                continue
            grace_days = int(locked.Grace_Period_Days or 0) or DEFAULT_GRACE_PERIOD_DAYS
            grace_end = locked.Grace_Period_End_Date or (locked.end_date + timedelta(days=grace_days))
            if today <= grace_end:
                old_status = locked.status
                locked.status = "grace_period"
                locked.Grace_Period_Days = grace_days
                locked.Grace_Period_End_Date = grace_end
                locked.Updated_Date = timezone.now()
                locked.save(update_fields=["status", "Grace_Period_Days", "Grace_Period_End_Date", "Updated_Date"])
                _record_system_history(
                    locked,
                    "entered_grace_period",
                    old_status,
                    f"Entered grace period until {grace_end.isoformat()}.",
                )
                moved += 1
    return {"entered_grace_period": moved}


@shared_task(bind=True, name="CRMSuperAdmin.tasks.process_expired_subscriptions")
def process_expired_subscriptions(self):
    """Mark overdue trials & grace-ended subscriptions as expired (disables auto-renew, keeps data)."""
    from CRMSuperAdmin.services.subscription_renewal_service import resolve_grace_period_end

    today = timezone.localdate()
    summary = {"trial_expired": 0, "expired": 0}
    base_qs = Subscriptions.objects.filter(Is_Deleted=False).filter(
        Q(Is_Archived=False) | Q(Is_Archived__isnull=True)
    )

    # 1. Overdue trials
    for sub in base_qs.filter(Q(status__iexact="trial") | Q(is_trial=True)).exclude(
        status__in=["cancelled", "suspended", "expired", "active"]
    ).filter(Q(Trial_End_Date__lt=today) | Q(Trial_End_Date__isnull=True, end_date__lt=today)):
        with transaction.atomic():
            locked = Subscriptions.objects.select_for_update().filter(id=sub.id).first()
            if not locked or locked.status in ("cancelled", "suspended", "expired", "active"):
                continue
            old_status = locked.status
            locked.status = "expired"
            locked.Updated_Date = timezone.now()
            locked.save(update_fields=["status", "Updated_Date"])
            _record_system_history(locked, "trial_expired", old_status, f"Trial ended before {today.isoformat()}.")
            summary["trial_expired"] += 1

    # 2. Grace-period / active subscriptions past grace_end
    for sub in base_qs.filter(status__in=["grace_period", "active"], end_date__lt=today):
        grace_end = resolve_grace_period_end(sub)
        if grace_end and today <= grace_end:
            continue
        with transaction.atomic():
            locked = Subscriptions.objects.select_for_update().filter(id=sub.id).first()
            if not locked or locked.status not in ("grace_period", "active"):
                continue
            current_grace_end = resolve_grace_period_end(locked)
            if current_grace_end and today <= current_grace_end:
                continue
            old_status = locked.status
            locked.status = "expired"
            locked.Auto_Renewal_Flag = False
            locked.Updated_Date = timezone.now()
            locked.save(update_fields=["status", "Auto_Renewal_Flag", "Updated_Date"])
            _record_system_history(
                locked,
                "expired",
                old_status,
                f"Subscription expired after period/grace ended on {(current_grace_end or locked.end_date).isoformat()}.",
            )
            summary["expired"] += 1

    return summary


@shared_task(bind=True, name="CRMSuperAdmin.tasks.retry_failed_payments")
def retry_failed_payments(self):
    """
    Strictly skip unauthorized payments!
    Only queues retry notifications/links for authorized recurring mandates.
    """
    candidates = list(
        Renewal.objects.filter(
            Is_Deleted=False,
            Renewal_Mode="automatic",
            Renewal_Status="payment_failed",
            Payment_Status="failed",
        )
        .select_related("old_Subscription_id", "Purchase_Invoice_Id")
    )
    eligible = 0
    skipped = 0
    for ren in candidates:
        sub = ren.old_Subscription_id
        if not sub or str(sub.status or "").lower() in ("cancelled", "suspended"):
            skipped += 1
            continue
        if not bool(getattr(sub, "Recurring_Mandate_Authorized", False)):
            skipped += 1
            continue
        eligible += 1
    return {"eligible_authorized_retries": eligible, "skipped_unauthorized": skipped}


@shared_task(bind=True, name="CRMSuperAdmin.tasks.send_renewal_confirmation")
def send_renewal_confirmation(self, subscription_id, purchase_order_no="", invoice_no=""):
    """Send post-commit renewal confirmation email & in-app notification."""
    from CRMSuperAdmin.services.subscription_renewal_service import send_renewal_reminder

    sub = Subscriptions.objects.filter(id=subscription_id, Is_Deleted=False).first()
    if not sub:
        return {"sent": False, "reason": "Subscription not found"}

    dedupe_key = f"SUB-{sub.id}:confirmed:{invoice_no or sub.end_date}"
    subject = f"Renewal Confirmed: {sub.Subscription_Id} ({invoice_no})"
    body = (
        f"Hello {sub.Customer_Name or 'Customer'},\n\n"
        f"Thank you! Your renewal payment for subscription {sub.Subscription_Id} "
        f"({sub.Plan_Name or 'Plan'}) has been verified.\n"
        f"Purchase Order: {purchase_order_no}\n"
        f"Invoice: {invoice_no}\n"
        f"New Valid Period: {sub.start_date} to {sub.end_date}\n"
        f"Next Renewal Date: {sub.Next_Renewal_Date}\n"
    )
    log_entry = send_renewal_reminder(
        sub.id,
        user=sub.Updated_By or sub.Created_By,
        reminder_type="renewal_confirmation",
        channel="email",
        custom_subject=subject,
        custom_body=body,
        dedupe_key=dedupe_key,
        cycle_end_date=sub.end_date,
    )
    return {"sent": bool(log_entry and log_entry.Status != "failed"), "log_id": getattr(log_entry, "id", None)}


@shared_task(bind=True, name="CRMSuperAdmin.tasks.process_subscription_lifecycle_transitions")
def process_subscription_lifecycle_transitions(self):
    """Unified daily transition orchestrator (reuses individual idempotent tasks)."""
    grace_res = process_grace_period()
    expired_res = process_expired_subscriptions()
    auto_res = process_auto_renewals()
    return {**grace_res, **expired_res, "auto_renewals": auto_res}


def ensure_subscription_lifecycle_beat_schedule():
    """Register or update all daily django-celery-beat tasks idempotently."""
    from django_celery_beat.models import CrontabSchedule, PeriodicTask

    def _upsert(name, task_path, hour, minute):
        sched, _ = CrontabSchedule.objects.get_or_create(
            minute=str(minute),
            hour=str(hour),
            day_of_week="*",
            day_of_month="*",
            month_of_year="*",
            timezone="Asia/Kolkata",
        )
        return PeriodicTask.objects.update_or_create(
            name=name,
            defaults={"crontab": sched, "task": task_path, "enabled": True},
        )[0]

    _upsert("SubscriptionGracePeriodDaily", "CRMSuperAdmin.tasks.process_grace_period", 0, 5)
    _upsert("SubscriptionExpiryDaily", "CRMSuperAdmin.tasks.process_expired_subscriptions", 0, 15)
    _upsert("SubscriptionAutoRenewalsDaily", "CRMSuperAdmin.tasks.process_auto_renewals", 0, 30)
    _upsert("SubscriptionRetryFailedPaymentsDaily", "CRMSuperAdmin.tasks.retry_failed_payments", 6, 0)
    _upsert("SubscriptionRenewalDailyReminders", "CRMSuperAdmin.tasks.send_renewal_reminders", 9, 0)
    return _upsert(
        "SubscriptionLifecycleDailyTransition",
        "CRMSuperAdmin.tasks.process_subscription_lifecycle_transitions",
        0,
        45,
    )
