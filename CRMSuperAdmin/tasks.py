"""Celery background and scheduled tasks for Subscription Lifecycle Management."""

from datetime import timedelta
import logging

from celery import shared_task
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from CRMSuperAdmin.models import SubscriptionHistory, Subscriptions

logger = logging.getLogger(__name__)


def _record_system_history(subscription, action, old_status, remarks):
    """Persist an automated lifecycle transition in SubscriptionHistory."""
    SubscriptionHistory.objects.create(
        Subscription_Id=subscription,
        Action=action,
        Old_Data={
            "Subscription_Id": subscription.id,
            "Status": old_status,
            "Plan_Id": subscription.Plan_Id_id,
            "Plan_Name": subscription.Plan_Name,
            "End_Date": str(subscription.end_date) if subscription.end_date else None,
        },
        New_Data={
            "Subscription_Id": subscription.id,
            "Status": subscription.status,
            "Plan_Id": subscription.Plan_Id_id,
            "Plan_Name": subscription.Plan_Name,
            "End_Date": str(subscription.end_date) if subscription.end_date else None,
            "Auto_Renewal_Flag": bool(subscription.Auto_Renewal_Flag),
        },
        Remarks=remarks,
        Created_By=subscription.Created_By,
        Updated_By=subscription.Updated_By or subscription.Created_By,
        Created_Date=timezone.now(),
        Updated_Date=timezone.now(),
        Is_Deleted=False,
    )


@shared_task(bind=True, name="CRMSuperAdmin.tasks.process_subscription_lifecycle_transitions")
def process_subscription_lifecycle_transitions(self):
    """Idempotently process trial expiry, grace period transitions, auto-renewals, and expirations."""
    today = timezone.localdate()
    summary = {
        "trial_expired": 0,
        "entered_grace_period": 0,
        "expired": 0,
        "grace_expired": 0,
        "renewal_dispatched": 0,
    }

    base_qs = Subscriptions.objects.filter(Is_Deleted=False).filter(
        Q(Is_Archived=False) | Q(Is_Archived__isnull=True)
    )

    # 1. Expire overdue trials
    overdue_trials = list(
        base_qs.filter(Q(status__iexact="trial") | Q(is_trial=True))
        .exclude(status__in=["cancelled", "suspended", "expired", "active"])
        .filter(Q(Trial_End_Date__lt=today) | Q(Trial_End_Date__isnull=True, end_date__lt=today))
    )
    for sub in overdue_trials:
        with transaction.atomic():
            locked = Subscriptions.objects.select_for_update().filter(id=sub.id).first()
            if not locked or locked.status in ("cancelled", "suspended", "expired", "active"):
                continue
            old_status = locked.status
            locked.status = "expired"
            locked.Updated_Date = timezone.now()
            locked.save(update_fields=["status", "Updated_Date"])
            _record_system_history(
                locked,
                "trial_expired",
                old_status,
                f"Trial ended before {today.isoformat()} and was automatically marked expired.",
            )
            summary["trial_expired"] += 1

    # 2. Process expired active subscriptions (auto-renew, grace period, or expire)
    due_active = list(base_qs.filter(status__iexact="active", end_date__lt=today))
    for sub in due_active:
        with transaction.atomic():
            locked = Subscriptions.objects.select_for_update().filter(id=sub.id).first()
            if not locked or locked.status != "active" or not locked.end_date or locked.end_date >= today:
                continue

            old_status = locked.status
            grace_days = int(locked.Grace_Period_Days or 0)
            overdue_days = (today - locked.end_date).days

            if locked.Auto_Renewal_Flag:
                try:
                    from CRMSuperAdmin.views import SubscriptionRenewalTask

                    SubscriptionRenewalTask.delay(id=locked.id)
                    summary["renewal_dispatched"] += 1
                    continue
                except Exception:
                    logger.exception("Failed dispatching renewal task for subscription %s", locked.id)

            if grace_days > 0 and overdue_days <= grace_days:
                locked.status = "grace_period"
                locked.Updated_Date = timezone.now()
                locked.save(update_fields=["status", "Updated_Date"])
                _record_system_history(
                    locked,
                    "entered_grace_period",
                    old_status,
                    f"Subscription passed end_date {locked.end_date.isoformat()} and entered {grace_days}-day grace period.",
                )
                summary["entered_grace_period"] += 1
            else:
                locked.status = "expired"
                locked.Auto_Renewal_Flag = False
                locked.Updated_Date = timezone.now()
                locked.save(update_fields=["status", "Auto_Renewal_Flag", "Updated_Date"])
                _record_system_history(
                    locked,
                    "expired",
                    old_status,
                    f"Subscription expired after end_date {locked.end_date.isoformat()}.",
                )
                summary["expired"] += 1

    # 3. Expire subscriptions whose grace period has ended
    grace_subs = list(base_qs.filter(status__iexact="grace_period", end_date__isnull=False))
    for sub in grace_subs:
        grace_days = int(sub.Grace_Period_Days or 0)
        if sub.end_date + timedelta(days=grace_days) < today:
            with transaction.atomic():
                locked = Subscriptions.objects.select_for_update().filter(id=sub.id).first()
                if not locked or locked.status != "grace_period":
                    continue
                old_status = locked.status
                locked.status = "expired"
                locked.Auto_Renewal_Flag = False
                locked.Updated_Date = timezone.now()
                locked.save(update_fields=["status", "Auto_Renewal_Flag", "Updated_Date"])
                _record_system_history(
                    locked,
                    "grace_period_expired",
                    old_status,
                    f"Grace period ended for subscription expiring on {locked.end_date.isoformat()}.",
                )
                summary["grace_expired"] += 1

    return summary


@shared_task(bind=True, name="CRMSuperAdmin.tasks.send_scheduled_renewal_reminders")
def send_scheduled_renewal_reminders(self):
    """Send idempotent scheduled renewal reminders at 30, 15, 7, 3, and 1 days before expiry and when overdue."""
    from CRMSuperAdmin.models import RenewalReminderLog
    from CRMSuperAdmin.services.subscription_renewal_service import (
        filter_subscription_renewals_qs,
        resolve_effective_renewal_date,
        send_renewal_reminder,
    )

    today = timezone.localdate()
    counts = {"sent": 0, "skipped": 0, "failed": 0}

    qs = filter_subscription_renewals_qs({}, include_tab=False)
    for sub in qs:
        eff_date = resolve_effective_renewal_date(sub)
        if not eff_date:
            continue
        days_left = (eff_date - today).days
        if 15 < days_left <= 30:
            rtype = "30_days"
        elif 7 < days_left <= 15:
            rtype = "15_days"
        elif 3 < days_left <= 7:
            rtype = "7_days"
        elif 1 < days_left <= 3:
            rtype = "3_days"
        elif 0 <= days_left <= 1:
            rtype = "1_day"
        elif days_left < 0 and str(sub.status or "").lower() in ("grace_period", "active"):
            rtype = "overdue"
        else:
            continue

        # Deduplicate per subscription + reminder milestone within current cycle
        recent_cutoff = timezone.now() - timedelta(days=20)
        already_sent = RenewalReminderLog.objects.filter(
            Subscription_Id=sub,
            Reminder_Type=rtype,
            Is_Deleted=False,
            Sent_At__gte=recent_cutoff,
        ).exists()
        if already_sent:
            counts["skipped"] += 1
            continue

        log_entry = send_renewal_reminder(
            sub.id,
            user=sub.Updated_By or sub.Created_By,
            reminder_type=rtype,
            channel="both",
        )
        if log_entry.Status == "failed":
            counts["failed"] += 1
        else:
            counts["sent"] += 1

    return counts


def ensure_subscription_lifecycle_beat_schedule():
    """Register or update the daily django-celery-beat periodic tasks on demand."""
    from django_celery_beat.models import CrontabSchedule, PeriodicTask

    schedule, _ = CrontabSchedule.objects.get_or_create(
        minute="5",
        hour="0",
        day_of_week="*",
        day_of_month="*",
        month_of_year="*",
        timezone="Asia/Kolkata",
    )
    task_obj, _ = PeriodicTask.objects.update_or_create(
        name="SubscriptionLifecycleDailyTransition",
        defaults={
            "crontab": schedule,
            "task": "CRMSuperAdmin.tasks.process_subscription_lifecycle_transitions",
            "enabled": True,
        },
    )
    reminder_schedule, _ = CrontabSchedule.objects.get_or_create(
        minute="0",
        hour="9",
        day_of_week="*",
        day_of_month="*",
        month_of_year="*",
        timezone="Asia/Kolkata",
    )
    PeriodicTask.objects.update_or_create(
        name="SubscriptionRenewalDailyReminders",
        defaults={
            "crontab": reminder_schedule,
            "task": "CRMSuperAdmin.tasks.send_scheduled_renewal_reminders",
            "enabled": True,
        },
    )
    return task_obj
