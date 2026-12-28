"""Service layer for Unified Subscription Renewals & Expiry Management."""

import calendar
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import logging
import re

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.core import signing
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from CRMSuperAdmin.models import (
    AddonMaster,
    AdditionalUserMaster,
    Invoice,
    InvoiceLineItem,
    Payments,
    Plan,
    ProformaInvoice,
    PurchaseActivation,
    PurchaseInvoice,
    PurchasePaymentTransaction,
    Renewal,
    RenewalReminderLog,
    Storagemaster,
    SubscriptionCoupon,
    SubscriptionCouponRedemption,
    SubscriptionHistory,
    Subscriptions,
    UserNotification,
)
from CRMSuperAdmin.services.subscription_lifecycle_service import (
    _resolve_paid_subscription_ids,
    serialize_subscription_history_entry,
    serialize_subscription_lifecycle_row,
)

logger = logging.getLogger(__name__)

ZERO = Decimal("0.00")
HUNDRED = Decimal("100.00")
DEFAULT_GRACE_PERIOD_DAYS = 7
REMINDER_SCHEDULE_DAYS = (15, 7, 3, 1, 0)  # 0 = renewal due date

BILLING_CYCLE_MONTHS = {
    "monthly": 1,
    "month": 1,
    "quarterly": 3,
    "quarter": 3,
    "half_yearly": 6,
    "half-yearly": 6,
    "half yearly": 6,
    "semi_annual": 6,
    "yearly": 12,
    "annual": 12,
    "annually": 12,
    "year": 12,
}

CANONICAL_CYCLES = {
    1: "Monthly",
    3: "Quarterly",
    6: "Half Yearly",
    12: "Yearly",
}

RENEWAL_STATUS_LABELS = {
    "upcoming": "Upcoming",
    "due_soon": "Due Soon",
    "due_today": "Due Today",
    "payment_pending": "Payment Pending",
    "payment_failed": "Payment Failed",
    "grace_period": "Grace Period",
    "renewed": "Renewed",
    "expired": "Expired",
    "suspended": "Suspended",
    "cancelled": "Cancelled",
}

PAYMENT_STATUS_LABELS = {
    "paid": "Paid",
    "pending": "Pending",
    "failed": "Failed",
}

ALLOWED_RENEWAL_SORT_FIELDS = {
    "id": "id",
    "subscription_no": "Subscription_Id",
    "subscription_id": "Subscription_Id",
    "customer": "Customer_Name",
    "customer_name": "Customer_Name",
    "product": "Product_Id__Product_Name",
    "product_name": "Product_Id__Product_Name",
    "plan": "Plan_Name",
    "plan_name": "Plan_Name",
    "cycle": "SubscriptionPeriod",
    "billing_cycle": "SubscriptionPeriod",
    "renewal_date": "Next_Renewal_Date",
    "expiry_date": "end_date",
    "end_date": "end_date",
    "amount": "SuscriptionAmount",
    "status": "status",
    "auto_renew": "Auto_Renewal_Flag",
    "created_date": "Created_Date",
}


# ---------------------------------------------------------------------------
# Helpers: Decimal, Dates & Anchoring
# ---------------------------------------------------------------------------

def _to_decimal(val, default=ZERO):
    if val is None or val == "":
        return default
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return default


def _to_iso(val):
    if val is None:
        return None
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def _parse_date(raw_val):
    if not raw_val:
        return None
    if isinstance(raw_val, datetime):
        return raw_val.date()
    if isinstance(raw_val, date):
        return raw_val
    try:
        return date.fromisoformat(str(raw_val).strip()[:10])
    except ValueError:
        return None


def _next_prefixed_id(model_cls, field_name, prefix, width=9):
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$", re.IGNORECASE)
    max_num = 0
    for code in model_cls.objects.values_list(field_name, flat=True):
        if not code:
            continue
        match = pattern.match(str(code).strip())
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f"{prefix}{max_num + 1:0{width}d}"


def normalize_billing_cycle(raw_cycle):
    """Return (months, canonical_label) for a billing cycle string."""
    key = str(raw_cycle or "monthly").strip().lower().replace("-", "_")
    months = BILLING_CYCLE_MONTHS.get(key)
    if not months:
        if "year" in key or "annual" in key:
            months = 12
        elif "half" in key or "6" in key or "semi" in key:
            months = 6
        elif "quarter" in key or "3" in key:
            months = 3
        elif "month" in key:
            months = 1
        else:
            raise ValidationError({"Billing_Cycle": f"Invalid billing cycle '{raw_cycle}'."})
    return months, CANONICAL_CYCLES[months]


def _add_months_anchored(dt, months, anchor_day=None):
    """Add calendar months preserving billing anchor day (clamped to month length)."""
    target = dt + relativedelta(months=months)
    if anchor_day:
        last_day = calendar.monthrange(target.year, target.month)[1]
        target = target.replace(day=min(int(anchor_day), last_day))
    return target


def calculate_renewal_period_dates(start_date, billing_cycle, anchor_day=None):
    """Calculate inclusive end_date and Next_Renewal_Date using calendar-based cycles."""
    months, canonical_cycle = normalize_billing_cycle(billing_cycle)
    next_renewal_date = _add_months_anchored(start_date, months, anchor_day or start_date.day)
    end_date = next_renewal_date - timedelta(days=1)
    return end_date, next_renewal_date, canonical_cycle


def resolve_grace_period_end(sub):
    """Return effective grace period end date (inclusive last day before restriction)."""
    explicit = getattr(sub, "Grace_Period_End_Date", None)
    if explicit:
        return explicit
    end_dt = getattr(sub, "end_date", None)
    if not end_dt:
        return None
    grace_days = int(getattr(sub, "Grace_Period_Days", 0) or 0)
    if grace_days <= 0:
        return end_dt
    return end_dt + timedelta(days=grace_days)


def resolve_effective_renewal_date(sub):
    """Return effective renewal due date (day after inclusive end_date when Next_Renewal_Date missing)."""
    nrd = getattr(sub, "Next_Renewal_Date", None)
    if nrd:
        return nrd
    trial_end = getattr(sub, "Trial_End_Date", None)
    if getattr(sub, "is_trial", False) and trial_end:
        return trial_end + timedelta(days=1)
    end_dt = getattr(sub, "end_date", None)
    if end_dt:
        return end_dt + timedelta(days=1)
    return None


def compute_renewal_scenario_dates(sub, billing_cycle, payment_date=None):
    """
    Implement Scenarios 1, 2 & 3 with calendar-based anchoring:
    - Scenario 1 (Early renewal): new_start = end_date + 1 (preserves remaining paid days)
    - Scenario 2 (Grace period): new_start = end_date + 1 (keeps original billing schedule)
    - Scenario 3 (After full expiry): new_start = payment_date (restarts billing from payment)
    """
    today = payment_date or timezone.localdate()
    end_dt = getattr(sub, "end_date", None)
    grace_end = resolve_grace_period_end(sub)
    raw_status = str(getattr(sub, "status", "") or "").strip().lower()
    existing_anchor = getattr(sub, "Billing_Anchor_Day", None)

    if end_dt and not getattr(sub, "is_trial", False):
        if today <= end_dt and raw_status not in ("expired",):
            scenario = "early_renewal"
            new_start = end_dt + timedelta(days=1)
            anchor = existing_anchor or new_start.day
        elif grace_end and end_dt < today <= grace_end and raw_status not in ("cancelled",):
            scenario = "grace_period_renewal"
            new_start = end_dt + timedelta(days=1)
            anchor = existing_anchor or new_start.day
        else:
            scenario = "post_expiry_renewal"
            new_start = today
            anchor = today.day
    else:
        scenario = "initial_or_trial_renewal"
        new_start = (end_dt + timedelta(days=1)) if (end_dt and end_dt >= today and not getattr(sub, "is_trial", False)) else today
        anchor = new_start.day

    new_end, next_renewal, canonical_cycle = calculate_renewal_period_dates(new_start, billing_cycle, anchor_day=anchor)
    return {
        "scenario": scenario,
        "anchor_day": anchor,
        "start_date": new_start,
        "end_date": new_end,
        "next_renewal_date": next_renewal,
        "billing_cycle": canonical_cycle,
    }


def is_subscription_access_allowed(sub, today=None):
    """Real-time access enforcement helper (does not depend solely on Celery)."""
    today = today or timezone.localdate()
    raw = str(getattr(sub, "status", "") or "").strip().lower()
    if raw == "cancelled":
        return False, "Subscription is cancelled.", "cancelled"
    if raw == "suspended":
        return False, "Subscription is suspended.", "suspended"
    if raw == "expired":
        return False, "Subscription has expired. Billing & renewal remain accessible.", "expired"
    end_dt = getattr(sub, "end_date", None)
    if end_dt and today > end_dt:
        grace_end = resolve_grace_period_end(sub)
        if grace_end and today <= grace_end:
            return True, f"Access active under grace period until {grace_end.isoformat()}.", "grace_period"
        return False, "Subscription period and grace period have ended.", "expired"
    return True, "Subscription access active.", raw or "active"


# ---------------------------------------------------------------------------
# Snapshot & History Helpers
# ---------------------------------------------------------------------------

def _snapshot_sub(sub):
    return {
        "id": sub.id,
        "Subscription_Id": sub.Subscription_Id,
        "status": sub.status,
        "Plan_Id": sub.Plan_Id_id,
        "Plan_Name": sub.Plan_Name,
        "SubscriptionPeriod": sub.SubscriptionPeriod,
        "start_date": _to_iso(sub.start_date),
        "end_date": _to_iso(sub.end_date),
        "Next_Renewal_Date": _to_iso(sub.Next_Renewal_Date),
        "Grace_Period_Days": int(sub.Grace_Period_Days or 0),
        "Grace_Period_End_Date": _to_iso(getattr(sub, "Grace_Period_End_Date", None)),
        "Auto_Renewal_Flag": bool(sub.Auto_Renewal_Flag),
        "SuscriptionAmount": float(_to_decimal(sub.SuscriptionAmount)),
    }


def _record_history(sub, action, old_data, new_data, remarks, user=None):
    return SubscriptionHistory.objects.create(
        Subscription_Id=sub,
        Action=action,
        Old_Data=old_data or {},
        New_Data=new_data or {},
        Remarks=remarks or "",
        Created_By=user if getattr(user, "pk", None) else None,
        Created_Date=timezone.now(),
    )


# ---------------------------------------------------------------------------
# Separate Status Axis: Subscription / Renewal / Payment + Allowed Actions
# ---------------------------------------------------------------------------

def _get_latest_renewal_context(sub_ids):
    """Batch-fetch latest Renewal, PurchaseInvoice, and PurchasePaymentTransaction info."""
    if not sub_ids:
        return {}, {}, {}
    renewals_map = {}
    for ren in (
        Renewal.objects.filter(old_Subscription_id_id__in=sub_ids, Is_Deleted=False)
        .select_related("Purchase_Order_Id", "Purchase_Invoice_Id")
        .order_by("old_Subscription_id_id", "-id")
    ):
        sid = ren.old_Subscription_id_id
        if sid not in renewals_map:
            renewals_map[sid] = ren

    inv_ids = [r.Purchase_Invoice_Id_id for r in renewals_map.values() if r.Purchase_Invoice_Id_id]
    txn_map = {}
    if inv_ids:
        for txn in (
            PurchasePaymentTransaction.objects.filter(Invoice_Id_id__in=inv_ids, Is_Deleted=False)
            .order_by("Invoice_Id_id", "-id")
        ):
            if txn.Invoice_Id_id not in txn_map:
                txn_map[txn.Invoice_Id_id] = txn

    # Also lookup latest renewal PurchaseInvoice by PurchaseActivation directly if needed
    po_map = {}
    for po in (
        PurchaseActivation.objects.filter(
            Subscription_Id_id__in=sub_ids,
            Order_Type="renewal",
            Is_Deleted=False,
        ).order_by("Subscription_Id_id", "-id")
    ):
        if po.Subscription_Id_id not in po_map:
            po_map[po.Subscription_Id_id] = po

    return renewals_map, txn_map, po_map


def classify_renewal_statuses(sub, latest_renewal=None, latest_txn=None, today=None):
    """
    Compute 3 independent status axes without overwriting active Subscription access:
      (subscription_status, renewal_status, payment_status)
    """
    today = today or timezone.localdate()
    raw_sub_st = str(getattr(sub, "status", "") or "active").strip().lower()
    end_dt = getattr(sub, "end_date", None)
    eff_due = resolve_effective_renewal_date(sub)
    grace_end = resolve_grace_period_end(sub)

    # 1. Subscription Status (preserves active access until end_date!)
    if getattr(sub, "Cancelled_Date", None) or raw_sub_st == "cancelled":
        sub_status = "cancelled"
    elif getattr(sub, "Suspended_Date", None) or raw_sub_st == "suspended":
        sub_status = "suspended"
    elif raw_sub_st == "trial" or (getattr(sub, "is_trial", False) and raw_sub_st != "active"):
        sub_status = "expired" if (getattr(sub, "Trial_End_Date", None) or end_dt or today) < today else "trial"
    elif raw_sub_st == "expired":
        sub_status = "expired"
    elif end_dt and today > end_dt:
        if grace_end and today <= grace_end:
            sub_status = "grace_period"
        else:
            sub_status = "expired"
    elif raw_sub_st == "grace_period":
        sub_status = "grace_period"
    else:
        sub_status = "active"

    # 2. Payment Status (from latest renewal invoice/transaction when available)
    payment_status = "pending"
    inv = getattr(latest_renewal, "Purchase_Invoice_Id", None) if latest_renewal else None
    if inv:
        ist = str(inv.Status or "").strip().lower()
        if ist == "paid":
            payment_status = "paid"
        elif latest_txn and str(latest_txn.Status or "").strip().lower() == "failed":
            payment_status = "failed"
        else:
            payment_status = "pending"
    elif latest_renewal:
        rpst = str(latest_renewal.Payment_Status or "").strip().lower()
        if rpst in ("paid", "success"):
            payment_status = "paid"
        elif rpst == "failed":
            payment_status = "failed"
        else:
            payment_status = "pending"
    else:
        last_pay = str(getattr(sub, "Last_Payment_Status", "") or "").strip().lower()
        if last_pay in ("paid", "success"):
            payment_status = "paid"
        elif last_pay == "failed":
            payment_status = "failed"
        else:
            payment_status = "pending"

    # 3. Renewal Status (deterministic precedence)
    if sub_status == "cancelled":
        ren_status = "cancelled"
    elif sub_status == "suspended":
        ren_status = "suspended"
    elif latest_renewal and str(latest_renewal.Renewal_Status or "").strip().lower() in ("payment_pending", "pending_payment", "pending") and inv and str(inv.Status or "").lower() != "paid":
        if latest_txn and str(latest_txn.Status or "").strip().lower() == "failed":
            ren_status = "payment_failed"
        else:
            ren_status = "payment_pending"
    elif sub_status == "expired":
        ren_status = "expired"
    elif sub_status == "grace_period":
        ren_status = "grace_period"
    elif (
        latest_renewal
        and str(latest_renewal.Renewal_Status or "").strip().lower() in ("renewed", "completed")
        and latest_renewal.Renewed_Date
        and latest_renewal.Renewed_Date.date().year == today.year
        and latest_renewal.Renewed_Date.date().month == today.month
        and (not eff_due or eff_due > today + timedelta(days=7))
    ):
        ren_status = "renewed"
    elif eff_due and eff_due == today:
        ren_status = "due_today"
    elif eff_due and eff_due < today:
        if grace_end and today <= grace_end:
            ren_status = "grace_period"
        else:
            ren_status = "expired"
    elif eff_due and today < eff_due <= today + timedelta(days=7):
        ren_status = "due_soon"
    else:
        ren_status = "upcoming"

    return sub_status, ren_status, payment_status


def compute_allowed_actions(sub_status, ren_status):
    """Return backend-enforced allowed UI actions for a subscription's status."""
    mapping = {
        "upcoming": ["view_details", "send_reminder", "renew_now"],
        "due_soon": ["view_details", "send_reminder", "renew_now", "send_payment_link"],
        "due_today": ["view_details", "renew_now", "send_payment_link"],
        "payment_pending": ["view_details", "view_invoice", "send_payment_link", "complete_payment"],
        "payment_failed": ["view_details", "retry_payment", "send_payment_link"],
        "grace_period": ["view_details", "renew_now", "send_reminder", "extend_grace_period", "send_payment_link"],
        "expired": ["view_details", "renew_reactivate", "view_history"],
        "renewed": ["view_details", "view_invoice", "view_payment", "view_renewal_history"],
        "cancelled": ["view_history"],
        "suspended": ["view_details", "view_history"],
    }
    if sub_status == "cancelled":
        return mapping["cancelled"]
    if sub_status == "suspended":
        return mapping["suspended"]
    return mapping.get(ren_status, ["view_details"])


def normalize_renewal_status(sub, today=None):
    """Backward-compatible wrapper returning (renewal_status_code, label)."""
    _, ren_code, _ = classify_renewal_statuses(sub, today=today)
    return ren_code, RENEWAL_STATUS_LABELS.get(ren_code, ren_code.replace("_", " ").title())


# ---------------------------------------------------------------------------
# Querying, Filtering, Serialization & 6-Card KPI
# ---------------------------------------------------------------------------

def resolve_subscription(identifier, *, lock=False):
    if identifier is None or str(identifier).strip() == "":
        raise ValidationError({"Subscription_Id": "This field is required."})

    base_qs = Subscriptions.objects.filter(Is_Deleted=False)
    ident_str = str(identifier).strip()

    if lock:
        lock_qs = base_qs.select_for_update()
        locked = lock_qs.filter(id=int(ident_str)).first() if ident_str.isdigit() else None
        if not locked:
            locked = lock_qs.filter(Subscription_Id__iexact=ident_str).first()
        if not locked:
            raise NotFound(f"Subscription '{ident_str}' not found.")
        return (
            base_qs.select_related(
                "Organization_Id",
                "Customer_Id",
                "Product_Id",
                "Plan_Id",
                "Scheduled_Plan_Id",
                "previous_subscription",
            )
            .prefetch_related("AllocatedAddons", "Storage_Id", "Addtionaluser_Id")
            .get(pk=locked.pk)
        )

    qs = base_qs.select_related(
        "Organization_Id",
        "Customer_Id",
        "Product_Id",
        "Plan_Id",
        "Scheduled_Plan_Id",
        "previous_subscription",
    ).prefetch_related("AllocatedAddons", "Storage_Id", "Addtionaluser_Id")

    sub = qs.filter(id=int(ident_str)).first() if ident_str.isdigit() else None
    if not sub:
        sub = qs.filter(Subscription_Id__iexact=ident_str).first()
    if not sub:
        raise NotFound(f"Subscription '{ident_str}' not found.")
    return sub


def _base_renewal_queryset():
    """Return non-deleted, non-archived, non-superseded, non-cancelled Subscriptions."""
    superseded_ids = Subscriptions.objects.filter(
        previous_subscription__isnull=False,
        Is_Deleted=False,
    ).values_list("previous_subscription_id", flat=True)

    return (
        Subscriptions.objects.filter(Is_Deleted=False)
        .filter(Q(Is_Archived=False) | Q(Is_Archived__isnull=True))
        .exclude(status__iexact="cancelled")
        .exclude(id__in=superseded_ids)
        .select_related(
            "Product_Id",
            "Plan_Id",
            "Scheduled_Plan_Id",
            "Customer_Id",
            "Organization_Id",
            "previous_subscription",
        )
    )


def filter_subscription_renewals_qs(params, *, include_tab=True):
    """Apply SQL-level filters, search (incl. Invoice No & Tenant Code), and sorting."""
    qs = _base_renewal_queryset()
    params = params or {}

    prod = str(params.get("Product") or params.get("product") or params.get("Product_Id") or "").strip()
    if prod and prod.lower() not in ("all", "all products"):
        if prod.isdigit():
            qs = qs.filter(Product_Id_id=int(prod))
        else:
            qs = qs.filter(
                Q(Product_Id__Product_Name__icontains=prod)
                | Q(Product_Id__Product_Code__icontains=prod)
            )

    plan = str(params.get("Plan") or params.get("Plan_Name") or params.get("Plan_Id") or "").strip()
    if plan and plan.lower() not in ("all", "all plans"):
        if plan.isdigit():
            qs = qs.filter(Plan_Id_id=int(plan))
        else:
            qs = qs.filter(
                Q(Plan_Name__icontains=plan)
                | Q(Plan_Id__Plan_Name__icontains=plan)
            )

    cust = str(params.get("Customer") or params.get("Customer_Id") or "").strip()
    if cust and cust.lower() not in ("all", "all customers"):
        if cust.isdigit():
            qs = qs.filter(Customer_Id_id=int(cust))
        else:
            qs = qs.filter(
                Q(Customer_Name__icontains=cust)
                | Q(Customer_Id__Organization_Name__icontains=cust)
                | Q(Customer_Id__Account_Id__icontains=cust)
            )

    cycle = str(params.get("Cycle") or params.get("Billing_Cycle") or params.get("SubscriptionPeriod") or "").strip()
    if cycle and cycle.lower() not in ("all", "all cycles"):
        c_low = cycle.lower()
        if c_low in ("annual", "yearly"):
            qs = qs.filter(Q(SubscriptionPeriod__icontains="year") | Q(SubscriptionPeriod__icontains="annual"))
        elif c_low in ("half_yearly", "half-yearly", "half yearly"):
            qs = qs.filter(Q(SubscriptionPeriod__icontains="half") | Q(SubscriptionPeriod__icontains="semi"))
        else:
            qs = qs.filter(SubscriptionPeriod__icontains=cycle)

    ren_mode = str(params.get("Renewal_Mode") or params.get("renewal_mode") or "").strip().lower()
    if ren_mode in ("automatic", "auto", "auto_renew", "auto-renew"):
        qs = qs.filter(Auto_Renewal_Flag=True)
    elif ren_mode in ("manual",):
        qs = qs.filter(Q(Auto_Renewal_Flag=False) | Q(Auto_Renewal_Flag__isnull=True))

    date_from = _parse_date(params.get("Renewal_Date_From") or params.get("fromdate"))
    date_to = _parse_date(params.get("Renewal_Date_To") or params.get("todate"))
    if date_from:
        qs = qs.filter(
            Q(Next_Renewal_Date__gte=date_from)
            | Q(Next_Renewal_Date__isnull=True, end_date__gte=date_from)
        )
    if date_to:
        qs = qs.filter(
            Q(Next_Renewal_Date__lte=date_to)
            | Q(Next_Renewal_Date__isnull=True, end_date__lte=date_to)
        )

    search = str(params.get("search") or "").strip()
    if search:
        inv_sub_ids = list(
            Renewal.objects.filter(
                Q(Purchase_Invoice_Id__Invoice_No__icontains=search)
                | Q(Invoice_id__Invoice_Id__icontains=search),
                Is_Deleted=False,
            ).values_list("old_Subscription_id_id", flat=True)
        )
        po_sub_ids = list(
            PurchaseActivation.objects.filter(
                Purchase_Id__icontains=search,
                Order_Type="renewal",
                Is_Deleted=False,
            ).values_list("Subscription_Id_id", flat=True)
        )
        matched_ids = {sid for sid in (inv_sub_ids + po_sub_ids) if sid}
        qs = qs.filter(
            Q(Subscription_Id__icontains=search)
            | Q(Subscription_Name__icontains=search)
            | Q(Customer_Name__icontains=search)
            | Q(Plan_Name__icontains=search)
            | Q(Customer_Id__Organization_Name__icontains=search)
            | Q(Customer_Id__Account_Id__icontains=search)
            | Q(Customer_Id__Contact_Name__icontains=search)
            | Q(Organization_Id__Organization_Name__icontains=search)
            | Q(Product_Id__Product_Name__icontains=search)
            | Q(id__in=matched_ids)
        )

    sort_by = str(params.get("sort_by") or "id").strip().lower()
    sort_dir = str(params.get("sort_dir") or "desc").strip().lower()
    orm_field = ALLOWED_RENEWAL_SORT_FIELDS.get(sort_by, "id")
    prefix = "" if sort_dir == "asc" else "-"
    return qs.order_by(f"{prefix}{orm_field}", "-id")


def serialize_renewal_row(sub, paid_sub_ids=None, today=None, latest_renewal=None, latest_txn=None, latest_po=None):
    """Serialize one subscription with 3 independent status axes & allowed actions."""
    today = today or timezone.localdate()
    base = serialize_subscription_lifecycle_row(sub, paid_sub_ids=paid_sub_ids)
    eff_date = resolve_effective_renewal_date(sub)
    grace_end = resolve_grace_period_end(sub)
    days_remaining = (eff_date - today).days if eff_date else None

    sub_status, ren_code, pay_status = classify_renewal_statuses(
        sub,
        latest_renewal=latest_renewal,
        latest_txn=latest_txn,
        today=today,
    )
    ren_label = RENEWAL_STATUS_LABELS.get(ren_code, ren_code.replace("_", " ").title())
    pay_label = PAYMENT_STATUS_LABELS.get(pay_status, pay_status.title())
    allowed_actions = compute_allowed_actions(sub_status, ren_code)

    prev_sub_no = None
    if getattr(sub, "previous_subscription_id", None):
        prev_obj = getattr(sub, "previous_subscription", None)
        prev_sub_no = (getattr(prev_obj, "Subscription_Id", None) if prev_obj else None) or f"SUB-{sub.previous_subscription_id}"
    cust_email = (getattr(sub.Customer_Id, "Mail", None) or "").strip() if getattr(sub, "Customer_Id_id", None) and sub.Customer_Id else ""

    po_obj = getattr(latest_renewal, "Purchase_Order_Id", None) or latest_po
    inv_obj = getattr(latest_renewal, "Purchase_Invoice_Id", None)

    raw_period = base.get("SubscriptionPeriod") or getattr(sub, "SubscriptionPeriod", None) or "Monthly"
    try:
        _, canonical_period = normalize_billing_cycle(raw_period)
    except Exception:
        canonical_period = str(raw_period)

    base.update({
        "SubscriptionPeriod": canonical_period,
        "Effective_Renewal_Date": _to_iso(eff_date),
        "Grace_Period_End_Date": _to_iso(grace_end),
        "Days_Remaining": days_remaining,
        "Subscription_Status": sub_status,
        "Subscription_Status_Label": sub_status.replace("_", " ").title(),
        "Renewal_Status": ren_code,
        "Renewal_Status_Label": ren_label,
        "Payment_Status": pay_status,
        "Payment_Status_Label": pay_label,
        "Renewal_Mode": "automatic" if bool(sub.Auto_Renewal_Flag) else "manual",
        "Renewal_Mode_Label": "Automatic" if bool(sub.Auto_Renewal_Flag) else "Manual",
        "Recurring_Mandate_Authorized": bool(getattr(sub, "Recurring_Mandate_Authorized", False)),
        "Auto_Renewal_Type": (
            "auto_debit"
            if bool(sub.Auto_Renewal_Flag) and bool(getattr(sub, "Recurring_Mandate_Authorized", False))
            else "auto_invoice" if bool(sub.Auto_Renewal_Flag) else "manual"
        ),
        "Renewal_Amount": float(_to_decimal(latest_renewal.Total_Amount if (latest_renewal and latest_renewal.Total_Amount) else sub.SuscriptionAmount)),
        "Scheduled_Plan_Id": getattr(sub, "Scheduled_Plan_Id_id", None),
        "Scheduled_Plan_Name": (
            sub.Scheduled_Plan_Id.Plan_Name if getattr(sub, "Scheduled_Plan_Id_id", None) and sub.Scheduled_Plan_Id else None
        ),
        "Renewal_Remarks": getattr(sub, "Renewal_Remarks", None) or "",
        "Purchase_Order_No": getattr(po_obj, "Purchase_Id", None) if po_obj else None,
        "Purchase_Order_Id": getattr(po_obj, "id", None) if po_obj else None,
        "Invoice_No": getattr(inv_obj, "Invoice_No", None) if inv_obj else None,
        "Purchase_Invoice_Id": getattr(inv_obj, "id", None) if inv_obj else None,
        "previous_subscription_id": getattr(sub, "previous_subscription_id", None),
        "previous_subscription_no": prev_sub_no,
        "Customer_Email": cust_email,
        "allowed_actions": allowed_actions,
    })
    return base


def _matches_renewal_tab_and_status(row_sub, sub_st, ren_st, pay_st, tab_val, ren_filter, pay_filter, today):
    eff_date = resolve_effective_renewal_date(row_sub)
    t = str(tab_val or "").strip().lower().replace(" ", "_").replace("-", "_")
    if t and t not in ("all", "all_renewals", "all_status"):
        if t == "upcoming":
            if ren_st not in ("upcoming", "due_soon"):
                return False
        elif t in ("due_today",):
            if ren_st != "due_today" and eff_date != today:
                return False
        elif t in ("due_this_week", "due_next_7_days", "due_in_7_days"):
            if not eff_date or not (today <= eff_date <= today + timedelta(days=7)):
                return False
        elif t in ("payment_pending",):
            if ren_st != "payment_pending" and pay_st != "pending":
                return False
        elif t in ("payment_failed",):
            if ren_st != "payment_failed" and pay_st != "failed":
                return False
        elif t in ("grace_period",):
            if sub_st != "grace_period" and ren_st != "grace_period":
                return False
        elif t in ("expired",):
            if sub_st != "expired" and ren_st != "expired":
                return False
        elif t in ("renewed", "renewed_this_month"):
            if ren_st != "renewed":
                return False
        elif t in ("active", "active_subscriptions"):
            if sub_st != "active":
                return False
        elif t in ("grace_overdue", "overdue"):
            if sub_st not in ("grace_period", "expired") and ren_st not in ("grace_period", "expired"):
                return False

    rf = str(ren_filter or "").strip().lower().replace(" ", "_").replace("-", "_")
    if rf and rf not in ("all", "all_status"):
        if rf == "due_next_7_days":
            if not eff_date or not (today <= eff_date <= today + timedelta(days=7)):
                return False
        elif ren_st != rf:
            return False

    pf = str(pay_filter or "").strip().lower()
    if pf and pf not in ("all", "all_status"):
        if pay_st != pf:
            return False

    return True


def filter_and_serialize_renewals(params, *, paginate=True):
    """Consistent backend filtering, sorting, pagination & KPI-matching classification."""
    today = timezone.localdate()
    qs = filter_subscription_renewals_qs(params or {}, include_tab=False)
    all_subs = list(qs)
    sub_ids = [s.id for s in all_subs]
    renewals_map, txn_map, po_map = _get_latest_renewal_context(sub_ids)

    tab_val = (params or {}).get("tab") or ""
    ren_filter = (params or {}).get("Renewal_Status") or (params or {}).get("Status") or (params or {}).get("status") or ""
    pay_filter = (params or {}).get("Payment_Status") or (params or {}).get("payment_status") or ""

    matched = []
    for s in all_subs:
        ren = renewals_map.get(s.id)
        txn = txn_map.get(ren.Purchase_Invoice_Id_id) if (ren and ren.Purchase_Invoice_Id_id) else None
        sub_st, ren_st, pay_st = classify_renewal_statuses(s, latest_renewal=ren, latest_txn=txn, today=today)
        if _matches_renewal_tab_and_status(s, sub_st, ren_st, pay_st, tab_val, ren_filter, pay_filter, today):
            matched.append((s, ren, txn, po_map.get(s.id)))

    total = len(matched)
    try:
        page = max(1, int((params or {}).get("page") or 1))
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = min(100, max(1, int((params or {}).get("page_size") or 20)))
    except (TypeError, ValueError):
        page_size = 20

    page_items = matched[(page - 1) * page_size : page * page_size] if paginate else matched
    paid_ids = _resolve_paid_subscription_ids([s.id for s, _, _, _ in page_items])
    results = [
        serialize_renewal_row(s, paid_sub_ids=paid_ids, today=today, latest_renewal=ren, latest_txn=txn, latest_po=po)
        for s, ren, txn, po in page_items
    ]
    return {
        "status": True,
        "count": total,
        "page": page,
        "page_size": page_size,
        "results": results,
    }


def build_renewal_kpi(params):
    """Compute all 6 dashboard KPIs across the COMPLETE filtered queryset (no pagination)."""
    today = timezone.localdate()
    clean = dict(params or {})
    clean.pop("tab", None)
    clean.pop("Renewal_Status", None)
    clean.pop("Status", None)
    clean.pop("status", None)
    clean.pop("Payment_Status", None)
    clean.pop("payment_status", None)

    subs = list(filter_subscription_renewals_qs(clean, include_tab=False))
    sub_ids = [s.id for s in subs]
    renewals_map, txn_map, _ = _get_latest_renewal_context(sub_ids)

    active_count = 0
    due_next_7_days = 0
    payment_pending = 0
    grace_period_count = 0
    expired_count = 0
    pipeline_amount = ZERO
    auto_renew_count = 0

    for s in subs:
        ren = renewals_map.get(s.id)
        txn = txn_map.get(ren.Purchase_Invoice_Id_id) if (ren and ren.Purchase_Invoice_Id_id) else None
        sub_st, ren_st, pay_st = classify_renewal_statuses(s, latest_renewal=ren, latest_txn=txn, today=today)
        eff_date = resolve_effective_renewal_date(s)

        pipeline_amount += _to_decimal(s.SuscriptionAmount, ZERO)
        if bool(s.Auto_Renewal_Flag):
            auto_renew_count += 1
        if sub_st == "active":
            active_count += 1
        if eff_date and today <= eff_date <= today + timedelta(days=7) and sub_st not in ("cancelled", "suspended", "expired"):
            due_next_7_days += 1
        if ren_st == "payment_pending" or (ren_st in ("due_today", "due_soon", "grace_period") and pay_st == "pending" and ren is not None):
            payment_pending += 1
        if sub_st == "grace_period" or ren_st == "grace_period":
            grace_period_count += 1
        if sub_st == "expired" or ren_st == "expired":
            expired_count += 1

    # Renewed this month counted directly from distinct subscriptions on Renewal records
    month_start = today.replace(day=1)
    renewed_this_month = (
        Renewal.objects.filter(
            Is_Deleted=False,
            Renewal_Status__in=["renewed", "completed"],
            Renewed_Date__date__gte=month_start,
        )
        .values("old_Subscription_id_id")
        .distinct()
        .count()
    )

    tracked = len(subs)
    auto_renew_pct = round((auto_renew_count / tracked) * 100, 1) if tracked > 0 else 0.0
    return {
        "status": True,
        "tracked_subscriptions": tracked,
        "active_subscriptions": active_count,
        "due_next_7_days": due_next_7_days,
        "due_in_7_days_count": due_next_7_days,
        "payment_pending": payment_pending,
        "grace_period": grace_period_count,
        "expired": expired_count,
        "overdue_expired_count": expired_count + grace_period_count,
        "renewed_this_month": renewed_this_month,
        "pipeline_amount": float(pipeline_amount),
        "auto_renew_enabled_count": auto_renew_count,
        "auto_renew_pct": auto_renew_pct,
    }


# ---------------------------------------------------------------------------
# Centralized Pricing Engine (Decimal, Recurring Add-ons Only, Coupon Rules)
# ---------------------------------------------------------------------------

def _resolve_plan_cycle_price(plan, months):
    if not plan:
        return ZERO
    yearly = _to_decimal(getattr(plan, "Planyear_price", 0))
    monthly = _to_decimal(getattr(plan, "Planmonth_price", 0))
    unit = _to_decimal(getattr(plan, "UnitPrice", 0))
    if months == 12:
        if yearly > ZERO:
            return yearly
        if monthly > ZERO:
            return (monthly * Decimal("12")).quantize(Decimal("0.01"))
        return unit
    if months == 6:
        if monthly > ZERO:
            return (monthly * Decimal("6")).quantize(Decimal("0.01"))
        if yearly > ZERO:
            return (yearly / Decimal("2")).quantize(Decimal("0.01"))
        return unit
    if months == 3:
        if monthly > ZERO:
            return (monthly * Decimal("3")).quantize(Decimal("0.01"))
        if yearly > ZERO:
            return (yearly / Decimal("4")).quantize(Decimal("0.01"))
        return unit
    return monthly if monthly > ZERO else unit


def _resolve_coupon_for_renewal(coupon_code, subscription, target_plan, subtotal):
    """Validate SubscriptionCoupon including Apply_Renewals, dates, scope & redemption limits."""
    code = str(coupon_code or "").strip()
    if not code:
        return None, ZERO
    coupon = SubscriptionCoupon.objects.filter(
        Coupon_Code__iexact=code,
        Is_Deleted=False,
    ).first()
    if not coupon:
        raise ValidationError({"Coupon_Code": f"Coupon '{code}' not found."})
    if str(coupon.Status or "Active").strip().lower() not in ("active", "published"):
        raise ValidationError({"Coupon_Code": "Coupon is not active."})
    if not bool(getattr(coupon, "Apply_Renewals", True)):
        raise ValidationError({"Coupon_Code": f"Coupon '{coupon.Coupon_Code}' is not eligible for renewals."})

    today = timezone.localdate()
    if coupon.Valid_From and today < coupon.Valid_From:
        raise ValidationError({"Coupon_Code": f"Coupon '{coupon.Coupon_Code}' is not valid until {coupon.Valid_From.isoformat()}."})
    if coupon.Valid_To and today > coupon.Valid_To:
        raise ValidationError({"Coupon_Code": f"Coupon '{coupon.Coupon_Code}' expired on {coupon.Valid_To.isoformat()}."})

    if coupon.Applicable_Products.exists() and subscription.Product_Id_id:
        if not coupon.Applicable_Products.filter(id=subscription.Product_Id_id).exists():
            raise ValidationError({"Coupon_Code": "Coupon is not valid for this product."})
    if coupon.Applicable_Plans.exists() and target_plan:
        if not coupon.Applicable_Plans.filter(id=target_plan.id).exists():
            raise ValidationError({"Coupon_Code": "Coupon is not valid for the selected plan."})

    if coupon.Maximum_Redemptions is not None:
        used_total = SubscriptionCouponRedemption.objects.filter(Coupon_Id=coupon, Is_Deleted=False).count()
        if used_total >= int(coupon.Maximum_Redemptions):
            raise ValidationError({"Coupon_Code": "Coupon maximum redemptions reached."})

    if subscription.Organization_Id_id and coupon.Redemptions_Per_Tenant:
        used_org = SubscriptionCouponRedemption.objects.filter(
            Coupon_Id=coupon,
            Organization_Id_id=subscription.Organization_Id_id,
            Is_Deleted=False,
        ).count()
        if used_org >= int(coupon.Redemptions_Per_Tenant):
            raise ValidationError({"Coupon_Code": "Tenant coupon redemption limit reached."})

    dtype = str(coupon.Discount_Type or "percentage").strip().lower()
    dval = _to_decimal(coupon.Discount_Value)
    if "percent" in dtype or dtype == "%":
        disc = (subtotal * dval / HUNDRED).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    elif "trial" in dtype:
        disc = ZERO
    else:
        disc = dval
    return coupon, min(subtotal, max(ZERO, disc))


def calculate_renewal_amount(subscription, payload=None):
    """
    Centralized Decimal renewal pricing calculation:
    - Excludes one-time add-ons
    - Validates renewal coupon eligibility & discount stacking
    - Uses calendar-based Scenarios 1, 2 & 3 for dates
    """
    payload = payload or {}
    payment_date = _parse_date(payload.get("Payment_Date")) or timezone.localdate()

    # 1. Target plan & billing cycle
    req_plan_id = payload.get("New_Plan_Id") or payload.get("Plan_Id")
    if req_plan_id:
        target_plan = Plan.objects.filter(id=int(req_plan_id), Is_Deleted=False).first()
        if not target_plan:
            raise NotFound("Requested renewal plan not found.")
        if subscription.Product_Id_id and target_plan.Product_id and target_plan.Product_id != subscription.Product_Id_id:
            raise ValidationError({"Plan_Id": "Selected plan belongs to a different product."})
    else:
        target_plan = getattr(subscription, "Scheduled_Plan_Id", None) or subscription.Plan_Id

    raw_cycle = (
        payload.get("Billing_Cycle")
        or payload.get("SubscriptionPeriod")
        or (target_plan.billing_cycle if target_plan and target_plan.id != subscription.Plan_Id_id else None)
        or subscription.SubscriptionPeriod
        or (target_plan.billing_cycle if target_plan else "Monthly")
    )
    months, canonical_cycle = normalize_billing_cycle(raw_cycle)

    # 2. Base plan amount
    plan_changed = bool(target_plan and target_plan.id != subscription.Plan_Id_id)
    cycle_changed = str(subscription.SubscriptionPeriod or "").strip().lower() != canonical_cycle.lower()

    if plan_changed or cycle_changed:
        plan_base_amount = _resolve_plan_cycle_price(target_plan, months)
    elif _to_decimal(subscription.UnitPrice) > ZERO:
        plan_base_amount = _to_decimal(subscription.UnitPrice)
    else:
        plan_base_amount = _resolve_plan_cycle_price(target_plan, months)

    # 3. Recurring add-ons ONLY (exclude one_time charges!)
    addon_ids = payload.get("Addon_Ids")
    if addon_ids is not None:
        addons_qs = AddonMaster.objects.filter(id__in=addon_ids, Is_Deleted=False)
    else:
        addons_qs = subscription.AllocatedAddons.filter(Is_Deleted=False)

    excluded_one_time_addons = []
    recurring_addons = []
    addons_amount = ZERO
    line_items = [
        {
            "Item_Type": "plan",
            "Description": f"{(target_plan.Plan_Name if target_plan else subscription.Plan_Name) or 'Subscription Plan'} ({canonical_cycle})",
            "Quantity": 1,
            "UnitPrice": float(plan_base_amount),
            "Amount": float(plan_base_amount),
        }
    ]
    for addon in addons_qs:
        cycle_low = str(addon.Billing_Cycle or "monthly").strip().lower().replace("-", "_").replace(" ", "_")
        if cycle_low in ("one_time", "onetime"):
            excluded_one_time_addons.append(addon.Addon_Name or addon.Addon_Code or str(addon.id))
            continue
        recurring_addons.append(addon)
        aprice = _to_decimal(addon.Price) if _to_decimal(addon.Price) > ZERO else _to_decimal(addon.TotalAmount)
        addons_amount += aprice
        line_items.append({
            "Item_Type": "addon",
            "Addon_Id": addon.id,
            "Description": f"{addon.Addon_Name or addon.Addon_Code or 'Add-on'} ({addon.Billing_Cycle or 'recurring'})",
            "Quantity": 1,
            "UnitPrice": float(aprice),
            "Amount": float(aprice),
        })

    # 4. Recurring extra users & storage packs
    users_amount = ZERO
    for up in subscription.Addtionaluser_Id.filter(Is_Deleted=False):
        pack_amt = _to_decimal(up.Total_Amount)
        if pack_amt == ZERO and _to_decimal(up.Amount_Per_User) > ZERO and int(up.No_Of_Users or 0) > 0:
            pack_amt = (_to_decimal(up.Amount_Per_User) * Decimal(int(up.No_Of_Users))).quantize(Decimal("0.01"))
        users_amount += pack_amt
        if pack_amt > ZERO:
            line_items.append({
                "Item_Type": "license",
                "Description": f"Additional Users ({up.No_Of_Users} seats)",
                "Quantity": int(up.No_Of_Users or 1),
                "UnitPrice": float(_to_decimal(up.Amount_Per_User)),
                "Amount": float(pack_amt),
            })

    storage_amount = ZERO
    for sp in subscription.Storage_Id.filter(Is_Deleted=False):
        sp_amt = _to_decimal(sp.Price) if _to_decimal(sp.Price) > ZERO else _to_decimal(sp.TotalAmount)
        storage_amount += sp_amt
        if sp_amt > ZERO:
            line_items.append({
                "Item_Type": "storage",
                "Description": sp.Name or f"Additional Storage ({sp.Storage_Size} GB)",
                "Quantity": 1,
                "UnitPrice": float(sp_amt),
                "Amount": float(sp_amt),
            })

    recurring_addons_total = (addons_amount + users_amount + storage_amount).quantize(Decimal("0.01"))
    subtotal = (plan_base_amount + recurring_addons_total).quantize(Decimal("0.01"))

    # 5. Discounts & Coupon (with stacking rule)
    base_discount = ZERO
    if payload.get("Discount_Amount") is not None:
        base_discount = min(subtotal, max(ZERO, _to_decimal(payload.get("Discount_Amount"))))
    elif _to_decimal(subscription.discount) > ZERO and not plan_changed and not payload.get("Coupon_Code"):
        base_discount = min(subtotal, _to_decimal(subscription.discount))

    coupon_obj = None
    coupon_discount = ZERO
    if payload.get("Coupon_Code"):
        coupon_obj, coupon_discount = _resolve_coupon_for_renewal(
            payload.get("Coupon_Code"),
            subscription,
            target_plan,
            subtotal,
        )
        # Stacking rule: unless coupon allows stacking, apply only the higher single discount
        if base_discount > ZERO and not bool(getattr(coupon_obj, "Allow_Stacking", False)):
            if coupon_discount >= base_discount:
                base_discount = ZERO
            else:
                coupon_discount = ZERO
                coupon_obj = None

    total_discount = min(subtotal, (base_discount + coupon_discount).quantize(Decimal("0.01")))
    taxable_amount = max(ZERO, (subtotal - total_discount).quantize(Decimal("0.01")))

    # 6. Tax percentage from plan/subscription (never hardcoded!)
    if target_plan and _to_decimal(getattr(target_plan, "TaxPercentage", 0)) > ZERO:
        tax_pct = _to_decimal(target_plan.TaxPercentage)
    else:
        tax_pct = _to_decimal(subscription.TaxPercentage)

    tax_amount = (taxable_amount * tax_pct / HUNDRED).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    net_amount = (taxable_amount + tax_amount).quantize(Decimal("0.01"))

    # 7. Proposed validity dates (Scenarios 1, 2 & 3)
    dates = compute_renewal_scenario_dates(subscription, canonical_cycle, payment_date=payment_date)

    return {
        "target_plan": target_plan,
        "billing_cycle": canonical_cycle,
        "addons": recurring_addons,
        "excluded_one_time_addons": excluded_one_time_addons,
        "coupon": coupon_obj,
        "coupon_code": coupon_obj.Coupon_Code if coupon_obj else "",
        "currency_code": subscription.Currency_Code or (target_plan.Currency_Type if target_plan else None) or "INR",
        "plan_base_amount": float(plan_base_amount),
        "addons_amount": float(addons_amount),
        "users_amount": float(users_amount),
        "storage_amount": float(storage_amount),
        "recurring_addon_amount": float(recurring_addons_total),
        "subtotal": float(subtotal),
        "discount_amount": float(base_discount),
        "coupon_discount": float(coupon_discount),
        "total_discount": float(total_discount),
        "taxable_amount": float(taxable_amount),
        "tax_percentage": float(tax_pct),
        "tax_amount": float(tax_amount),
        "net_amount": float(net_amount),
        "scenario": dates["scenario"],
        "anchor_day": dates["anchor_day"],
        "proposed_start_date": _to_iso(dates["start_date"]),
        "proposed_end_date": _to_iso(dates["end_date"]),
        "proposed_next_renewal_date": _to_iso(dates["next_renewal_date"]),
        "_start_date_obj": dates["start_date"],
        "_end_date_obj": dates["end_date"],
        "_next_renewal_obj": dates["next_renewal_date"],
        "line_items": line_items,
    }


def fetch_subscription_renewal_context(subscription):
    today = timezone.localdate()
    eff_date = resolve_effective_renewal_date(subscription)
    grace_end = resolve_grace_period_end(subscription)
    days_remaining = (eff_date - today).days if eff_date else None
    sub_st, ren_code, pay_st = classify_renewal_statuses(subscription, today=today)
    cust = subscription.Customer_Id
    prod = subscription.Product_Id
    plan = subscription.Plan_Id

    return {
        "id": subscription.id,
        "Subscription_Id": subscription.Subscription_Id or f"SUB-{subscription.id}",
        "Subscription_Name": subscription.Subscription_Name or "",
        "Customer_Name": (
            subscription.Customer_Name
            or (getattr(cust, "Organization_Name", None) if cust else None)
            or (getattr(cust, "Contact_Name", None) if cust else None)
            or ""
        ),
        "Tenant_Code": (getattr(cust, "Account_Id", None) if cust else None) or "",
        "Customer_Email": (getattr(cust, "Mail", None) if cust else None) or "",
        "Product_Name": (getattr(prod, "Product_Name", None) if prod else None) or "",
        "Plan_Name": subscription.Plan_Name or (getattr(plan, "Plan_Name", None) if plan else ""),
        "Billing_Cycle": subscription.SubscriptionPeriod or (plan.billing_cycle if plan else ""),
        "start_date": _to_iso(subscription.start_date),
        "end_date": _to_iso(subscription.end_date),
        "Next_Renewal_Date": _to_iso(eff_date),
        "Days_Remaining": days_remaining,
        "Grace_Period_Days": int(subscription.Grace_Period_Days or 0),
        "Grace_Period_End_Date": _to_iso(grace_end),
        "Auto_Renewal_Flag": bool(subscription.Auto_Renewal_Flag),
        "Recurring_Mandate_Authorized": bool(getattr(subscription, "Recurring_Mandate_Authorized", False)),
        "Subscription_Status": sub_st,
        "Renewal_Status": ren_code,
        "Renewal_Status_Label": RENEWAL_STATUS_LABELS.get(ren_code, ren_code),
        "Payment_Status": pay_st,
        "Currency_Code": subscription.Currency_Code or "INR",
    }


# ---------------------------------------------------------------------------
# Unified Renewal Order Flow: PO -> Invoice -> Payment -> Extend In-Place
# ---------------------------------------------------------------------------

@transaction.atomic
def initiate_renewal_order(subscription_identifier, user, payload=None, *, renewal_mode="manual"):
    """
    Create or reuse ONE PurchaseActivation (Order_Type='renewal'),
    ONE PurchaseInvoice, and ONE Renewal record for the current renewal cycle.
    Does NOT extend the subscription dates until verified payment succeeds!
    """
    payload = payload or {}
    sub = resolve_subscription(subscription_identifier, lock=True)
    raw_st = str(sub.status or "").strip().lower()
    if raw_st == "cancelled":
        raise ValidationError({"Error": "Cancelled subscriptions cannot be renewed."})
    if raw_st == "suspended":
        raise ValidationError({"Error": "Suspended subscriptions must be reactivated before renewal."})
    if not sub.Customer_Id_id:
        raise ValidationError({"Error": "Subscription customer is required for renewal billing."})

    calc = calculate_renewal_amount(sub, payload)
    target_plan = calc["target_plan"]
    cycle_start = calc["_start_date_obj"]
    cycle_end = calc["_end_date_obj"]
    next_renewal = calc["_next_renewal_obj"]
    cycle_key = f"SUB-{sub.id}:{cycle_start.isoformat()}"
    grace_end = resolve_grace_period_end(sub)
    due_date = grace_end if (grace_end and grace_end >= timezone.localdate()) else max(timezone.localdate(), cycle_start)

    # Idempotency check: reuse existing PO + Invoice + Renewal for same cycle!
    existing_ren = (
        Renewal.objects.filter(Cycle_Key=cycle_key, Is_Deleted=False)
        .select_related("Purchase_Order_Id", "Purchase_Invoice_Id")
        .first()
    )
    if existing_ren:
        if str(existing_ren.Renewal_Status or "").lower() in ("renewed", "completed"):
            raise ValidationError({
                "Error": f"Renewal cycle starting {cycle_start.isoformat()} has already been completed."
            })
        po = existing_ren.Purchase_Order_Id
        inv = existing_ren.Purchase_Invoice_Id
        # Refresh unpaid invoice amounts ONLY if no Razorpay checkout link is currently pending
        if inv and str(inv.Status or "").lower() != "paid":
            has_live_checkout = inv.payment_transactions.filter(
                Is_Deleted=False, Status="Pending", Payment_Method="Razorpay Invoice Checkout"
            ).exists()
            if not has_live_checkout and (payload.get("Coupon_Code") is not None or payload.get("Discount_Amount") is not None):
                inv.Amount_Excl_Tax = _to_decimal(calc["taxable_amount"])
                inv.Tax_Percentage = _to_decimal(calc["tax_percentage"])
                inv.Tax_Amount = _to_decimal(calc["tax_amount"])
                inv.Total_Amount = _to_decimal(calc["net_amount"])
                inv.save(update_fields=["Amount_Excl_Tax", "Tax_Percentage", "Tax_Amount", "Total_Amount", "Updated_Date"])
                if po:
                    po.Amount = _to_decimal(calc["net_amount"])
                    po.save(update_fields=["Amount", "Updated_Date"])
                existing_ren.Plan_Amount = _to_decimal(calc["plan_base_amount"])
                existing_ren.Addon_Amount = _to_decimal(calc["recurring_addon_amount"])
                existing_ren.Discount_Amount = _to_decimal(calc["discount_amount"])
                existing_ren.Coupon_Code = calc["coupon_code"] or None
                existing_ren.Coupon_Discount = _to_decimal(calc["coupon_discount"])
                existing_ren.Taxable_Amount = _to_decimal(calc["taxable_amount"])
                existing_ren.TaxAmount = float(_to_decimal(calc["tax_amount"]))
                existing_ren.Total_Amount = _to_decimal(calc["net_amount"])
                existing_ren.save()
        return {
            "reused": True,
            "subscription": sub,
            "purchase_order": po,
            "purchase_invoice": inv,
            "renewal": existing_ren,
            "calculation": calc,
        }

    actor = user if getattr(user, "pk", None) else (sub.Updated_By or sub.Created_By)
    curr = calc["currency_code"]
    sym = "₹" if curr == "INR" else "$"

    try:
        po = PurchaseActivation.objects.create(
            Organization_Id=sub.Organization_Id,
            Customer_Id=sub.Customer_Id,
            Customer_Name=sub.Customer_Name or (getattr(sub.Customer_Id, "Organization_Name", None) or ""),
            Product_Id=sub.Product_Id,
            Product_Name=getattr(sub.Product_Id, "Product_Name", None) if sub.Product_Id_id else None,
            Plan_Id=target_plan,
            Plan_Edition_Name=(target_plan.Plan_Name if target_plan else sub.Plan_Name),
            Order_Type="renewal",
            Renewal_Cycle_Key=cycle_key,
            Purchase_Channel="Renewal",
            Purchase_Date=timezone.localdate(),
            Amount=_to_decimal(calc["net_amount"]),
            Currency=curr,
            Currency_Symbol=sym,
            Payment_Status="UnPaid",
            Activation_Status="Pending",
            Subscription_Id=sub,
            License_Valid_From=cycle_start,
            License_Valid_To=cycle_end,
            Entitled_Users=int(sub.Base_Users or 0) + int(sub.Additional_users or 0),
            Addons_Count=len(calc["addons"]),
            Notes=payload.get("Remarks") or f"Renewal order for {sub.Subscription_Id} ({cycle_start} to {cycle_end})",
            Created_By=actor,
            Updated_By=actor,
        )
        if calc["addons"]:
            po.Allocated_Addons.set(calc["addons"])

        inv = PurchaseInvoice.objects.create(
            Organization_Id=sub.Organization_Id,
            Purchase_Id=po,
            Customer_Id=sub.Customer_Id,
            Customer_Name=po.Customer_Name,
            Product_Id=sub.Product_Id,
            Product_Name=po.Product_Name,
            Plan_Id=target_plan,
            Plan_Edition_Name=po.Plan_Edition_Name,
            Invoice_Date=timezone.localdate(),
            Due_Date=due_date,
            Amount_Excl_Tax=_to_decimal(calc["taxable_amount"]),
            Tax_Percentage=_to_decimal(calc["tax_percentage"]),
            Tax_Amount=_to_decimal(calc["tax_amount"]),
            Total_Amount=_to_decimal(calc["net_amount"]),
            Currency=curr,
            Currency_Symbol=sym,
            Status="Pending",
            Notes=f"Renewal invoice for {sub.Subscription_Id} ({calc['billing_cycle']}: {cycle_start} to {cycle_end})",
            Created_By=actor,
            Updated_By=actor,
        )

        ren = Renewal.objects.create(
            Renewal_Id=_next_prefixed_id(Renewal, "Renewal_Id", "REN", 9),
            old_Subscription_id=sub,
            new_Subscription_id=sub,  # Extends SAME subscription on completion!
            Product_Id=sub.Product_Id,
            Customer_Id=sub.Customer_Id,
            Customer_Name=(sub.Customer_Name or "")[:100],
            Producttype=(target_plan.Plan_Name if target_plan else sub.Plan_Name) or "",
            Purchase_Order_Id=po,
            Purchase_Invoice_Id=inv,
            Renewal_Mode=renewal_mode,
            Cycle_Key=cycle_key,
            Billing_Cycle=calc["billing_cycle"],
            Previous_Start_Date=sub.start_date,
            Previous_End_Date=sub.end_date,
            Renewal_Start_Date=cycle_start,
            Renewal_End_Date=cycle_end,
            Renewal_Due_Date=next_renewal,
            Grace_Period_End_Date=grace_end,
            Plan_Amount=_to_decimal(calc["plan_base_amount"]),
            Addon_Amount=_to_decimal(calc["recurring_addon_amount"]),
            Discount_Amount=_to_decimal(calc["discount_amount"]),
            Coupon_Code=calc["coupon_code"] or None,
            Coupon_Discount=_to_decimal(calc["coupon_discount"]),
            Taxable_Amount=_to_decimal(calc["taxable_amount"]),
            PlanNetAmount=float(calc["net_amount"]),
            PlangrossAmount=float(calc["subtotal"]),
            PlanTaxAmount=float(calc["tax_amount"]),
            TaxPercentage=float(calc["tax_percentage"]),
            TaxAmount=float(calc["tax_amount"]),
            Total_Amount=_to_decimal(calc["net_amount"]),
            Currency=curr,
            RequestedPlan_Id=target_plan,
            Requestedusers=po.Entitled_Users,
            Requested_By=getattr(actor, "username", None) or "System",
            status="pending_payment",
            Renewal_Status="payment_pending",
            Payment_Status="pending",
            Created_By=actor,
            Updated_By=actor,
        )
    except IntegrityError:
        # Concurrent double-click race condition -> return the winning record
        existing_ren = Renewal.objects.filter(Cycle_Key=cycle_key, Is_Deleted=False).select_related(
            "Purchase_Order_Id", "Purchase_Invoice_Id"
        ).first()
        if existing_ren:
            return {
                "reused": True,
                "subscription": sub,
                "purchase_order": existing_ren.Purchase_Order_Id,
                "purchase_invoice": existing_ren.Purchase_Invoice_Id,
                "renewal": existing_ren,
                "calculation": calc,
            }
        raise

    snap = _snapshot_sub(sub)
    _record_history(
        sub,
        "renewal_order_created",
        snap,
        snap,
        f"Renewal PO {po.Purchase_Id} & Invoice {inv.Invoice_No} created for {curr} {calc['net_amount']} ({cycle_start} to {cycle_end}). Awaiting payment.",
        actor,
    )

    return {
        "reused": False,
        "subscription": sub,
        "purchase_order": po,
        "purchase_invoice": inv,
        "renewal": ren,
        "calculation": calc,
    }


def complete_renewal_payment(purchase, invoice, payment=None):
    """
    Called ONLY after verified full payment (webhook / settled transaction / zero invoice).
    EXTENDS the existing Subscriptions record IN-PLACE (keeps the same Subscription_Id!).
    Idempotent: duplicate webhook calls are safe no-ops.
    """
    sub_id = purchase.Subscription_Id_id
    if not sub_id:
        raise ValidationError({"Error": "Renewal purchase order is missing its linked Subscription."})

    with transaction.atomic():
        sub = Subscriptions.objects.select_for_update().get(pk=sub_id)
        ren = (
            Renewal.objects.select_for_update()
            .filter(Purchase_Order_Id=purchase, Is_Deleted=False)
            .first()
        )
        if not ren:
            ren = (
                Renewal.objects.select_for_update()
                .filter(Purchase_Invoice_Id=invoice, Is_Deleted=False)
                .first()
            )
        if ren and str(ren.Renewal_Status or "").lower() in ("renewed", "completed"):
            return ren  # Idempotent: already extended!

        today = timezone.localdate()
        old_snap = _snapshot_sub(sub)
        billing_cycle = (ren.Billing_Cycle if ren else None) or sub.SubscriptionPeriod or "Monthly"

        # Recalculate Scenario 3 if payment arrived after full expiry
        pay_dt = (payment.Created_Date.date() if (payment and payment.Created_Date) else today)
        dates = compute_renewal_scenario_dates(sub, billing_cycle, payment_date=pay_dt)
        new_start = dates["start_date"]
        new_end = dates["end_date"]
        next_renewal = dates["next_renewal_date"]

        target_plan = (ren.RequestedPlan_Id if ren else None) or purchase.Plan_Id or sub.Plan_Id

        # EXTEND existing Subscriptions row IN-PLACE (preserve Subscription_Id!)
        sub.start_date = new_start
        sub.end_date = new_end
        sub.Next_Renewal_Date = next_renewal
        sub.Renewal_Date = today
        sub.Billing_Anchor_Day = dates["anchor_day"]
        sub.Grace_Period_End_Date = None
        sub.status = "active"
        sub.is_trial = False
        sub.Last_Payment_Status = "paid"
        sub.SubscriptionPeriod = dates["billing_cycle"]
        if target_plan:
            sub.Plan_Id = target_plan
            sub.Plan_Name = target_plan.Plan_Name or sub.Plan_Name
        if ren:
            if ren.Plan_Amount:
                sub.UnitPrice = float(ren.Plan_Amount)
            sub.TaxAmount = float(ren.TaxAmount or 0)
            sub.TaxPercentage = float(ren.TaxPercentage or sub.TaxPercentage or 0)
            sub.discount = float((ren.Discount_Amount or ZERO) + (ren.Coupon_Discount or ZERO))
            sub.SuscriptionAmount = float(ren.Total_Amount or invoice.Total_Amount or sub.SuscriptionAmount)
        sub.Scheduled_Plan_Id = None
        sub.Subscription_History = f"Renewed via {purchase.Purchase_Id} / {invoice.Invoice_No} ({new_start} to {new_end})"
        sub.Updated_Date = timezone.now()
        sub.save()

        # Update PurchaseActivation order status
        purchase.Payment_Status = "Paid"
        purchase.Activation_Status = "Activated"
        purchase.Activation_Date = timezone.now()
        purchase.License_Valid_From = new_start
        purchase.License_Valid_To = new_end
        purchase.Activation_Timeline = purchase.build_default_timeline()
        purchase.save(update_fields=[
            "Payment_Status", "Activation_Status", "Activation_Date",
            "License_Valid_From", "License_Valid_To", "Activation_Timeline", "Updated_Date",
        ])

        # Record coupon redemption idempotently
        actor = getattr(payment, "Created_By", None) or invoice.Created_By or sub.Updated_By or sub.Created_By
        if ren and ren.Coupon_Code:
            coupon_obj = SubscriptionCoupon.objects.filter(Coupon_Code__iexact=ren.Coupon_Code, Is_Deleted=False).first()
            if coupon_obj and not SubscriptionCouponRedemption.objects.filter(Billing_Reference=invoice.Invoice_No).exists():
                SubscriptionCouponRedemption.objects.create(
                    Coupon_Id=coupon_obj,
                    Subscription_Id=sub,
                    Organization_Id=sub.Organization_Id,
                    Original_Amount=_to_decimal((ren.Plan_Amount or ZERO) + (ren.Addon_Amount or ZERO)),
                    Discount_Amount=_to_decimal(ren.Coupon_Discount),
                    Final_Amount=_to_decimal(ren.Total_Amount or invoice.Total_Amount),
                    Currency_Code=ren.Currency or "INR",
                    Billing_Reference=invoice.Invoice_No,
                    Created_By=actor,
                    Updated_By=actor,
                )

        if ren:
            ren.new_Subscription_id = sub
            ren.Renewal_Start_Date = new_start
            ren.Renewal_End_Date = new_end
            ren.Renewal_Due_Date = next_renewal
            ren.Renewal_Status = "renewed"
            ren.status = "completed"
            ren.Payment_Status = "paid"
            ren.Renewed_Date = timezone.now()
            ren.Renewed_By = actor
            ren.Approved_By = actor
            ren.Approved_Date = timezone.now()
            ren.save()

        # Keep Account summary synced
        if sub.Customer_Id:
            acc = sub.Customer_Id
            acc.Next_Renewal = _to_iso(next_renewal)
            acc.Subscribed_Plan = sub.Plan_Name
            acc.Account_Status = "Active"
            acc.save(update_fields=["Next_Renewal", "Subscribed_Plan", "Account_Status"])

        new_snap = _snapshot_sub(sub)
        _record_history(
            sub,
            "renewed",
            old_snap,
            new_snap,
            f"Subscription {sub.Subscription_Id} extended to {new_start} – {new_end} via {purchase.Purchase_Id} / {invoice.Invoice_No}.",
            actor,
        )

        # Schedule confirmation email & notification outside DB lock!
        sub_pk = sub.id
        inv_no = invoice.Invoice_No
        po_no = purchase.Purchase_Id
        def _post_commit():
            try:
                from CRMSuperAdmin.tasks import send_renewal_confirmation
                send_renewal_confirmation.delay(sub_pk, po_no, inv_no)
            except Exception:
                logger.exception("Failed queuing send_renewal_confirmation for sub %s", sub_pk)
        transaction.on_commit(_post_commit)
        return ren


def generate_renewal_payment_link(subscription_identifier, user, *, payload=None, send_email=True, fallback_origin=""):
    """Create/reuse renewal PO + Invoice and return signed customer checkout URL (no Superadmin login)."""
    from CRMSuperAdmin.purchase_invoice_delivery import SALT, send_invoice_email
    from django.urls import reverse

    init = initiate_renewal_order(subscription_identifier, user, payload or {}, renewal_mode=(payload or {}).get("Renewal_Mode") or "manual")
    inv = init["purchase_invoice"]
    po = init["purchase_order"]
    ren = init["renewal"]

    try:
        checkout_path = reverse("purchase-invoice-pay")
    except Exception:
        checkout_path = "/superadmin/PurchaseInvoicePay/"

    base_url = (getattr(settings, "PURCHASE_INVOICE_PUBLIC_ORIGIN", "") or fallback_origin or "").rstrip("/")
    token = signing.dumps(inv.pk, salt=SALT)
    pay_url = f"{base_url}{checkout_path}?token={token}" if base_url else f"{checkout_path}?token={token}"

    email_sent = False
    email_error = None
    recipient = None
    if send_email:
        try:
            recipient, _, _ = send_invoice_email(inv, checkout_path, fallback_origin=fallback_origin)
            inv.Sent_To_Email = recipient
            inv.Sent_At = timezone.now()
            inv.save(update_fields=["Sent_To_Email", "Sent_At"])
            email_sent = True
            RenewalReminderLog.objects.create(
                Subscription_Id=init["subscription"],
                Reminder_Type="payment_link",
                Channel="email",
                Recipient_Email=recipient,
                Subject=f"Renewal Payment Link: {inv.Invoice_No}",
                Message=f"Renewal PO {po.Purchase_Id} / Invoice {inv.Invoice_No} payment link sent.",
                Status="sent",
                Sent_At=timezone.now(),
                Created_By=user if getattr(user, "pk", None) else None,
            )
        except Exception as exc:
            email_error = str(exc)
            RenewalReminderLog.objects.create(
                Subscription_Id=init["subscription"],
                Reminder_Type="payment_link",
                Channel="email",
                Recipient_Email=(getattr(init["subscription"].Customer_Id, "Mail", None) or None),
                Subject=f"Renewal Payment Link: {inv.Invoice_No}",
                Message=f"Failed sending payment link for {inv.Invoice_No}.",
                Status="failed",
                Error_Message=email_error,
                Sent_At=timezone.now(),
                Created_By=user if getattr(user, "pk", None) else None,
            )

    return {
        "reused": init["reused"],
        "subscription_id": init["subscription"].id,
        "subscription_no": init["subscription"].Subscription_Id,
        "purchase_order_id": po.id,
        "purchase_order_no": po.Purchase_Id,
        "invoice_id": inv.id,
        "invoice_no": inv.Invoice_No,
        "renewal_id": ren.Renewal_Id,
        "payment_url": pay_url,
        "amount": float(inv.Total_Amount or 0),
        "currency": inv.Currency or "INR",
        "email_sent": email_sent,
        "email_error": email_error,
        "recipient_email": recipient,
    }


@transaction.atomic
def extend_grace_period(subscription_identifier, user, extension_days, reason):
    """Extend a subscription's grace period with validation & full audit trail."""
    sub = resolve_subscription(subscription_identifier, lock=True)
    if str(sub.status or "").strip().lower() == "cancelled":
        raise ValidationError({"Error": "Cannot extend grace period of a cancelled subscription."})
    try:
        days = int(extension_days)
    except (TypeError, ValueError):
        raise ValidationError({"Extension_Days": "Must be a valid integer between 1 and 30."})
    if days < 1 or days > 30:
        raise ValidationError({"Extension_Days": "Extension days must be between 1 and 30."})
    clean_reason = str(reason or "").strip()
    if not clean_reason:
        raise ValidationError({"Reason": "Reason is required to extend the grace period."})

    old_snap = _snapshot_sub(sub)
    today = timezone.localdate()
    base_date = max(
        d for d in (resolve_grace_period_end(sub), sub.end_date, today) if d is not None
    )
    new_grace_end = base_date + timedelta(days=days)
    sub.Grace_Period_End_Date = new_grace_end
    sub.Grace_Period_Days = max(int(sub.Grace_Period_Days or 0), (new_grace_end - (sub.end_date or today)).days)
    if sub.end_date and today > sub.end_date:
        sub.status = "grace_period"
    sub.Updated_By = user
    sub.Updated_Date = timezone.now()
    sub.save()

    new_snap = _snapshot_sub(sub)
    _record_history(
        sub,
        "grace_period_extended",
        old_snap,
        new_snap,
        f"Grace period extended by {days} day(s) until {new_grace_end.isoformat()}. Reason: {clean_reason}",
        user,
    )
    return sub


# ---------------------------------------------------------------------------
# Backward-compatible helpers kept for existing callers / tests
# ---------------------------------------------------------------------------

def initiate_renewal_payment(subscription_identifier, user, payload=None):
    return initiate_renewal_order(subscription_identifier, user, payload, renewal_mode="manual")


def process_manual_renewal(subscription_identifier, user, payload=None):
    """
    Redirected to unified PO -> Invoice -> Pending Payment workflow.
    Never directly extends subscription dates or simulates payment success!
    """
    return initiate_renewal_order(subscription_identifier, user, payload, renewal_mode="manual")


def process_batch_renewals(subscription_ids, user, payload=None):
    payload = payload or {}
    if not isinstance(subscription_ids, (list, tuple)) or not subscription_ids:
        raise ValidationError({"Subscription_Ids": "Provide at least one subscription ID."})
    succeeded, failed = [], []
    for sub_ident in subscription_ids:
        try:
            res = initiate_renewal_order(sub_ident, user, payload, renewal_mode="manual")
            succeeded.append({
                "subscription_id": res["subscription"].id,
                "subscription_no": res["subscription"].Subscription_Id,
                "purchase_order_no": res["purchase_order"].Purchase_Id,
                "invoice_no": res["purchase_invoice"].Invoice_No,
                "renewal_id": res["renewal"].Renewal_Id,
                "amount": res["calculation"]["net_amount"],
                "reused": res["reused"],
            })
        except Exception as exc:
            failed.append({"subscription_id": sub_ident, "error": str(getattr(exc, "detail", exc))})
    return {
        "total": len(subscription_ids),
        "succeeded_count": len(succeeded),
        "failed_count": len(failed),
        "succeeded": succeeded,
        "failed": failed,
    }


@transaction.atomic
def modify_renewal_terms(subscription_identifier, user, payload):
    payload = payload or {}
    sub = resolve_subscription(subscription_identifier, lock=True)
    if str(sub.status or "").strip().lower() == "cancelled":
        raise ValidationError({"Error": "Cannot modify terms of a cancelled subscription."})
    old_snap = _snapshot_sub(sub)

    if payload.get("Billing_Cycle") or payload.get("SubscriptionPeriod"):
        _, canonical_cycle = normalize_billing_cycle(payload.get("Billing_Cycle") or payload.get("SubscriptionPeriod"))
        sub.SubscriptionPeriod = canonical_cycle
    if payload.get("Next_Renewal_Date"):
        parsed_date = _parse_date(payload.get("Next_Renewal_Date"))
        if not parsed_date:
            raise ValidationError({"Next_Renewal_Date": "Invalid YYYY-MM-DD date."})
        sub.Next_Renewal_Date = parsed_date
    if payload.get("Grace_Period_Days") is not None:
        grace = int(payload.get("Grace_Period_Days"))
        if grace < 0 or grace > 180:
            raise ValidationError({"Grace_Period_Days": "Must be between 0 and 180 days."})
        sub.Grace_Period_Days = grace
    if payload.get("Auto_Renewal_Flag") is not None:
        if not isinstance(payload.get("Auto_Renewal_Flag"), bool):
            raise ValidationError({"Auto_Renewal_Flag": "Must be true or false."})
        sub.Auto_Renewal_Flag = payload.get("Auto_Renewal_Flag")
    if payload.get("UnitPrice") is not None:
        sub.UnitPrice = float(_to_decimal(payload.get("UnitPrice")))
    if payload.get("Discount_Amount") is not None:
        sub.discount = float(_to_decimal(payload.get("Discount_Amount")))
    if payload.get("Scheduled_Plan_Id"):
        plan = Plan.objects.filter(id=payload.get("Scheduled_Plan_Id"), Is_Deleted=False).first()
        if not plan:
            raise NotFound("Scheduled plan not found.")
        if sub.Product_Id_id and plan.Product_id and plan.Product_id != sub.Product_Id_id:
            raise ValidationError({"Scheduled_Plan_Id": "Selected plan belongs to a different product."})
        sub.Scheduled_Plan_Id = plan
    if payload.get("Renewal_Remarks") is not None:
        sub.Renewal_Remarks = str(payload.get("Renewal_Remarks") or "")

    calc = calculate_renewal_amount(sub, payload)
    sub.TaxPercentage = float(calc["tax_percentage"])
    sub.TaxAmount = float(calc["tax_amount"])
    sub.SuscriptionAmount = float(calc["net_amount"])
    sub.Updated_By = user
    sub.Updated_Date = timezone.now()
    sub.save()

    new_snap = _snapshot_sub(sub)
    _record_history(sub, "renewal_terms_modified", old_snap, new_snap, payload.get("Remarks") or "Renewal terms updated.", user)
    return sub, calc


def send_renewal_reminder(
    subscription_identifier,
    user=None,
    *,
    reminder_type="manual",
    channel="both",
    custom_subject=None,
    custom_body=None,
    recipient_email=None,
    dedupe_key=None,
    cycle_end_date=None,
    next_reminder_date=None,
    include_payment_link=False,
    fallback_origin="",
):
    """Send email and/or in-app renewal reminder with cycle-bound deduplication."""
    if channel not in ("both", "email", "in_app"):
        raise ValidationError({"Channel": "Choose email, in_app or both."})
    if dedupe_key and RenewalReminderLog.objects.filter(Dedupe_Key=dedupe_key, Is_Deleted=False).exists():
        return None  # Already sent for this cycle & milestone!

    sub = resolve_subscription(subscription_identifier, lock=False)
    eff_date = resolve_effective_renewal_date(sub)
    recipient = str(recipient_email or "").strip() or (getattr(sub.Customer_Id, "Mail", None) or "").strip()

    pay_url = None
    if include_payment_link:
        try:
            link_res = generate_renewal_payment_link(
                sub.id, user, send_email=False, fallback_origin=fallback_origin
            )
            pay_url = link_res["payment_url"]
        except Exception as exc:
            logger.warning("Could not attach payment link to reminder for %s: %s", sub.Subscription_Id, exc)

    subject = custom_subject or f"Subscription Renewal Reminder: {sub.Subscription_Id}"
    body = custom_body or (
        f"Hello {sub.Customer_Name or 'Customer'},\n\n"
        f"Your subscription {sub.Subscription_Id} ({sub.Plan_Name or 'Plan'}) "
        f"is due for renewal on {_to_iso(eff_date) or 'upcoming date'} "
        f"for {sub.Currency_Code or 'INR'} {float(_to_decimal(sub.SuscriptionAmount)):.2f}.\n"
        + (f"\nRenew securely here: {pay_url}\n" if pay_url else "")
    )

    status_val = "sent"
    err_msg = None

    if channel in ("email", "both"):
        try:
            if not recipient:
                raise ValueError("Customer email address is missing.")
            validate_email(recipient)
            try:
                _, canonical_cycle_label = normalize_billing_cycle(sub.SubscriptionPeriod or "Monthly")
            except Exception:
                canonical_cycle_label = sub.SubscriptionPeriod or "Monthly"

            is_confirmed = reminder_type == "renewal_confirmation"
            if is_confirmed:
                heading = "Renewal Confirmed"
                badge_label = "Payment verified & subscription extended"
                header_bg = "linear-gradient(135deg,#047857 0%,#10b981 100%)"
                header_color = "#059669"
                intro_text = (
                    f"Thank you! Your renewal payment for {sub.Subscription_Id} has been verified "
                    f"and your subscription is active through {_to_iso(sub.end_date) or 'the next period'}."
                )
            elif reminder_type == "grace_period":
                heading = "Grace Period Reminder"
                badge_label = "Action required to avoid service interruption"
                header_bg = "linear-gradient(135deg,#b45309 0%,#f59e0b 100%)"
                header_color = "#d97706"
                intro_text = (
                    f"Your subscription {sub.Subscription_Id} is currently in its grace period. "
                    "Please complete renewal payment promptly to keep uninterrupted access."
                )
            elif reminder_type == "expired":
                heading = "Subscription Expired"
                badge_label = "Renew to reactivate access"
                header_bg = "linear-gradient(135deg,#be123c 0%,#f43f5e 100%)"
                header_color = "#e11d48"
                intro_text = (
                    f"Your subscription {sub.Subscription_Id} has expired. "
                    "Your data is safely preserved — renew below to reactivate access immediately."
                )
            else:
                heading = "Subscription Renewal Reminder"
                badge_label = f"Upcoming renewal for {sub.Subscription_Id}"
                header_bg = "linear-gradient(135deg,#4c1d95 0%,#6222cc 100%)"
                header_color = "#5b21b6"
                intro_text = (
                    f"Your subscription {sub.Subscription_Id} is approaching its renewal date. "
                    "Review your plan summary below and renew securely anytime."
                )

            currency_sym = "$" if (sub.Currency_Code or "INR").upper() == "USD" else "₹"
            html_body = render_to_string(
                "renewal_reminder_email.html",
                {
                    "subject": subject,
                    "heading": heading,
                    "badge_label": badge_label,
                    "header_bg": header_bg,
                    "header_color": header_color,
                    "is_confirmed": is_confirmed,
                    "customer_name": sub.Customer_Name or "Customer",
                    "intro_text": custom_body if (custom_body and not is_confirmed) else intro_text,
                    "custom_message": custom_body if (custom_body and is_confirmed) else "",
                    "subscription_id": sub.Subscription_Id or f"SUB-{sub.id}",
                    "product_name": getattr(sub.Product_Id, "Product_Name", None) or "",
                    "plan_name": sub.Plan_Name or "Plan",
                    "billing_cycle": canonical_cycle_label,
                    "renewal_date": _to_iso(eff_date) or "",
                    "amount_display": f"{currency_sym}{float(_to_decimal(sub.SuscriptionAmount)):,.2f}",
                    "pay_url": pay_url if not is_confirmed else None,
                },
            )
            msg = EmailMultiAlternatives(
                subject=subject,
                body=body,
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None)
                or getattr(settings, "EMAIL_HOST_USER", None)
                or "noreply@pegatto.local",
                to=[recipient],
            )
            msg.attach_alternative(html_body, "text/html")
            msg.send(fail_silently=False)
        except Exception as exc:
            status_val = "failed" if channel == "email" else "partial"
            err_msg = str(exc)

    if channel in ("in_app", "both"):
        try:
            if not sub.Organization_Id_id or not getattr(user, "id", None):
                raise ValueError("Organization and sender user are required for in-app notification.")
            UserNotification.objects.create(
                Organization_Id=sub.Organization_Id,
                Notification_Id=_next_prefixed_id(UserNotification, "Notification_Id", "NOT", 9),
                NotificationModule="Subscriptions",
                Notificationname=subject,
                NotificationMsg=body,
                Created_By=user,
                Updated_By=user,
            )
        except Exception as exc:
            logger.warning("Failed creating in-app renewal notification: %s", exc)
            status_val = "partial" if channel == "both" and status_val == "sent" else "failed"
            err_msg = "; ".join(filter(None, [err_msg, str(exc)]))

    log_entry = RenewalReminderLog.objects.create(
        Subscription_Id=sub,
        Reminder_Type=reminder_type,
        Channel=channel,
        Recipient_Email=recipient or None,
        Subject=subject[:255],
        Message=body,
        Status=status_val,
        Error_Message=err_msg,
        Sent_At=timezone.now(),
        Cycle_End_Date=cycle_end_date or sub.end_date,
        Dedupe_Key=dedupe_key,
        Next_Reminder_Date=next_reminder_date,
        Created_By=user if getattr(user, "pk", None) else None,
    )
    if user and getattr(user, "pk", None):
        snap = _snapshot_sub(sub)
        _record_history(sub, "renewal_reminder_sent", snap, snap, f"Renewal reminder ({reminder_type}) status={status_val}.", user)
    return log_entry


def generate_renewal_quote(subscription_identifier, user, payload=None):
    """Create a ProformaInvoice quote record linked to the subscription."""
    res = initiate_renewal_order(subscription_identifier, user, payload, renewal_mode="manual")
    calc = res["calculation"]
    inv = res["purchase_invoice"]
    proforma = ProformaInvoice.objects.create(
        Organization_Id=res["subscription"].Organization_Id,
        Subscription_Id=res["subscription"],
        Customer_Id=res["subscription"].Customer_Id,
        ProformaInvoice_Date=timezone.now(),
        ProformaInvoiceAmount=float(calc["taxable_amount"]),
        TaxAmount=float(calc["tax_amount"]),
        NetAmount=float(calc["net_amount"]),
        ProformaInvoice_Status="generated",
        Payment_Status="pending",
        Email_Sent_Flag=False,
        Created_By=user,
        Updated_By=user,
    )
    return {
        "proforma_invoice": proforma,
        "quote_no": f"QT-{proforma.id:06d}",
        "valid_until": (timezone.localdate() + timedelta(days=int((payload or {}).get("Valid_Days") or 15))).isoformat(),
        "purchase_invoice": inv,
        "calculation": calc,
        "email_sent": False,
        "email_error": None,
    }


def build_renewal_detail_payload(subscription):
    """Build 5-tab right-panel payload: Overview, Pricing, Orders & Payments, Reminders, History."""
    renewals_map, txn_map, po_map = _get_latest_renewal_context([subscription.id])
    latest_ren = renewals_map.get(subscription.id)
    latest_txn = txn_map.get(latest_ren.Purchase_Invoice_Id_id) if (latest_ren and latest_ren.Purchase_Invoice_Id_id) else None
    latest_po = po_map.get(subscription.id)

    paid_ids = _resolve_paid_subscription_ids([subscription.id])
    summary = serialize_renewal_row(
        subscription,
        paid_sub_ids=paid_ids,
        latest_renewal=latest_ren,
        latest_txn=latest_txn,
        latest_po=latest_po,
    )
    overview = fetch_subscription_renewal_context(subscription)
    calc = calculate_renewal_amount(subscription)
    calc_json = {k: v for k, v in calc.items() if not k.startswith("_") and k not in ("target_plan", "addons", "coupon")}
    calc_json["target_plan_id"] = calc["target_plan"].id if calc["target_plan"] else None
    calc_json["target_plan_name"] = calc["target_plan"].Plan_Name if calc["target_plan"] else subscription.Plan_Name

    # Orders & Payments (Modern PurchaseActivation / PurchaseInvoice / PurchasePaymentTransaction + read-only legacy)
    pos = list(
        PurchaseActivation.objects.filter(
            Subscription_Id=subscription,
            Order_Type="renewal",
            Is_Deleted=False,
        ).order_by("-id")[:25]
    )
    po_ids = [p.id for p in pos]
    pinvs = list(
        PurchaseInvoice.objects.filter(
            Purchase_Id_id__in=po_ids,
            Is_Deleted=False,
        ).order_by("-id")[:25]
    ) if po_ids else []
    pinv_ids = [i.id for i in pinvs]
    ptxns = list(
        PurchasePaymentTransaction.objects.filter(
            Invoice_Id_id__in=pinv_ids,
            Is_Deleted=False,
        ).order_by("-id")[:50]
    ) if pinv_ids else []

    orders_out = []
    inv_by_po = {}
    for inv in pinvs:
        inv_by_po.setdefault(inv.Purchase_Id_id, []).append(inv)
    txns_by_inv = {}
    for t in ptxns:
        txns_by_inv.setdefault(t.Invoice_Id_id, []).append(t)

    for po in pos:
        po_invs = inv_by_po.get(po.id, [])
        first_inv = po_invs[0] if po_invs else None
        inv_txns = txns_by_inv.get(first_inv.id, []) if first_inv else []
        last_txn = inv_txns[0] if inv_txns else None
        paid_total = sum(
            _to_decimal(t.Amount) for t in inv_txns if str(t.Status or "").lower() == "success"
        )
        inv_total = _to_decimal(first_inv.Total_Amount) if first_inv else _to_decimal(po.Amount)
        orders_out.append({
            "purchase_order_id": po.id,
            "Purchase_Order_No": po.Purchase_Id,
            "Order_Date": _to_iso(po.Purchase_Date),
            "Order_Type": po.Order_Type or "renewal",
            "Order_Status": po.Activation_Status or "Pending",
            "invoice_id": first_inv.id if first_inv else None,
            "Invoice_No": first_inv.Invoice_No if first_inv else None,
            "Invoice_Date": _to_iso(first_inv.Invoice_Date) if first_inv else None,
            "Invoice_Amount": float(inv_total),
            "Invoice_Status": first_inv.Status if first_inv else None,
            "Payment_Status": last_txn.Status if last_txn else (first_inv.Status if first_inv else po.Payment_Status),
            "Payment_Method": last_txn.Payment_Method if last_txn else (first_inv.Payment_Method if first_inv else None),
            "Transaction_Id": (last_txn.Payment_Ref_No or last_txn.Transaction_Id) if last_txn else None,
            "Payment_Date": _to_iso(first_inv.Payment_Date) if (first_inv and first_inv.Payment_Date) else None,
            "Outstanding_Amount": float(max(ZERO, inv_total - paid_total)),
            "Currency": po.Currency or "INR",
            "attempts": [
                {
                    "id": t.id,
                    "Transaction_Id": t.Transaction_Id,
                    "Payment_Ref_No": t.Payment_Ref_No,
                    "Amount": float(_to_decimal(t.Amount)),
                    "Payment_Method": t.Payment_Method,
                    "Status": t.Status,
                    "Created_Date": _to_iso(t.Created_Date),
                }
                for t in inv_txns
            ],
        })

    # Legacy read-only invoices/payments fallback for historical continuity
    legacy_invoices = [
        {
            "id": inv.id,
            "Invoice_No": inv.Invoice_Id or inv.Invoice_Code or f"INV-{inv.id}",
            "Invoice_Date": _to_iso(inv.Invoice_Date),
            "Total_Amount": float(_to_decimal(inv.NetAmount)),
            "Payment_Status": inv.Payment_Status or "Pending",
            "source": "legacy",
        }
        for inv in Invoice.objects.filter(Subscription_Id=subscription, Is_Deleted=False).order_by("-id")[:15]
    ]

    # Reminders
    reminders_out = [
        {
            "id": r.id,
            "Reminder_Date": _to_iso(r.Sent_At),
            "Reminder_Type": r.Reminder_Type,
            "Recipient_Email": r.Recipient_Email or "",
            "Channel": r.Channel,
            "Subject": r.Subject,
            "Message": r.Message,
            "Status": r.Status,
            "Error_Message": r.Error_Message or "",
            "Next_Reminder_Date": _to_iso(getattr(r, "Next_Reminder_Date", None)),
            "Sent_At": _to_iso(r.Sent_At),
        }
        for r in RenewalReminderLog.objects.filter(Subscription_Id=subscription, Is_Deleted=False)
        .order_by("-Sent_At", "-id")[:30]
    ]

    # Renewal History (unified + legacy read-only)
    renewal_history = [
        {
            "id": ren.id,
            "Renewal_Id": ren.Renewal_Id,
            "Previous_Start_Date": _to_iso(ren.Previous_Start_Date),
            "Previous_End_Date": _to_iso(ren.Previous_End_Date),
            "Renewal_Start_Date": _to_iso(ren.Renewal_Start_Date),
            "Renewal_End_Date": _to_iso(ren.Renewal_End_Date),
            "Renewal_Amount": float(_to_decimal(ren.Total_Amount if ren.Total_Amount else ren.PlanNetAmount)),
            "Currency": ren.Currency or "INR",
            "Renewal_Mode": ren.Renewal_Mode or "manual",
            "Order_No": ren.Purchase_Order_Id.Purchase_Id if ren.Purchase_Order_Id_id else None,
            "Invoice_No": (
                ren.Purchase_Invoice_Id.Invoice_No
                if ren.Purchase_Invoice_Id_id
                else (ren.Invoice_id.Invoice_Id if ren.Invoice_id_id else None)
            ),
            "Payment_Status": ren.Payment_Status or "",
            "Renewal_Status": ren.Renewal_Status or ren.status or "",
            "Renewed_By": (
                getattr(ren.Renewed_By, "username", None)
                or ren.Requested_By
                or None
            ),
            "Renewed_Date": _to_iso(ren.Renewed_Date or ren.Approved_Date or ren.Created_Date),
        }
        for ren in Renewal.objects.filter(
            Q(old_Subscription_id=subscription) | Q(new_Subscription_id=subscription),
            Is_Deleted=False,
        )
        .select_related("Purchase_Order_Id", "Purchase_Invoice_Id", "Invoice_id", "Renewed_By")
        .order_by("-id")[:30]
    ]

    return {
        "subscription": summary,
        "overview": overview,
        "pricing": calc_json,
        "calculation": calc_json,
        "orders_payments": {
            "orders": orders_out,
            "legacy_invoices": legacy_invoices,
        },
        "reminders": {
            "billing_email": overview["Customer_Email"],
            "logs": reminders_out,
            "schedule_milestones": list(REMINDER_SCHEDULE_DAYS),
        },
        "renewal_history": renewal_history,
        "history": [
            serialize_subscription_history_entry(h)
            for h in SubscriptionHistory.objects.filter(Subscription_Id=subscription, Is_Deleted=False)
            .select_related("Created_By")
            .order_by("-Created_Date", "-id")[:30]
        ],
    }
