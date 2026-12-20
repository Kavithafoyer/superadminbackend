"""Service layer for Subscription Renewals & Expiry management."""

from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import logging
import re

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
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
    compute_subscription_usage_overview,
    serialize_subscription_history_entry,
    serialize_subscription_lifecycle_row,
)

logger = logging.getLogger(__name__)

ZERO = Decimal("0.00")
HUNDRED = Decimal("100.00")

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
    "due_this_week": "Due This Week",
    "grace_period": "Grace Period",
    "overdue": "Overdue",
    "expired": "Expired",
    "trial": "Trial",
    "pending_payment": "Pending Payment",
    "suspended": "Suspended",
    "cancelled": "Cancelled",
}

ALLOWED_RENEWAL_SORT_FIELDS = {
    "id": "id",
    "subscription_no": "Subscription_Id",
    "subscription_id": "Subscription_Id",
    "customer": "Customer_Name",
    "customer_name": "Customer_Name",
    "product": "Product_Id__Product_Name",
    "plan": "Plan_Name",
    "cycle": "SubscriptionPeriod",
    "renewal_date": "Next_Renewal_Date",
    "end_date": "end_date",
    "amount": "SuscriptionAmount",
    "status": "status",
}


def _to_decimal(value, default=ZERO):
    if value is None or value == "":
        return default
    try:
        dec = Decimal(str(value))
        if not dec.is_finite():
            return default
        return dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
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


def normalize_billing_cycle(raw_cycle):
    """Return (months, canonical_label) for a billing cycle string."""
    key = str(raw_cycle or "monthly").strip().lower().replace("-", "_")
    months = BILLING_CYCLE_MONTHS.get(key)
    if not months:
        if "year" in key or "annual" in key:
            months = 12
        elif "half" in key or "6" in key:
            months = 6
        elif "quarter" in key or "3" in key:
            months = 3
        elif "month" in key:
            months = 1
        else:
            raise ValidationError({"Billing_Cycle": f"Invalid billing cycle '{raw_cycle}'."})
    return months, CANONICAL_CYCLES[months]


def calculate_renewal_period_dates(start_date, billing_cycle):
    """Calculate inclusive end_date and Next_Renewal_Date for a renewal cycle."""
    months, canonical_cycle = normalize_billing_cycle(billing_cycle)
    next_renewal_date = start_date + relativedelta(months=months)
    end_date = next_renewal_date - timedelta(days=1)
    return end_date, next_renewal_date, canonical_cycle


def _next_prefixed_id(model_cls, field_name, prefix, width=9):
    """Safely generate the next sequential prefixed code within max_length=20."""
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$", re.IGNORECASE)
    max_num = 0
    for code in model_cls.objects.values_list(field_name, flat=True):
        if not code:
            continue
        match = pattern.match(str(code).strip())
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f"{prefix}{max_num + 1:0{width}d}"


def resolve_effective_renewal_date(sub):
    """Return the effective renewal/expiry date for a subscription."""
    return (
        getattr(sub, "Next_Renewal_Date", None)
        or getattr(sub, "Trial_End_Date", None)
        or getattr(sub, "end_date", None)
    )


def normalize_renewal_status(sub, today=None):
    """Classify a subscription's renewal status code and display label."""
    today = today or timezone.localdate()
    raw = str(getattr(sub, "status", "") or "").strip().lower()
    eff_date = resolve_effective_renewal_date(sub)
    grace_days = int(getattr(sub, "Grace_Period_Days", 0) or 0)

    if getattr(sub, "Cancelled_Date", None) or raw == "cancelled":
        return "cancelled", RENEWAL_STATUS_LABELS["cancelled"]
    if getattr(sub, "Suspended_Date", None) or raw == "suspended":
        return "suspended", RENEWAL_STATUS_LABELS["suspended"]
    if raw == "pending_payment":
        return "pending_payment", RENEWAL_STATUS_LABELS["pending_payment"]
    if raw == "grace_period":
        if eff_date and eff_date + timedelta(days=grace_days) < today:
            return "expired", RENEWAL_STATUS_LABELS["expired"]
        return "grace_period", RENEWAL_STATUS_LABELS["grace_period"]
    if raw == "expired":
        return "expired", RENEWAL_STATUS_LABELS["expired"]

    if raw == "trial" or (getattr(sub, "is_trial", False) and raw != "active"):
        if eff_date and eff_date < today:
            return "expired", RENEWAL_STATUS_LABELS["expired"]
        if eff_date and eff_date <= today + timedelta(days=7):
            return "due_this_week", RENEWAL_STATUS_LABELS["due_this_week"]
        return "trial", RENEWAL_STATUS_LABELS["trial"]

    if eff_date:
        if eff_date < today:
            overdue_days = (today - eff_date).days
            if grace_days > 0 and overdue_days <= grace_days:
                return "grace_period", RENEWAL_STATUS_LABELS["grace_period"]
            return "overdue", RENEWAL_STATUS_LABELS["overdue"]
        if eff_date <= today + timedelta(days=7):
            return "due_this_week", RENEWAL_STATUS_LABELS["due_this_week"]

    return "upcoming", RENEWAL_STATUS_LABELS["upcoming"]


def resolve_subscription(identifier, *, lock=False):
    """Resolve a subscription by numeric PK or Subscription_Id string (e.g. SUB1001)."""
    if identifier is None or str(identifier).strip() == "":
        raise ValidationError({"Subscription_Id": "This field is required."})

    base_qs = Subscriptions.objects.filter(Is_Deleted=False)
    ident_str = str(identifier).strip()

    if lock:
        # Lock only the Subscriptions row without outer-joined nullable FKs (PostgreSQL FOR UPDATE constraint).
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
    ).prefetch_related("AllocatedAddons", "Storage_Id", "Addtionaluser_Id")

    sub = qs.filter(id=int(ident_str)).first() if ident_str.isdigit() else None
    if not sub:
        sub = qs.filter(Subscription_Id__iexact=ident_str).first()
    if not sub:
        raise NotFound(f"Subscription '{ident_str}' not found.")
    return sub


def _base_renewal_queryset():
    """Return non-deleted, non-archived, non-superseded Subscriptions queryset."""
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
    """Apply renewal tabs, dropdown filters, search, and sorting."""
    qs = _base_renewal_queryset()
    today = timezone.localdate()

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

    cycle = str(params.get("Cycle") or params.get("Billing_Cycle") or params.get("SubscriptionPeriod") or "").strip()
    if cycle and cycle.lower() not in ("all", "all cycles"):
        if cycle.lower() in ("annual", "yearly"):
            qs = qs.filter(Q(SubscriptionPeriod__icontains="year") | Q(SubscriptionPeriod__icontains="annual"))
        elif cycle.lower() in ("half_yearly", "half-yearly", "half yearly"):
            qs = qs.filter(Q(SubscriptionPeriod__icontains="half") | Q(SubscriptionPeriod__icontains="semi"))
        else:
            qs = qs.filter(SubscriptionPeriod__icontains=cycle)

    search = str(params.get("search") or "").strip()
    if search:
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
        )

    tab_or_status = ""
    if include_tab:
        tab_or_status = str(
            params.get("tab")
            or params.get("Renewal_Status")
            or params.get("Status")
            or params.get("status")
            or ""
        ).strip().lower().replace(" ", "_")

    week_cutoff = today + timedelta(days=7)
    if tab_or_status and tab_or_status not in ("all", "all_renewals", "all_status"):
        if tab_or_status == "upcoming":
            qs = qs.filter(
                Q(Next_Renewal_Date__gt=week_cutoff)
                | Q(Next_Renewal_Date__isnull=True, Trial_End_Date__gt=week_cutoff)
                | Q(Next_Renewal_Date__isnull=True, Trial_End_Date__isnull=True, end_date__gt=week_cutoff)
            ).exclude(status__in=["expired", "grace_period", "suspended"])
        elif tab_or_status in ("due_this_week", "due_in_7_days", "renewal_due"):
            qs = qs.filter(
                Q(Next_Renewal_Date__range=[today, week_cutoff])
                | Q(Next_Renewal_Date__isnull=True, Trial_End_Date__range=[today, week_cutoff])
                | Q(Next_Renewal_Date__isnull=True, Trial_End_Date__isnull=True, end_date__range=[today, week_cutoff])
            ).exclude(status__in=["expired", "suspended"])
        elif tab_or_status in ("auto_renew", "auto_renew_active"):
            qs = qs.filter(Auto_Renewal_Flag=True).exclude(status__in=["expired", "suspended"])
        elif tab_or_status in ("manual", "manual_renewal"):
            qs = qs.filter(Q(Auto_Renewal_Flag=False) | Q(Auto_Renewal_Flag__isnull=True)).exclude(
                status__in=["expired", "suspended"]
            )
        elif tab_or_status in ("grace_overdue", "grace_period_&_overdue", "overdue", "grace_period", "expired"):
            qs = qs.filter(
                Q(status__iexact="grace_period")
                | Q(status__iexact="expired")
                | Q(Next_Renewal_Date__lt=today)
                | Q(Next_Renewal_Date__isnull=True, Trial_End_Date__lt=today)
                | Q(Next_Renewal_Date__isnull=True, Trial_End_Date__isnull=True, end_date__lt=today)
            )
        elif tab_or_status == "trial":
            qs = qs.filter(Q(status__iexact="trial") | Q(is_trial=True))
        elif tab_or_status == "pending_payment":
            qs = qs.filter(status__iexact="pending_payment")

    sort_by = str(params.get("sort_by") or "id").strip().lower()
    sort_dir = str(params.get("sort_dir") or "desc").strip().lower()
    orm_field = ALLOWED_RENEWAL_SORT_FIELDS.get(sort_by, "id")
    prefix = "" if sort_dir == "asc" else "-"
    return qs.order_by(f"{prefix}{orm_field}", "-id")


def serialize_renewal_row(sub, paid_sub_ids=None, today=None):
    """Serialize one subscription for the Renewals & Expiry table."""
    today = today or timezone.localdate()
    base = serialize_subscription_lifecycle_row(sub, paid_sub_ids=paid_sub_ids)
    eff_date = resolve_effective_renewal_date(sub)
    days_remaining = (eff_date - today).days if eff_date else None
    ren_code, ren_label = normalize_renewal_status(sub, today=today)

    prev_sub_no = None
    if getattr(sub, "previous_subscription_id", None):
        prev_obj = getattr(sub, "previous_subscription", None)
        prev_sub_no = (getattr(prev_obj, "Subscription_Id", None) if prev_obj else None) or f"SUB-{sub.previous_subscription_id}"
    cust_email = (getattr(sub.Customer_Id, "Mail", None) or "").strip() if getattr(sub, "Customer_Id_id", None) and sub.Customer_Id else ""

    base.update({
        "Effective_Renewal_Date": _to_iso(eff_date),
        "Days_Remaining": days_remaining,
        "Renewal_Status": ren_code,
        "Renewal_Status_Label": ren_label,
        "Renewal_Amount": float(sub.SuscriptionAmount or 0),
        "Scheduled_Plan_Id": getattr(sub, "Scheduled_Plan_Id_id", None),
        "Scheduled_Plan_Name": (
            sub.Scheduled_Plan_Id.Plan_Name if getattr(sub, "Scheduled_Plan_Id_id", None) and sub.Scheduled_Plan_Id else None
        ),
        "Renewal_Remarks": getattr(sub, "Renewal_Remarks", None) or "",
        "previous_subscription_id": getattr(sub, "previous_subscription_id", None),
        "previous_subscription_no": prev_sub_no,
        "Customer_Email": cust_email,
    })
    return base


def build_renewal_kpi(params):
    """Compute the 4 KPI cards shown on the Renewals & Expiry page."""
    qs = filter_subscription_renewals_qs(params or {}, include_tab=False)
    rows = list(qs)
    today = timezone.localdate()

    tracked = len(rows)
    pipeline_amount = Decimal("0.00")
    auto_renew_count = 0
    due_in_7_days = 0
    overdue_expired = 0

    for sub in rows:
        pipeline_amount += _to_decimal(sub.SuscriptionAmount, ZERO)
        if bool(sub.Auto_Renewal_Flag):
            auto_renew_count += 1
        code, _ = normalize_renewal_status(sub, today=today)
        eff_date = resolve_effective_renewal_date(sub)
        if code in ("grace_period", "overdue", "expired"):
            overdue_expired += 1
        elif eff_date and today <= eff_date <= today + timedelta(days=7):
            due_in_7_days += 1

    auto_renew_pct = round((auto_renew_count / tracked) * 100, 1) if tracked > 0 else 0.0
    return {
        "status": True,
        "tracked_subscriptions": tracked,
        "pipeline_amount": float(pipeline_amount),
        "auto_renew_enabled_count": auto_renew_count,
        "auto_renew_pct": auto_renew_pct,
        "due_in_7_days_count": due_in_7_days,
        "overdue_expired_count": overdue_expired,
    }


def fetch_subscription_renewal_context(subscription):
    """Step 2: Retrieve full customer, organization, plan, price, addons, users, and storage."""
    today = timezone.localdate()
    eff_date = resolve_effective_renewal_date(subscription)
    days_remaining = (eff_date - today).days if eff_date else None
    ren_code, ren_label = normalize_renewal_status(subscription, today=today)

    addons = []
    for addon in subscription.AllocatedAddons.filter(Is_Deleted=False):
        addons.append({
            "id": addon.id,
            "Addon_Code": addon.Addon_Code or addon.AddonMaster_Id,
            "Addon_Name": addon.Addon_Name,
            "Billing_Cycle": addon.Billing_Cycle or "monthly",
            "Price": float(_to_decimal(addon.Price)),
            "TaxPercentage": float(_to_decimal(addon.TaxPercentage)),
            "TotalAmount": float(_to_decimal(addon.TotalAmount or addon.Price)),
            "Currency_Code": addon.Currency_code or subscription.Currency_Code or "INR",
        })

    user_packs = [
        {
            "id": u.id,
            "AdditionalUser_Id": u.AdditionalUser_Id,
            "No_Of_Users": int(u.No_Of_Users or 0),
            "Amount_Per_User": float(_to_decimal(u.Amount_Per_User)),
            "Total_Amount": float(_to_decimal(u.Total_Amount)),
        }
        for u in subscription.Addtionaluser_Id.filter(Is_Deleted=False)
    ]
    storage_packs = [
        {
            "id": st.id,
            "Storage_Id": st.Storage_Id,
            "Name": st.Name or f"{st.Storage_Size} GB",
            "Storage_Size": int(st.Storage_Size or 0),
            "Price": float(_to_decimal(st.Price)),
            "TotalAmount": float(_to_decimal(st.TotalAmount or st.Price)),
        }
        for st in subscription.Storage_Id.filter(Is_Deleted=False)
    ]

    cust = subscription.Customer_Id
    org = subscription.Organization_Id
    prod = subscription.Product_Id
    plan = subscription.Plan_Id
    sched_plan = getattr(subscription, "Scheduled_Plan_Id", None)

    return {
        "subscription": {
            "id": subscription.id,
            "Subscription_Id": subscription.Subscription_Id or f"SUB-{subscription.id}",
            "Subscription_Name": subscription.Subscription_Name or "",
            "status": subscription.status,
            "Renewal_Status": ren_code,
            "Renewal_Status_Label": ren_label,
            "Billing_Cycle": subscription.SubscriptionPeriod or (plan.billing_cycle if plan else "Monthly"),
            "start_date": _to_iso(subscription.start_date),
            "end_date": _to_iso(subscription.end_date),
            "Renewal_Date": _to_iso(subscription.Renewal_Date),
            "Next_Renewal_Date": _to_iso(eff_date),
            "Days_Remaining": days_remaining,
            "Auto_Renewal_Flag": bool(subscription.Auto_Renewal_Flag),
            "Grace_Period_Days": int(subscription.Grace_Period_Days or 0),
            "is_trial": bool(subscription.is_trial),
            "Trial_Start_Date": _to_iso(subscription.Trial_Start_Date),
            "Trial_End_Date": _to_iso(subscription.Trial_End_Date),
            "UnitPrice": float(_to_decimal(subscription.UnitPrice)),
            "SuscriptionAmount": float(_to_decimal(subscription.SuscriptionAmount)),
            "discount": float(_to_decimal(subscription.discount)),
            "TaxPercentage": float(_to_decimal(subscription.TaxPercentage)),
            "TaxAmount": float(_to_decimal(subscription.TaxAmount)),
            "Currency_Code": subscription.Currency_Code or "INR",
            "previous_subscription_id": subscription.previous_subscription_id,
            "Renewal_Remarks": getattr(subscription, "Renewal_Remarks", None) or "",
        },
        "customer": {
            "id": cust.id if cust else None,
            "Account_Id": getattr(cust, "Account_Id", None) if cust else None,
            "Customer_Name": (
                subscription.Customer_Name
                or (getattr(cust, "Organization_Name", None) if cust else None)
                or (getattr(cust, "Contact_Name", None) if cust else None)
                or "Valued Customer"
            ),
            "Email": getattr(cust, "Mail", None) if cust else None,
            "Phone": getattr(cust, "Phone_No", None) if cust else None,
        },
        "organization": {
            "id": org.id if org else None,
            "Organization_Name": getattr(org, "Organization_Name", None) if org else None,
        },
        "product": {
            "id": prod.id if prod else None,
            "Product_Name": getattr(prod, "Product_Name", None) if prod else None,
            "Product_Code": getattr(prod, "Product_Code", None) if prod else None,
        },
        "plan": {
            "id": plan.id if plan else None,
            "Plan_Id": getattr(plan, "Plan_Id", None) if plan else None,
            "Plan_Name": subscription.Plan_Name or (getattr(plan, "Plan_Name", None) if plan else None),
            "billing_cycle": getattr(plan, "billing_cycle", None) if plan else None,
            "UnitPrice": float(_to_decimal(getattr(plan, "UnitPrice", 0))) if plan else 0.0,
            "TotalAmount": float(_to_decimal(getattr(plan, "TotalAmount", 0))) if plan else 0.0,
            "TaxPercentage": float(_to_decimal(getattr(plan, "TaxPercentage", 0))) if plan else 0.0,
        },
        "scheduled_plan": {
            "id": sched_plan.id,
            "Plan_Id": sched_plan.Plan_Id,
            "Plan_Name": sched_plan.Plan_Name,
            "billing_cycle": sched_plan.billing_cycle,
            "UnitPrice": float(_to_decimal(sched_plan.UnitPrice)),
            "TotalAmount": float(_to_decimal(sched_plan.TotalAmount)),
        }
        if sched_plan
        else None,
        "users": {
            "Base_Users": int(subscription.Base_Users or 0),
            "Additional_Users": int(subscription.Additional_users or 0),
            "Total_Licensed_Users": int(subscription.Base_Users or 0) + int(subscription.Additional_users or 0),
            "Packs": user_packs,
        },
        "storage": {
            "Basestorage_Size": int(subscription.Basestorage_Size or 0),
            "Additional_Storage": int(subscription.Additional_storage or 0),
            "Total_Storage_GB": int(subscription.Basestorage_Size or 0) + int(subscription.Additional_storage or 0),
            "Packs": storage_packs,
        },
        "addons": addons,
    }


def _resolve_plan_cycle_price(plan, months):
    """Resolve base pre-tax price from a Plan according to billing cycle."""
    if not plan:
        return ZERO
    if months == 1 and _to_decimal(getattr(plan, "Planmonth_price", 0)) > ZERO:
        return _to_decimal(plan.Planmonth_price)
    if months == 12 and _to_decimal(getattr(plan, "Planyear_price", 0)) > ZERO:
        return _to_decimal(plan.Planyear_price)
    if _to_decimal(getattr(plan, "UnitPrice", 0)) > ZERO:
        return _to_decimal(plan.UnitPrice)
    return _to_decimal(getattr(plan, "TotalAmount", 0))


def _resolve_coupon_discount(coupon_code, subscription, target_plan, subtotal):
    """Validate SubscriptionCoupon and compute discount amount."""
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

    today = timezone.localdate()
    if (coupon.Valid_From and today < coupon.Valid_From) or (coupon.Valid_To and today > coupon.Valid_To):
        raise ValidationError({"Coupon_Code": "Coupon is outside its validity window."})

    if coupon.Applicable_Products.exists() and subscription.Product_Id_id:
        if not coupon.Applicable_Products.filter(id=subscription.Product_Id_id).exists():
            raise ValidationError({"Coupon_Code": "Coupon is not valid for this product."})
    if coupon.Applicable_Plans.exists() and target_plan:
        if not coupon.Applicable_Plans.filter(id=target_plan.id).exists():
            raise ValidationError({"Coupon_Code": "Coupon is not valid for the selected plan."})

    if coupon.Maximum_Redemptions is not None:
        used_total = SubscriptionCouponRedemption.objects.filter(Coupon_Id=coupon, Is_Deleted=False).count()
        if used_total >= coupon.Maximum_Redemptions:
            raise ValidationError({"Coupon_Code": "Coupon maximum redemptions reached."})

    if subscription.Organization_Id_id and coupon.Redemptions_Per_Tenant:
        used_org = SubscriptionCouponRedemption.objects.filter(
            Coupon_Id=coupon,
            Organization_Id_id=subscription.Organization_Id_id,
            Is_Deleted=False,
        ).count()
        if used_org >= coupon.Redemptions_Per_Tenant:
            raise ValidationError({"Coupon_Code": "Tenant coupon redemption limit reached."})

    dtype = str(coupon.Discount_Type or "percentage").strip().lower()
    dval = _to_decimal(coupon.Discount_Value)
    if "percent" in dtype or dtype == "%":
        disc = (subtotal * dval / HUNDRED).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        disc = dval
    return coupon, min(subtotal, max(ZERO, disc))


def calculate_renewal_amount(subscription, payload=None):
    """Step 3: Calculate renewal pricing from plan, addons, users, storage, discounts & taxes."""
    payload = payload or {}
    today = timezone.localdate()

    # 1. Target plan & cycle
    req_plan_id = payload.get("New_Plan_Id") or payload.get("Plan_Id")
    if req_plan_id:
        target_plan = Plan.objects.filter(id=req_plan_id, Is_Deleted=False).first()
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

    # 2. Base plan price
    plan_changed = bool(target_plan and target_plan.id != subscription.Plan_Id_id)
    cycle_changed = str(subscription.SubscriptionPeriod or "").strip().lower() != canonical_cycle.lower()

    if payload.get("Custom_Unit_Price") is not None:
        plan_base_amount = _to_decimal(payload.get("Custom_Unit_Price"))
    elif plan_changed or cycle_changed:
        plan_base_amount = _resolve_plan_cycle_price(target_plan, months)
    elif _to_decimal(subscription.UnitPrice) > ZERO:
        plan_base_amount = _to_decimal(subscription.UnitPrice)
    else:
        plan_base_amount = _resolve_plan_cycle_price(target_plan, months)

    # 3. Add-ons
    addon_ids = payload.get("Addon_Ids")
    if addon_ids is not None:
        addons_qs = AddonMaster.objects.filter(id__in=addon_ids, Is_Deleted=False)
    else:
        addons_qs = subscription.AllocatedAddons.filter(Is_Deleted=False)
    addons_list = list(addons_qs)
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
    for addon in addons_list:
        addon_price = _to_decimal(addon.Price) if _to_decimal(addon.Price) > ZERO else _to_decimal(addon.TotalAmount)
        addons_amount += addon_price
        line_items.append({
            "Item_Type": "addon",
            "Addon_Id": addon.id,
            "Description": addon.Addon_Name or addon.Addon_Code or "Add-on",
            "Quantity": 1,
            "UnitPrice": float(addon_price),
            "Amount": float(addon_price),
        })

    # 4. Additional users & storage
    user_packs = list(subscription.Addtionaluser_Id.filter(Is_Deleted=False))
    users_amount = ZERO
    for up in user_packs:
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

    storage_packs = list(subscription.Storage_Id.filter(Is_Deleted=False))
    storage_amount = ZERO
    for sp in storage_packs:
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

    # 4b. Server & Operation costs (match Create Subscription total formula)
    server_cost = max(ZERO, _to_decimal(payload.get("Server_cost"), _to_decimal(subscription.Server_cost)))
    operation_cost = max(ZERO, _to_decimal(payload.get("Operation_cost"), _to_decimal(subscription.Operation_cost)))
    if server_cost > ZERO:
        line_items.append({
            "Item_Type": "server_cost",
            "Description": "Server Cost",
            "Quantity": 1,
            "UnitPrice": float(server_cost),
            "Amount": float(server_cost),
        })
    if operation_cost > ZERO:
        line_items.append({
            "Item_Type": "operation_cost",
            "Description": "Operation Cost",
            "Quantity": 1,
            "UnitPrice": float(operation_cost),
            "Amount": float(operation_cost),
        })

    # 5. Tax percentage & lump-sum legacy fallback
    if payload.get("Tax_Percentage") is not None:
        tax_pct = _to_decimal(payload.get("Tax_Percentage"))
    elif target_plan and _to_decimal(getattr(target_plan, "TaxPercentage", 0)) > ZERO:
        tax_pct = _to_decimal(target_plan.TaxPercentage)
    else:
        tax_pct = _to_decimal(subscription.TaxPercentage)

    subtotal = (
        plan_base_amount + addons_amount + users_amount + storage_amount + server_cost + operation_cost
    ).quantize(Decimal("0.01"))
    is_free_plan = bool(target_plan and str(target_plan.Plantype or "").strip().lower() == "free")
    if subtotal == ZERO and not is_free_plan and not plan_changed and _to_decimal(subscription.SuscriptionAmount) > ZERO:
        gross = _to_decimal(subscription.SuscriptionAmount)
        factor = Decimal("1.00") + (tax_pct / HUNDRED)
        plan_base_amount = (gross / factor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if factor > ZERO else gross
        subtotal = plan_base_amount
        line_items[0]["UnitPrice"] = float(plan_base_amount)
        line_items[0]["Amount"] = float(plan_base_amount)

    # 6. Discounts (explicit amount, percentage, subscription default, or coupon)
    coupon_obj = None
    discount_amount = ZERO
    if payload.get("Coupon_Code"):
        coupon_obj, discount_amount = _resolve_coupon_discount(payload.get("Coupon_Code"), subscription, target_plan, subtotal)
    elif payload.get("Discount_Amount") is not None:
        discount_amount = min(subtotal, max(ZERO, _to_decimal(payload.get("Discount_Amount"))))
    elif payload.get("Discount_Percentage") is not None:
        dpct = max(ZERO, min(HUNDRED, _to_decimal(payload.get("Discount_Percentage"))))
        discount_amount = (subtotal * dpct / HUNDRED).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    elif _to_decimal(subscription.discount) > ZERO and not plan_changed:
        discount_amount = min(subtotal, _to_decimal(subscription.discount))

    taxable_amount = max(ZERO, (subtotal - discount_amount).quantize(Decimal("0.01")))
    explicit_tax_amt = payload.get("Tax_Amount")
    if explicit_tax_amt is not None and str(explicit_tax_amt).strip() != "":
        tax_amount = max(ZERO, _to_decimal(explicit_tax_amt)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if taxable_amount > ZERO:
            tax_pct = ((tax_amount * HUNDRED) / taxable_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        tax_amount = (taxable_amount * tax_pct / HUNDRED).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    net_amount = (taxable_amount + tax_amount).quantize(Decimal("0.01"))

    # 7. Proposed validity dates for Step 6
    if subscription.end_date and subscription.end_date >= today and not subscription.is_trial:
        proposed_start = subscription.end_date + timedelta(days=1)
    else:
        proposed_start = today
    proposed_end, proposed_next_renewal, _ = calculate_renewal_period_dates(proposed_start, canonical_cycle)

    return {
        "target_plan": target_plan,
        "billing_cycle": canonical_cycle,
        "addons": addons_list,
        "coupon": coupon_obj,
        "currency_code": subscription.Currency_Code or (target_plan.Currency_Type if target_plan else None) or "INR",
        "plan_base_amount": float(plan_base_amount),
        "addons_amount": float(addons_amount),
        "users_amount": float(users_amount),
        "storage_amount": float(storage_amount),
        "server_cost": float(server_cost),
        "operation_cost": float(operation_cost),
        "subtotal": float(subtotal),
        "discount_amount": float(discount_amount),
        "taxable_amount": float(taxable_amount),
        "tax_percentage": float(tax_pct),
        "tax_amount": float(tax_amount),
        "net_amount": float(net_amount),
        "line_items": line_items,
        "proposed_start_date": _to_iso(proposed_start),
        "proposed_end_date": _to_iso(proposed_end),
        "proposed_next_renewal_date": _to_iso(proposed_next_renewal),
        "_start_date_obj": proposed_start,
        "_end_date_obj": proposed_end,
        "_next_renewal_obj": proposed_next_renewal,
    }


def _create_renewal_invoice_and_lines(subscription, calc, user, *, payment_status="Pending", target_sub=None):
    """Create a Renewal Invoice and its InvoiceLineItems."""
    inv_sub = target_sub or subscription
    inv_code = _next_prefixed_id(Invoice, "Invoice_Id", "INV", 9)
    invoice = Invoice.objects.create(
        Organization_Id=subscription.Organization_Id,
        Subscription_Id=inv_sub,
        Product_Id=subscription.Product_Id,
        Invoice_Id=inv_code,
        Invoice_Code=inv_code,
        Customer_Id=subscription.Customer_Id,
        InvoiceFor="Subscription Renewal",
        Invoice_Date=timezone.now(),
        InvoiceAmount=float(calc["taxable_amount"]),
        TaxAmount=float(calc["tax_amount"]),
        NetAmount=float(calc["net_amount"]),
        Payment_Status=payment_status,
        Created_By=user,
        Updated_By=user,
    )
    tax_pct = float(calc["tax_percentage"])
    for item in calc["line_items"]:
        amt = _to_decimal(item["Amount"])
        item_tax = (amt * _to_decimal(tax_pct) / HUNDRED).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        InvoiceLineItem.objects.create(
            Invoice_Id=invoice,
            Product_Id=subscription.Product_Id,
            Subscription_Id=inv_sub,
            Plan_Id=calc["target_plan"],
            Item_Type=item["Item_Type"],
            Description=item["Description"],
            Quantity=int(item.get("Quantity") or 1),
            UnitPrice=float(item["UnitPrice"]),
            TaxPercentage=tax_pct,
            TaxAmount=float(item_tax),
            TotalAmount=float(amt + item_tax),
        )
    return invoice


def _record_history(subscription, action, old_data, new_data, remarks, user):
    SubscriptionHistory.objects.create(
        Subscription_Id=subscription,
        Action=action[:30],
        Old_Data=old_data,
        New_Data=new_data,
        Remarks=remarks,
        Created_By=user,
        Updated_By=user,
        Created_Date=timezone.now(),
        Updated_Date=timezone.now(),
        Is_Deleted=False,
    )


def _snapshot_sub(sub):
    return {
        "Subscription_Id": sub.id,
        "Subscription_No": sub.Subscription_Id,
        "Plan_Id": sub.Plan_Id_id,
        "Plan_Name": sub.Plan_Name,
        "Status": sub.status,
        "Billing_Cycle": sub.SubscriptionPeriod,
        "Start_Date": _to_iso(sub.start_date),
        "End_Date": _to_iso(sub.end_date),
        "Next_Renewal_Date": _to_iso(sub.Next_Renewal_Date),
        "Amount": float(_to_decimal(sub.SuscriptionAmount)),
        "Auto_Renewal_Flag": bool(sub.Auto_Renewal_Flag),
    }


def _verify_or_record_renewal_payment(old_sub, calc, user, payload):
    """Step 4: Verify an existing customer payment or record a Superadmin renewal payment."""
    net_amount = _to_decimal(calc["net_amount"])
    payment_id = payload.get("Payment_Id")
    purchase_inv_id = payload.get("Purchase_Invoice_Id")

    if net_amount == ZERO and not payment_id and not purchase_inv_id:
        invoice = _create_renewal_invoice_and_lines(old_sub, calc, user, payment_status="Paid")
        return invoice, None, "not_required"

    if payment_id:
        payment = (
            Payments.objects.select_for_update()
            .filter(
                id=payment_id,
                Customer_Id=old_sub.Customer_Id,
                status__iexact="success",
                Is_Deleted=False,
                Is_Archived=False,
            )
            .first()
        )
        if not payment:
            raise ValidationError({"Payment_Id": "Successful customer payment record not found."})
        if _to_decimal(payment.paid_amount) < net_amount:
            raise ValidationError({"Payment_Id": "Paid amount is less than calculated renewal amount."})
        invoice = payment.Invoice_Id
        if not invoice:
            invoice = _create_renewal_invoice_and_lines(old_sub, calc, user, payment_status="Paid")
            payment.Invoice_Id = invoice
            payment.save(update_fields=["Invoice_Id", "Updated_Date"])
        else:
            if str(invoice.Payment_Status or "").strip().lower() != "paid":
                invoice.Payment_Status = "Paid"
                invoice.save(update_fields=["Payment_Status", "Updated_Date"])
        return invoice, payment, "paid"

    if purchase_inv_id:
        pinv = PurchaseInvoice.objects.select_for_update().filter(id=purchase_inv_id, Is_Deleted=False).first()
        if not pinv:
            raise NotFound("Purchase invoice not found.")
        if str(pinv.Status or "").strip().lower() != "paid":
            raise ValidationError({"Purchase_Invoice_Id": "Customer has not completed invoice payment yet."})
        if _to_decimal(pinv.Total_Amount) < net_amount:
            raise ValidationError({"Purchase_Invoice_Id": "Purchase invoice total does not cover renewal amount."})
        invoice = _create_renewal_invoice_and_lines(old_sub, calc, user, payment_status="Paid")
        payment = Payments.objects.create(
            Organization_Id=old_sub.Organization_Id,
            Subscription_Id=old_sub,
            Product_Id=old_sub.Product_Id,
            Invoice_Id=invoice,
            Payment_Id=_next_prefixed_id(Payments, "Payment_Id", "PAY", 9),
            Payment_Mode=pinv.Payment_Method or "Online Checkout",
            Transaction_No=pinv.Payment_Ref_No or pinv.Invoice_No,
            Customer_Name=old_sub.Customer_Name or "",
            Invoice_Date=timezone.localdate(),
            Payment_Date=timezone.localdate(),
            Customer_Id=old_sub.Customer_Id,
            InvoiceFor="Subscription Renewal",
            InvoiceAmount=float(calc["taxable_amount"]),
            TaxAmount=float(calc["tax_amount"]),
            NetAmount=float(calc["net_amount"]),
            grossAmount=float(calc["subtotal"]),
            paid_amount=float(pinv.Total_Amount or calc["net_amount"]),
            status="success",
            Created_By=user,
            Updated_By=user,
        )
        return invoice, payment, "paid"

    # Superadmin records payment directly
    paid_amount = _to_decimal(payload.get("Paid_Amount"), net_amount)
    if paid_amount < net_amount:
        raise ValidationError({"Paid_Amount": "Paid amount cannot be less than calculated renewal total."})

    payment_mode = str(payload.get("Payment_Mode") or "Manual / Bank Transfer").strip()
    transaction_no = str(payload.get("Transaction_No") or payload.get("Payment_Ref_No") or "").strip()
    pay_date = _parse_date(payload.get("Payment_Date")) or timezone.localdate()

    invoice = _create_renewal_invoice_and_lines(old_sub, calc, user, payment_status="Paid")
    payment = Payments.objects.create(
        Organization_Id=old_sub.Organization_Id,
        Subscription_Id=old_sub,
        Product_Id=old_sub.Product_Id,
        Invoice_Id=invoice,
        Payment_Id=_next_prefixed_id(Payments, "Payment_Id", "PAY", 9),
        Payment_Mode=payment_mode,
        Payment_details=payload.get("Payment_Details") or f"Manual renewal recorded by {getattr(user, 'username', 'SuperAdmin')}",
        Transaction_No=transaction_no or invoice.Invoice_Id,
        Customer_Name=old_sub.Customer_Name or "",
        Invoice_Date=timezone.localdate(),
        Payment_Date=pay_date,
        Customer_Id=old_sub.Customer_Id,
        InvoiceFor="Subscription Renewal",
        InvoiceAmount=float(calc["taxable_amount"]),
        TaxAmount=float(calc["tax_amount"]),
        NetAmount=float(calc["net_amount"]),
        grossAmount=float(calc["subtotal"]),
        paid_amount=float(paid_amount),
        status="success",
        Created_By=user,
        Updated_By=user,
    )
    return invoice, payment, "paid"


@transaction.atomic
def initiate_renewal_payment(subscription_identifier, user, payload=None):
    """Steps 1-4 (Customer Pays Path): Generate pending renewal Invoice + PurchaseInvoice + Renewal."""
    payload = payload or {}
    old_sub = resolve_subscription(subscription_identifier, lock=True)
    if str(old_sub.status or "").strip().lower() == "cancelled":
        raise ValidationError({"Error": "Cancelled subscriptions cannot be renewed."})

    calc = calculate_renewal_amount(old_sub, payload)
    invoice = _create_renewal_invoice_and_lines(old_sub, calc, user, payment_status="Pending")

    purchase = PurchaseActivation.objects.filter(Subscription_Id=old_sub, Is_Deleted=False).order_by("-id").first()
    pinv = PurchaseInvoice.objects.create(
        Organization_Id=old_sub.Organization_Id,
        Purchase_Id=purchase,
        Customer_Id=old_sub.Customer_Id,
        Customer_Name=old_sub.Customer_Name,
        Product_Id=old_sub.Product_Id,
        Plan_Id=calc["target_plan"],
        Plan_Edition_Name=(calc["target_plan"].Plan_Name if calc["target_plan"] else old_sub.Plan_Name),
        Invoice_Date=timezone.localdate(),
        Due_Date=timezone.localdate() + timedelta(days=7),
        Amount_Excl_Tax=_to_decimal(calc["taxable_amount"]),
        Tax_Percentage=_to_decimal(calc["tax_percentage"]),
        Tax_Amount=_to_decimal(calc["tax_amount"]),
        Total_Amount=_to_decimal(calc["net_amount"]),
        Currency=calc["currency_code"],
        Status="Pending",
        Notes=f"Renewal invoice for {old_sub.Subscription_Id} ({invoice.Invoice_Id})",
        Created_By=user,
        Updated_By=user,
    )

    ren_rec = Renewal.objects.create(
        Renewal_Id=_next_prefixed_id(Renewal, "Renewal_Id", "REN", 9),
        old_Subscription_id=old_sub,
        Product_Id=old_sub.Product_Id,
        Customer_Id=old_sub.Customer_Id,
        Customer_Name=(old_sub.Customer_Name or "")[:100],
        Producttype=(calc["target_plan"].Plan_Name if calc["target_plan"] else old_sub.Plan_Name) or "",
        PlanNetAmount=float(calc["net_amount"]),
        PlangrossAmount=float(calc["subtotal"]),
        PlanTaxAmount=float(calc["tax_amount"]),
        TaxPercentage=float(calc["tax_percentage"]),
        TaxAmount=float(calc["tax_amount"]),
        Invoice_id=invoice,
        InvoicegenFlag=True,
        RequestedPlan_Id=calc["target_plan"],
        Requestedusers=(old_sub.Base_Users or 0) + (old_sub.Additional_users or 0),
        status="pending_payment",
        Renewal_Status="pending_payment",
        Payment_Status="pending",
        Created_By=user,
        Updated_By=user,
    )

    old_snap = _snapshot_sub(old_sub)
    _record_history(
        old_sub,
        "renewal_initiated",
        old_snap,
        old_snap,
        f"Renewal invoice {invoice.Invoice_Id} / {pinv.Invoice_No} created awaiting customer payment.",
        user,
    )

    return {
        "subscription": old_sub,
        "renewal": ren_rec,
        "invoice": invoice,
        "purchase_invoice": pinv,
        "calculation": calc,
    }


@transaction.atomic
def process_manual_renewal(subscription_identifier, user, payload=None):
    """
    Execute the complete 6-step Manual Renewal Workflow:
    1. Select existing subscription (e.g., SUB1001)
    2. Fetch subscription details (customer, org, plan, price, addons, users, storage)
    3. Calculate renewal amount (plan, discounts, taxes, addons)
    4. Process payment (verify customer payment or record Superadmin payment)
    5. Create new subscription record (SUB1002 linked to SUB1001 via previous_subscription)
    6. Update validity (new start/end/next_renewal dates & activate SUB1002)
    """
    payload = payload or {}
    today = timezone.localdate()

    # Step 1: Select existing subscription
    old_sub = resolve_subscription(subscription_identifier, lock=True)

    if str(old_sub.status or "").strip().lower() == "cancelled":
        raise ValidationError({"Error": "Cancelled subscriptions cannot be renewed. Reactivate or create a new subscription."})

    existing_child = Subscriptions.objects.filter(
        previous_subscription=old_sub,
        Is_Deleted=False,
        status__iexact="active",
    ).first()
    if existing_child:
        raise ValidationError({
            "Error": f"Subscription {old_sub.Subscription_Id} has already been renewed to {existing_child.Subscription_Id}."
        })

    if not old_sub.Organization_Id_id or not old_sub.Customer_Id_id:
        raise ValidationError({"Error": "Subscription organization and customer are required for renewal."})

    # If caller explicitly requests customer-pay invoice generation first
    if bool(payload.get("Initiate_Payment_Only")):
        initiated = initiate_renewal_payment(old_sub.id, user, payload)
        return {
            "mode": "pending_payment",
            "old_subscription": old_sub,
            "new_subscription": None,
            "renewal": initiated["renewal"],
            "invoice": initiated["invoice"],
            "purchase_invoice": initiated["purchase_invoice"],
            "payment": None,
            "calculation": initiated["calculation"],
        }

    # Step 2 & Step 3: Fetch details & calculate renewal amount
    details_context = fetch_subscription_renewal_context(old_sub)
    calc = calculate_renewal_amount(old_sub, payload)
    target_plan = calc["target_plan"]
    billing_cycle = calc["billing_cycle"]

    # Step 4: Process payment
    invoice, payment, payment_status = _verify_or_record_renewal_payment(old_sub, calc, user, payload)

    # Step 5: Create new subscription record SUB1002 linked to SUB1001 via previous_subscription
    new_sub_code = _next_prefixed_id(Subscriptions, "Subscription_Id", "SUB", 9)
    new_start_date = calc["_start_date_obj"]
    new_end_date = calc["_end_date_obj"]
    next_renewal_date = calc["_next_renewal_obj"]

    auto_renew = (
        bool(payload.get("Auto_Renewal_Flag"))
        if payload.get("Auto_Renewal_Flag") is not None
        else bool(old_sub.Auto_Renewal_Flag)
    )
    grace_days = (
        int(payload.get("Grace_Period_Days"))
        if payload.get("Grace_Period_Days") is not None
        else int(old_sub.Grace_Period_Days or 0)
    )

    base_users = (
        int(target_plan.No_Of_Users or 0)
        if (target_plan and target_plan.id != old_sub.Plan_Id_id)
        else int(old_sub.Base_Users or (target_plan.No_Of_Users if target_plan else 0) or 0)
    )
    base_storage = (
        int(target_plan.AllocatedStorage or 0)
        if (target_plan and target_plan.id != old_sub.Plan_Id_id)
        else int(old_sub.Basestorage_Size or (target_plan.AllocatedStorage if target_plan else 0) or 0)
    )

    # Step 6: Update validity & activate new subscription
    new_sub = Subscriptions.objects.create(
        Organization_Id=old_sub.Organization_Id,
        Subscription_Id=new_sub_code,
        Customer_Name=old_sub.Customer_Name,
        Plan_Name=(target_plan.Plan_Name if target_plan else old_sub.Plan_Name),
        Product_Id=old_sub.Product_Id,
        Customer_Id=old_sub.Customer_Id,
        Plan_Id=target_plan,
        SubscriptionDate=today,
        Base_Users=base_users,
        Basestorage_Size=base_storage,
        UnitPrice=float(calc["plan_base_amount"]),
        Subscription_Name=old_sub.Subscription_Name or (target_plan.Plan_Name if target_plan else new_sub_code),
        SubscriptionPeriod=billing_cycle,
        discount=float(calc["discount_amount"]),
        TaxPercentage=float(calc["tax_percentage"]),
        TaxAmount=float(calc["tax_amount"]),
        Transaction_Type="Renewal",
        SuscriptionAmount=float(calc["net_amount"]),
        Is_Deleted=False,
        Is_Archived=False,
        status="active",
        previous_subscription=old_sub,
        start_date=new_start_date,
        end_date=new_end_date,
        is_trial=False,
        Server_cost=old_sub.Server_cost or 0,
        Operation_cost=old_sub.Operation_cost or 0,
        Additional_users=old_sub.Additional_users or 0,
        Additional_storage=old_sub.Additional_storage or 0,
        Additional_Addon=old_sub.Additional_Addon,
        Renewal_Date=today,
        Next_Renewal_Date=next_renewal_date,
        Last_Payment_Status=payment_status,
        Auto_Renewal_Flag=auto_renew,
        Subscription_History=f"Renewed from {old_sub.Subscription_Id} on {today.isoformat()}",
        Currency_Code=calc["currency_code"],
        Grace_Period_Days=grace_days,
        Created_By=user,
        Updated_By=user,
        Created_Date=timezone.now(),
        Updated_Date=timezone.now(),
    )

    # Carry forward M2M entitlements
    if calc["addons"]:
        new_sub.AllocatedAddons.set(calc["addons"])
    new_sub.Storage_Id.set(old_sub.Storage_Id.all())
    new_sub.Addtionaluser_Id.set(old_sub.Addtionaluser_Id.all())

    # Point Invoice, LineItems, Payments & TenantApplication to SUB1002
    invoice.Subscription_Id = new_sub
    invoice.save(update_fields=["Subscription_Id", "Updated_Date"])
    invoice.items.update(Subscription_Id=new_sub)

    if payment:
        payment.Subscription_Id = new_sub
        payment.save(update_fields=["Subscription_Id", "Updated_Date"])

    if calc["coupon"]:
        SubscriptionCouponRedemption.objects.create(
            Coupon_Id=calc["coupon"],
            Subscription_Id=new_sub,
            Organization_Id=new_sub.Organization_Id,
            Original_Amount=_to_decimal(calc["subtotal"]),
            Discount_Amount=_to_decimal(calc["discount_amount"]),
            Final_Amount=_to_decimal(calc["net_amount"]),
            Currency_Code=calc["currency_code"],
            Billing_Reference=invoice.Invoice_Id,
            Created_By=user,
            Updated_By=user,
        )

    ren_rec = Renewal.objects.create(
        Renewal_Id=_next_prefixed_id(Renewal, "Renewal_Id", "REN", 9),
        old_Subscription_id=old_sub,
        new_Subscription_id=new_sub,
        Product_Id=old_sub.Product_Id,
        Customer_Id=old_sub.Customer_Id,
        Customer_Name=(old_sub.Customer_Name or "")[:100],
        Producttype=(new_sub.Plan_Name or "")[:1000],
        PlanNetAmount=float(calc["net_amount"]),
        PlangrossAmount=float(calc["subtotal"]),
        PlanTaxAmount=float(calc["tax_amount"]),
        TaxPercentage=float(calc["tax_percentage"]),
        TaxAmount=float(calc["tax_amount"]),
        Invoice_id=invoice,
        InvoicegenFlag=True,
        Payment_id=payment,
        RequestedPlan_Id=target_plan,
        Requestedusers=base_users + int(new_sub.Additional_users or 0),
        Requested_By=getattr(user, "username", None) or getattr(user, "email", None) or "SuperAdmin",
        status="completed",
        Renewal_Status="completed",
        Payment_Status=payment_status,
        Approved_By=user,
        Approved_Date=timezone.now(),
        Created_By=user,
        Updated_By=user,
    )

    # Mark SUB1001 as superseded/archived so it is not double-counted
    old_snap = _snapshot_sub(old_sub)
    old_sub.Auto_Renewal_Flag = False
    old_sub.Renewal_Date = today
    old_sub.Is_Archived = True
    old_sub.Scheduled_Plan_Id = None
    if old_sub.end_date and old_sub.end_date < today:
        old_sub.status = "expired"
    old_sub.Subscription_History = f"Renewed to {new_sub.Subscription_Id} on {today.isoformat()}"
    old_sub.Updated_By = user
    old_sub.Updated_Date = timezone.now()
    old_sub.save()

    # Keep TenantApplication & Account summary synced to SUB1002
    old_sub.tenant_applications.update(subscription=new_sub)
    if old_sub.Customer_Id:
        acc = old_sub.Customer_Id
        acc.Next_Renewal = _to_iso(next_renewal_date)
        acc.Subscribed_Plan = new_sub.Plan_Name
        acc.Account_Status = "Active"
        acc.save(update_fields=["Next_Renewal", "Subscribed_Plan", "Account_Status"])

    new_snap = _snapshot_sub(new_sub)
    remarks = payload.get("Remarks") or f"Renewed {old_sub.Subscription_Id} -> {new_sub.Subscription_Id}."
    _record_history(old_sub, "renewed", old_snap, new_snap, remarks, user)
    _record_history(new_sub, "renewed_from_previous", old_snap, new_snap, remarks, user)

    return {
        "mode": "completed",
        "details": details_context,
        "calculation": calc,
        "old_subscription": old_sub,
        "new_subscription": new_sub,
        "renewal": ren_rec,
        "invoice": invoice,
        "payment": payment,
    }


def process_batch_renewals(subscription_ids, user, payload=None):
    """Process renewals independently for a batch of subscription IDs."""
    payload = payload or {}
    if not isinstance(subscription_ids, (list, tuple)) or not subscription_ids:
        raise ValidationError({"Subscription_Ids": "Provide at least one subscription ID."})

    succeeded = []
    failed = []
    for sub_ident in subscription_ids:
        try:
            with transaction.atomic():
                res = process_manual_renewal(sub_ident, user, payload)
                new_sub = res.get("new_subscription")
                old_sub = res.get("old_subscription")
                succeeded.append({
                    "old_subscription_id": old_sub.id,
                    "old_subscription_no": old_sub.Subscription_Id,
                    "new_subscription_id": new_sub.id if new_sub else None,
                    "new_subscription_no": new_sub.Subscription_Id if new_sub else None,
                    "renewal_id": res["renewal"].Renewal_Id,
                    "amount": res["calculation"]["net_amount"],
                    "mode": res["mode"],
                })
        except Exception as exc:
            failed.append({
                "subscription_id": sub_ident,
                "error": str(getattr(exc, "detail", exc)),
            })

    return {
        "total": len(subscription_ids),
        "succeeded_count": len(succeeded),
        "failed_count": len(failed),
        "succeeded": succeeded,
        "failed": failed,
    }


@transaction.atomic
def modify_renewal_terms(subscription_identifier, user, payload):
    """Update upcoming renewal terms (cycle, date, grace period, price, discount, scheduled plan)."""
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

    # Recalculate projected SuscriptionAmount after term edits
    calc = calculate_renewal_amount(sub, payload)
    sub.TaxPercentage = float(calc["tax_percentage"])
    sub.TaxAmount = float(calc["tax_amount"])
    sub.SuscriptionAmount = float(calc["net_amount"])
    sub.Updated_By = user
    sub.Updated_Date = timezone.now()
    sub.save()

    new_snap = _snapshot_sub(sub)
    _record_history(
        sub,
        "renewal_terms_modified",
        old_snap,
        new_snap,
        payload.get("Remarks") or "Renewal terms updated.",
        user,
    )
    return sub, calc


@transaction.atomic
def generate_renewal_quote(subscription_identifier, user, payload=None):
    """Create a ProformaInvoice renewal quote and optionally send it to the customer."""
    payload = payload or {}
    sub = resolve_subscription(subscription_identifier, lock=True)
    calc = calculate_renewal_amount(sub, payload)
    try:
        valid_days = max(1, int(payload.get("Valid_Days") or 15))
    except (TypeError, ValueError):
        valid_days = 15
    valid_until = (timezone.localdate() + timedelta(days=valid_days)).isoformat()
    remarks = str(payload.get("Remarks") or "").strip()

    proforma = ProformaInvoice.objects.create(
        Organization_Id=sub.Organization_Id,
        Subscription_Id=sub,
        Customer_Id=sub.Customer_Id,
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

    quote_no = f"QT-{proforma.id:06d}"
    email_sent = False
    email_error = None
    if bool(payload.get("Send_Email")):
        recipient = (payload.get("Recipient_Email") or getattr(sub.Customer_Id, "Mail", None) or "").strip()
        try:
            if not recipient:
                raise ValueError("Recipient email address is missing.")
            validate_email(recipient)
            subject = payload.get("Subject") or f"Renewal Quote {quote_no} for {sub.Subscription_Id} ({sub.Plan_Name})"
            body = payload.get("Message") or (
                f"Hello {sub.Customer_Name or 'Customer'},\n\n"
                f"Please find your renewal quote ({quote_no}) for subscription {sub.Subscription_Id}.\n"
                f"Plan: {calc['target_plan'].Plan_Name if calc['target_plan'] else sub.Plan_Name} ({calc['billing_cycle']})\n"
                f"Proposed Period: {calc['proposed_start_date']} to {calc['proposed_end_date']}\n"
                f"Subtotal: {calc['currency_code']} {calc['subtotal']}\n"
                f"Discount: {calc['currency_code']} {calc['discount_amount']}\n"
                f"Tax ({calc['tax_percentage']}%): {calc['currency_code']} {calc['tax_amount']}\n"
                f"Total Renewal Amount: {calc['currency_code']} {calc['net_amount']}\n"
                f"Valid Until: {valid_until}\n"
                + (f"\nNotes: {remarks}\n" if remarks else "")
            )
            msg = EmailMultiAlternatives(
                subject=subject,
                body=body,
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None)
                or getattr(settings, "EMAIL_HOST_USER", None)
                or "noreply@pegatto.local",
                to=[recipient],
            )
            msg.send(fail_silently=False)
            proforma.Email_Sent_Flag = True
            proforma.ProformaInvoice_Status = "sent"
            proforma.save(update_fields=["Email_Sent_Flag", "ProformaInvoice_Status", "Updated_Date"])
            email_sent = True
        except Exception as exc:
            email_error = str(exc)
            logger.warning("Failed sending renewal quote email for %s: %s", sub.Subscription_Id, exc)

    snap = _snapshot_sub(sub)
    _record_history(
        sub,
        "renewal_quote_generated",
        snap,
        snap,
        f"Renewal quote {quote_no} generated for {calc['currency_code']} {calc['net_amount']} (valid until {valid_until})."
        + (f" Notes: {remarks}" if remarks else ""),
        user,
    )
    return {
        "proforma_invoice": proforma,
        "quote_no": quote_no,
        "valid_until": valid_until,
        "remarks": remarks,
        "calculation": calc,
        "email_sent": email_sent,
        "email_error": email_error,
    }


def send_renewal_reminder(
    subscription_identifier,
    user=None,
    *,
    reminder_type="manual",
    channel="both",
    custom_subject=None,
    custom_body=None,
    recipient_email=None,
):
    """Send an email and/or in-app renewal reminder and persist RenewalReminderLog."""
    if channel not in ("both", "email", "in_app"):
        raise ValidationError({"Channel": "Choose email, in_app or both."})
    sub = resolve_subscription(subscription_identifier, lock=False)
    eff_date = resolve_effective_renewal_date(sub)
    recipient = (
        str(recipient_email or "").strip()
        or (getattr(sub.Customer_Id, "Mail", None) or "").strip()
    )

    subject = custom_subject or f"Subscription Renewal Reminder: {sub.Subscription_Id}"
    body = custom_body or (
        f"Hello {sub.Customer_Name or 'Customer'},\n\n"
        f"Your subscription {sub.Subscription_Id} ({sub.Plan_Name or 'Plan'}) "
        f"is scheduled for renewal on {_to_iso(eff_date) or 'upcoming date'} "
        f"for {sub.Currency_Code or 'INR'} {float(_to_decimal(sub.SuscriptionAmount)):.2f}.\n"
    )

    status_val = "sent"
    err_msg = None

    if channel in ("email", "both"):
        try:
            if not recipient:
                raise ValueError("Customer email address is missing.")
            validate_email(recipient)
            msg = EmailMultiAlternatives(
                subject=subject,
                body=body,
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None)
                or getattr(settings, "EMAIL_HOST_USER", None)
                or "noreply@pegatto.local",
                to=[recipient],
            )
            msg.send(fail_silently=False)
        except Exception as exc:
            status_val = "failed" if channel == "email" else "partial"
            err_msg = str(exc)

    if channel in ("in_app", "both"):
        try:
            if not sub.Organization_Id_id or not getattr(user, "id", None):
                raise ValueError("An organization and a sender are required for in-app delivery.")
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
        Created_By=user if getattr(user, "pk", None) else None,
    )

    if user and getattr(user, "pk", None):
        snap = _snapshot_sub(sub)
        _record_history(
            sub,
            "renewal_reminder_sent",
            snap,
            snap,
            f"Renewal reminder ({reminder_type}) status={status_val}.",
            user,
        )

    return log_entry


def build_renewal_detail_payload(subscription):
    """Aggregate Overview, Usage, Quote, Payment, and Reminders for the right detail panel."""
    paid_ids = _resolve_paid_subscription_ids([subscription.id])
    summary = serialize_renewal_row(subscription, paid_sub_ids=paid_ids)
    context = fetch_subscription_renewal_context(subscription)
    calculation = calculate_renewal_amount(subscription)
    usage = compute_subscription_usage_overview(subscription)

    # Quotes (ProformaInvoice)
    quotes = [
        {
            "id": q.id,
            "Quote_No": f"QT-{q.id:06d}",
            "Date": _to_iso(q.ProformaInvoice_Date),
            "Valid_Until": _to_iso((q.ProformaInvoice_Date + timedelta(days=15)).date()) if q.ProformaInvoice_Date else None,
            "Subtotal": float(_to_decimal(q.ProformaInvoiceAmount)),
            "TaxAmount": float(_to_decimal(q.TaxAmount)),
            "NetAmount": float(_to_decimal(q.NetAmount)),
            "Status": q.ProformaInvoice_Status or "generated",
            "Payment_Status": q.Payment_Status or "pending",
            "Email_Sent": bool(q.Email_Sent_Flag),
        }
        for q in ProformaInvoice.objects.filter(Subscription_Id=subscription, Is_Deleted=False).order_by("-id")[:20]
    ]

    # Invoices & Payments
    invoices_out = [
        {
            "id": inv.id,
            "source": "invoice",
            "Invoice_No": inv.Invoice_Id or inv.Invoice_Code or f"INV-{inv.id}",
            "Invoice_Date": _to_iso(inv.Invoice_Date),
            "Amount": float(_to_decimal(inv.InvoiceAmount)),
            "Tax_Amount": float(_to_decimal(inv.TaxAmount)),
            "Total_Amount": float(_to_decimal(inv.NetAmount)),
            "Payment_Status": inv.Payment_Status or "Pending",
            "Invoice_For": inv.InvoiceFor or "Subscription Renewal",
        }
        for inv in Invoice.objects.filter(Subscription_Id=subscription, Is_Deleted=False).order_by("-id")[:25]
    ]

    payments_out = [
        {
            "id": pay.id,
            "Payment_Id": pay.Payment_Id or f"PAY-{pay.id}",
            "Payment_Date": _to_iso(pay.Payment_Date),
            "Amount": float(_to_decimal(pay.paid_amount or pay.NetAmount)),
            "Payment_Mode": pay.Payment_Mode or "",
            "Transaction_No": pay.Transaction_No or "",
            "Status": pay.status or "",
        }
        for pay in Payments.objects.filter(Subscription_Id=subscription, Is_Deleted=False).order_by("-id")[:25]
    ]

    # Renewal chain (previous & child renewals)
    renewals_out = [
        {
            "id": ren.id,
            "Renewal_Id": ren.Renewal_Id,
            "Old_Subscription_Id": ren.old_Subscription_id_id,
            "Old_Subscription_No": getattr(ren.old_Subscription_id, "Subscription_Id", None) if ren.old_Subscription_id_id else None,
            "New_Subscription_Id": ren.new_Subscription_id_id,
            "New_Subscription_No": getattr(ren.new_Subscription_id, "Subscription_Id", None) if ren.new_Subscription_id_id else None,
            "Amount": float(_to_decimal(ren.PlanNetAmount or ren.PlangrossAmount)),
            "Renewal_Status": ren.Renewal_Status or ren.status or "",
            "Payment_Status": ren.Payment_Status or "",
            "Approved_Date": _to_iso(ren.Approved_Date),
            "Created_Date": _to_iso(ren.Created_Date),
        }
        for ren in Renewal.objects.filter(
            Q(old_Subscription_id=subscription) | Q(new_Subscription_id=subscription),
            Is_Deleted=False,
        )
        .select_related("old_Subscription_id", "new_Subscription_id")
        .order_by("-id")[:25]
    ]

    reminders_out = [
        {
            "id": r.id,
            "Reminder_Type": r.Reminder_Type,
            "Channel": r.Channel,
            "Recipient_Email": r.Recipient_Email or "",
            "Subject": r.Subject,
            "Status": r.Status,
            "Error_Message": r.Error_Message or "",
            "Sent_At": _to_iso(r.Sent_At),
        }
        for r in RenewalReminderLog.objects.filter(Subscription_Id=subscription, Is_Deleted=False).order_by("-Sent_At", "-id")[:25]
    ]

    history_out = [
        serialize_subscription_history_entry(h)
        for h in SubscriptionHistory.objects.filter(Subscription_Id=subscription, Is_Deleted=False)
        .select_related("Created_By")
        .order_by("-Created_Date", "-id")[:30]
    ]

    # Exclude internal date objects from JSON calculation payload
    calc_json = {k: v for k, v in calculation.items() if not k.startswith("_") and k not in ("target_plan", "addons", "coupon")}
    calc_json["target_plan_id"] = calculation["target_plan"].id if calculation["target_plan"] else None
    calc_json["target_plan_name"] = calculation["target_plan"].Plan_Name if calculation["target_plan"] else subscription.Plan_Name

    return {
        "subscription": summary,
        "overview": context,
        "calculation": calc_json,
        "usage": usage,
        "quote": {
            "preview": calc_json,
            "history": quotes,
        },
        "payment": {
            "invoices": invoices_out,
            "payments": payments_out,
            "renewals": renewals_out,
        },
        "reminders": {
            "billing_email": (getattr(subscription.Customer_Id, "Mail", None) or "").strip() if subscription.Customer_Id_id and subscription.Customer_Id else "",
            "logs": reminders_out,
            "schedule_milestones": [30, 15, 7, 3, 1],
        },
        "history": history_out,
    }
