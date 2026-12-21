"""Service layer for Super Admin Subscription Lifecycle Management."""

from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db.models import Count, Q
from django.utils import timezone

from CRMSuperAdmin.models import (
    Invoice,
    LicenseAssignment,
    LicenseMaster,
    Payments,
    Plan,
    PlanLimit,
    PurchaseActivation,
    PurchaseInvoice,
    PurchasePaymentTransaction,
    Renewal,
    SubscriptionHistory,
    Subscriptions,
    UserActivity,
)
from tenant_management.models import TenantLifecycleProfile


LIFECYCLE_STATUS_LABELS = {
    "pending_payment": "Pending Payment",
    "trial": "Trial",
    "active": "Active",
    "expiring": "Expiring",
    "renewal_due": "Renewal Due",
    "grace_period": "Grace Period",
    "suspended": "Suspended",
    "expired": "Expired",
    "cancelled": "Cancelled",
}

ALLOWED_SORT_FIELDS = {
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
    "start_date": "start_date",
    "end_date": "end_date",
    "next_renewal": "Next_Renewal_Date",
    "status": "status",
    "amount": "SuscriptionAmount",
    "created_date": "Created_Date",
}


def _parse_date_value(raw_val):
    """Parse YYYY-MM-DD date string safely."""
    if not raw_val:
        return None
    if isinstance(raw_val, datetime):
        return raw_val.date()
    if isinstance(raw_val, date):
        return raw_val
    text = str(raw_val).strip()[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _to_iso(val):
    if val is None:
        return None
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def normalize_lifecycle_status(sub, today=None):
    """Return canonical lowercase lifecycle status code and display label."""
    today = today or timezone.localdate()
    raw = str(getattr(sub, "status", "") or "").strip().lower()

    if getattr(sub, "Cancelled_Date", None) or raw == "cancelled":
        return "cancelled", LIFECYCLE_STATUS_LABELS["cancelled"]
    if getattr(sub, "Suspended_Date", None) or raw == "suspended":
        return "suspended", LIFECYCLE_STATUS_LABELS["suspended"]
    if raw == "expired":
        return "expired", LIFECYCLE_STATUS_LABELS["expired"]
    if raw == "grace_period":
        return "grace_period", LIFECYCLE_STATUS_LABELS["grace_period"]
    if raw == "pending_payment":
        return "pending_payment", LIFECYCLE_STATUS_LABELS["pending_payment"]
    if raw == "trial" or (getattr(sub, "is_trial", False) and raw != "active"):
        trial_end = getattr(sub, "Trial_End_Date", None) or getattr(sub, "end_date", None)
        if trial_end and trial_end < today:
            return "expired", LIFECYCLE_STATUS_LABELS["expired"]
        return "trial", LIFECYCLE_STATUS_LABELS["trial"]

    end_date = getattr(sub, "end_date", None)
    grace_days = int(getattr(sub, "Grace_Period_Days", 0) or 0)
    if end_date and end_date < today:
        if grace_days > 0 and (today - end_date).days <= grace_days:
            return "grace_period", LIFECYCLE_STATUS_LABELS["grace_period"]
        return "expired", LIFECYCLE_STATUS_LABELS["expired"]

    if raw in ("renewal_due", "renewal due"):
        return "renewal_due", LIFECYCLE_STATUS_LABELS["renewal_due"]
    if raw in ("expiring", "expiring soon"):
        return "expiring", LIFECYCLE_STATUS_LABELS["expiring"]

    if end_date and today <= end_date <= today + timedelta(days=7):
        return "renewal_due", LIFECYCLE_STATUS_LABELS["renewal_due"]
    if end_date and today <= end_date <= today + timedelta(days=30):
        return "expiring", LIFECYCLE_STATUS_LABELS["expiring"]

    return "active", LIFECYCLE_STATUS_LABELS["active"]


def filter_subscription_lifecycle_qs(params):
    """Apply normalized filters, search, date bounds, and sorting to Subscriptions queryset."""
    qs = (
        Subscriptions.objects.filter(Is_Deleted=False)
        .filter(Q(Is_Archived=False) | Q(Is_Archived__isnull=True))
        .select_related("Product_Id", "Plan_Id", "Customer_Id", "Organization_Id")
    )

    prod = str(params.get("Product") or params.get("product") or params.get("Product_Id") or "").strip()
    if prod and prod.lower() not in ("all", "all products"):
        if prod.isdigit():
            qs = qs.filter(Product_Id_id=int(prod))
        else:
            qs = qs.filter(
                Q(Product_Id__Product_Name__icontains=prod)
                | Q(Product_Id__Product_Code__icontains=prod)
                | Q(Product_Id__Product_Id__icontains=prod)
            )

    plan = str(params.get("Plan") or params.get("Plan_Name") or params.get("Plan_Id") or "").strip()
    if plan and plan.lower() not in ("all", "all plans"):
        if plan.isdigit():
            qs = qs.filter(Plan_Id_id=int(plan))
        else:
            qs = qs.filter(
                Q(Plan_Name__icontains=plan)
                | Q(Plan_Id__Plan_Name__icontains=plan)
                | Q(Plan_Id__Plan_Id__icontains=plan)
            )

    cycle = str(params.get("Billing_Cycle") or params.get("SubscriptionPeriod") or "").strip()
    if cycle and cycle.lower() not in ("all", "all cycles"):
        if cycle.lower() in ("annual", "yearly"):
            qs = qs.filter(
                Q(SubscriptionPeriod__icontains="year") | Q(SubscriptionPeriod__icontains="annual")
            )
        else:
            qs = qs.filter(SubscriptionPeriod__icontains=cycle)

    st = str(params.get("Status") or params.get("status") or "").strip().lower()
    today = timezone.localdate()
    if st and st not in ("all", "all status", "all subscriptions"):
        if st == "active":
            qs = qs.filter(status__iexact="active", is_trial=False).filter(
                Q(end_date__isnull=True) | Q(end_date__gte=today)
            )
        elif st == "trial":
            qs = qs.filter(Q(status__iexact="trial") | Q(is_trial=True)).exclude(
                status__in=["cancelled", "suspended", "expired"]
            )
        elif st in ("expiring", "expiring soon"):
            qs = qs.filter(
                Q(end_date__gte=today, end_date__lte=today + timedelta(days=30))
                | Q(Trial_End_Date__gte=today, Trial_End_Date__lte=today + timedelta(days=30))
            ).exclude(status__in=["cancelled", "suspended", "expired"])
        elif st in ("renewal_due", "renewal due"):
            qs = qs.filter(
                Q(end_date__gte=today, end_date__lte=today + timedelta(days=7))
                | Q(Next_Renewal_Date__gte=today, Next_Renewal_Date__lte=today + timedelta(days=7))
            ).exclude(status__in=["cancelled", "suspended", "expired"])
        elif st in ("grace_period", "grace period"):
            qs = qs.filter(status__iexact="grace_period")
        elif st in ("pending_payment", "pending payment", "pending"):
            qs = qs.filter(status__iexact="pending_payment")
        elif st == "expired":
            qs = qs.filter(Q(status__iexact="expired") | Q(end_date__lt=today)).exclude(
                status__in=["cancelled", "suspended"]
            )
        else:
            qs = qs.filter(status__icontains=st)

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

    from_dt = _parse_date_value(params.get("fromdate"))
    to_dt = _parse_date_value(params.get("todate"))
    period_dt = _parse_date_value(params.get("period_date") or params.get("Period_Date"))
    if from_dt and to_dt:
        qs = qs.filter(
            Q(start_date__range=[from_dt, to_dt])
            | Q(end_date__range=[from_dt, to_dt])
            | Q(Next_Renewal_Date__range=[from_dt, to_dt])
        )
    elif period_dt:
        qs = qs.filter(
            Q(start_date=period_dt)
            | Q(end_date=period_dt)
            | Q(Next_Renewal_Date=period_dt)
            | Q(Trial_End_Date=period_dt)
            | (Q(start_date__lte=period_dt) & Q(end_date__gte=period_dt))
        )

    sort_by = str(params.get("sort_by") or "id").strip().lower()
    sort_dir = str(params.get("sort_dir") or "desc").strip().lower()
    orm_field = ALLOWED_SORT_FIELDS.get(sort_by, "id")
    prefix = "" if sort_dir == "asc" else "-"
    return qs.order_by(f"{prefix}{orm_field}", "-id")


def _resolve_paid_subscription_ids(sub_ids):
    if not sub_ids:
        return set()
    paid_ids = set(
        Invoice.objects.filter(
            Subscription_Id_id__in=sub_ids,
            Payment_Status__iexact="paid",
            Is_Deleted=False,
        ).values_list("Subscription_Id_id", flat=True)
    )
    paid_ids.update(
        Payments.objects.filter(
            Subscription_Id_id__in=sub_ids,
            status__iexact="success",
            Is_Deleted=False,
        ).values_list("Subscription_Id_id", flat=True)
    )
    return {sid for sid in paid_ids if sid}


def serialize_subscription_lifecycle_row(s, paid_sub_ids=None):
    """Serialize one Subscriptions instance cleanly for table & detail views."""
    prod_name = getattr(s.Product_Id, "Product_Name", None) if s.Product_Id_id else None
    plan_name = s.Plan_Name or (getattr(s.Plan_Id, "Plan_Name", None) if s.Plan_Id_id else None)
    cust_name = s.Customer_Name or (
        (
            getattr(s.Customer_Id, "Organization_Name", None)
            or getattr(s.Customer_Id, "Contact_Name", None)
        )
        if s.Customer_Id_id
        else None
    ) or (getattr(s.Organization_Id, "Organization_Name", None) if s.Organization_Id_id else None)

    tenant_code = (
        getattr(s.Customer_Id, "Account_Id", None)
        if s.Customer_Id_id
        else None
    ) or (f"ORG-{s.Organization_Id_id}" if s.Organization_Id_id else f"TEN-{s.Customer_Id_id or s.id}")

    norm_code, norm_label = normalize_lifecycle_status(s)
    last_payment_raw = str(getattr(s, "Last_Payment_Status", "") or "").strip()
    is_paid = (
        last_payment_raw.lower() in ("paid", "success", "not_required")
        or bool(getattr(s, "SubInvoicePaidFlag", False))
        or (bool(paid_sub_ids) and s.id in paid_sub_ids)
    )

    if last_payment_raw:
        payment_display = last_payment_raw.replace("_", " ").title()
    else:
        payment_display = "Paid" if is_paid else "Pending"

    base_users = int(s.Base_Users or 0)
    add_users = int(s.Additional_users or 0)
    base_storage = int(s.Basestorage_Size or 0)
    add_storage = int(s.Additional_storage or 0)
    auto_renew_val = bool(s.Auto_Renewal_Flag)

    return {
        "id": s.id,
        "Subscription_Id": s.Subscription_Id or f"SUB-{s.id}",
        "Subscription_Name": s.Subscription_Name or "",
        "Organization_Id": s.Organization_Id_id,
        "Organization_Name": getattr(s.Organization_Id, "Organization_Name", None)
        if s.Organization_Id_id
        else None,
        "Tenant_Code": tenant_code,
        "Customer_Id": s.Customer_Id_id,
        "Customer_Name": cust_name or "Valued Customer",
        "Product_Id": s.Product_Id_id,
        "Product_Name": prod_name or "CRM",
        "Plan_Id": s.Plan_Id_id,
        "Plan_Name": plan_name or "",
        "SubscriptionPeriod": s.SubscriptionPeriod or "",
        "Plantype": s.SubscriptionPeriod or getattr(s, "Plantype", "") or "",
        "Base_Users": base_users,
        "Additional_Users": add_users,
        "Total_Licensed_Users": base_users + add_users,
        "No_Of_Users": base_users + add_users,
        "Basestorage_Size": base_storage,
        "Additional_Storage": add_storage,
        "Total_Storage_GB": base_storage + add_storage,
        "UnitPrice": s.UnitPrice or 0,
        "Server_cost": s.Server_cost or 0,
        "Operation_cost": s.Operation_cost or 0,
        "SuscriptionAmount": s.SuscriptionAmount or 0,
        "TaxPercentage": s.TaxPercentage or 0,
        "TaxAmount": s.TaxAmount or 0,
        "discount": s.discount or 0,
        "Currency_Code": getattr(s, "Currency_Code", None) or "INR",
        "start_date": _to_iso(s.start_date),
        "SubscriptionDate": _to_iso(s.SubscriptionDate),
        "end_date": _to_iso(s.end_date),
        "Renewal_Date": _to_iso(getattr(s, "Renewal_Date", None)),
        "Next_Renewal_Date": _to_iso(getattr(s, "Next_Renewal_Date", None) or s.end_date),
        "Trial_Start_Date": _to_iso(getattr(s, "Trial_Start_Date", None)),
        "Trial_End_Date": _to_iso(getattr(s, "Trial_End_Date", None)),
        "Trial_Converted_Date": _to_iso(getattr(s, "Trial_Converted_Date", None)),
        "Grace_Period_Days": int(getattr(s, "Grace_Period_Days", 0) or 0),
        "Cancelled_Date": _to_iso(getattr(s, "Cancelled_Date", None)),
        "Cancellation_Reason": getattr(s, "Cancellation_Reason", None) or "",
        "Suspended_Date": _to_iso(getattr(s, "Suspended_Date", None)),
        "Suspension_Reason": getattr(s, "Suspension_Reason", None) or "",
        "status": s.status or norm_code,
        "Normalized_Status": norm_code,
        "Status_Label": norm_label,
        "is_trial": bool(s.is_trial),
        "Auto_Renewal_Flag": auto_renew_val,
        "auto_renew": auto_renew_val,
        "Last_Payment_Status": payment_display,
        "SubInvoicePaidFlag": is_paid,
    }


def build_subscription_lifecycle_kpi(params):
    """Compute non-overlapping KPI summary across filtered Subscriptions queryset."""
    clean_params = dict(params)
    clean_params.pop("Status", None)
    clean_params.pop("status", None)
    qs = filter_subscription_lifecycle_qs(clean_params)
    rows = list(qs)
    today = timezone.localdate()

    total = len(rows)
    active_count = 0
    trial_count = 0
    expiring_due_count = 0
    renewal_due_count = 0
    grace_count = 0
    suspended_count = 0
    cancelled_count = 0
    expired_count = 0

    for sub in rows:
        code, _ = normalize_lifecycle_status(sub, today=today)
        if code == "cancelled":
            cancelled_count += 1
        elif code == "suspended":
            suspended_count += 1
        elif code == "expired":
            expired_count += 1
        elif code == "trial":
            trial_count += 1
            trial_end = sub.Trial_End_Date or sub.end_date
            if trial_end and today <= trial_end <= today + timedelta(days=30):
                expiring_due_count += 1
        elif code == "grace_period":
            grace_count += 1
            expiring_due_count += 1
        elif code == "renewal_due":
            active_count += 1
            renewal_due_count += 1
            expiring_due_count += 1
        elif code == "expiring":
            active_count += 1
            expiring_due_count += 1
        elif code == "active":
            active_count += 1

    def pct(n):
        return round((n / total) * 100, 1) if total > 0 else 0.0

    retention_rate = round(((total - cancelled_count) / total) * 100, 1) if total > 0 else 0.0

    return {
        "status": True,
        "total_subscriptions": total,
        "active_count": active_count,
        "active_pct": pct(active_count),
        "trial_count": trial_count,
        "trial_pct": pct(trial_count),
        "expiring_due_count": expiring_due_count,
        "expiring_due_pct": pct(expiring_due_count),
        "renewal_due_count": renewal_due_count,
        "grace_period_count": grace_count,
        "expired_count": expired_count,
        "cancelled_count": cancelled_count,
        "suspended_count": suspended_count,
        "retention_rate": retention_rate,
    }


def compute_subscription_usage_overview(subscription):
    """Compute allocated and observed usage metrics for a subscription."""
    base_users = int(subscription.Base_Users or 0)
    additional_users = int(subscription.Additional_users or 0)
    total_users = base_users + additional_users

    base_storage = int(subscription.Basestorage_Size or 0)
    additional_storage = int(subscription.Additional_storage or 0)
    total_storage = base_storage + additional_storage

    addons = list(subscription.AllocatedAddons.values("id", "Addon_Code", "Addon_Name"))
    total_addons = len(addons)

    instances = list(
        TenantLifecycleProfile.objects.filter(
            application__subscription=subscription,
        )
    )
    if not instances and subscription.Customer_Id_id and subscription.Product_Id_id:
        instances = list(
            TenantLifecycleProfile.objects.filter(
                account_id=subscription.Customer_Id_id,
                product_id=subscription.Product_Id_id,
            )
        )

    assigned_license_users = LicenseAssignment.objects.filter(
        License_Id__Subscription_Id=subscription,
        Is_Deleted=False,
        Is_Active=True,
    ).count()
    if assigned_license_users == 0:
        assigned_license_users = sum(
            int(v or 0)
            for v in LicenseMaster.objects.filter(
                Subscription_Id=subscription,
                Is_Deleted=False,
                Is_Active=True,
            ).values_list("Assigned_Users", flat=True)
        )

    activity_active_users = 0
    if instances:
        start_dt = timezone.now() - timedelta(days=30)
        activity_active_users = (
            UserActivity.objects.filter(
                instance__in=instances,
                created_at__gte=start_dt,
            )
            .values("external_user_id")
            .distinct()
            .count()
        )

    used_users = max(assigned_license_users, activity_active_users)
    has_usage_records = bool(instances or assigned_license_users > 0 or activity_active_users > 0)

    if has_usage_records and total_users > 0:
        available_users = max(0, total_users - used_users)
        user_pct = round((used_users / total_users) * 100, 1)
    elif has_usage_records:
        available_users = 0
        user_pct = 0.0
    else:
        used_users = None
        available_users = None
        user_pct = None

    activated_addons = (
        PurchaseActivation.objects.filter(
            Subscription_Id=subscription,
            Activation_Status__iexact="activated",
            Is_Deleted=False,
        ).count()
    )
    if activated_addons == 0 and total_addons > 0 and str(subscription.status or "").lower() == "active":
        activated_addons = total_addons

    addon_pct = (
        round((min(activated_addons, total_addons) / total_addons) * 100, 1)
        if total_addons > 0 and has_usage_records
        else None
    )

    plan_limits = []
    if subscription.Plan_Id_id:
        plan_limits = list(
            PlanLimit.objects.filter(
                Plan_Id_id=subscription.Plan_Id_id,
                Is_Active=True,
                Is_Deleted=False,
            ).values("Limit_Code", "Limit_Name", "Limit_Value", "Unit", "Is_Unlimited")
        )

    today = timezone.localdate()
    days_remaining = 0
    if subscription.end_date:
        days_remaining = max((subscription.end_date - today).days + 1, 0)

    return {
        "Subscription_Details": {
            "Subscription_Id": subscription.id,
            "Subscription_No": subscription.Subscription_Id,
            "Customer_Name": subscription.Customer_Name,
            "Organization_Id": subscription.Organization_Id_id,
            "Product_Id": subscription.Product_Id_id,
            "Plan_Id": subscription.Plan_Id_id,
            "Plan_Name": subscription.Plan_Name,
            "Status": subscription.status,
            "Is_Trial": subscription.is_trial,
            "Billing_Cycle": subscription.SubscriptionPeriod,
            "Start_Date": subscription.start_date,
            "End_Date": subscription.end_date,
            "Days_Remaining": days_remaining,
        },
        "User_Usage": {
            "Base_Users": base_users,
            "Additional_Users": additional_users,
            "Total_Allocated_Users": total_users,
            "Used_Users": used_users,
            "Available_Users": available_users,
            "Usage_Percentage": user_pct,
        },
        "Storage_Usage": {
            "Base_Storage": base_storage,
            "Additional_Storage": additional_storage,
            "Total_Allocated_Storage": total_storage,
            "Used_Storage": None,
            "Available_Storage": None,
            "Usage_Percentage": None,
        },
        "Addon_Usage": {
            "Total_Allocated_Addons": total_addons,
            "Activated_Addons": activated_addons if total_addons > 0 else 0,
            "Usage_Percentage": addon_pct,
            "Addon_Details": addons,
        },
        "Plan_Limits": plan_limits,
        "Usage_Data_Available": has_usage_records,
    }


def serialize_subscription_history_entry(entry):
    """Format a SubscriptionHistory record with extracted status and plan transitions."""
    old_data = entry.Old_Data if isinstance(entry.Old_Data, dict) else {}
    new_data = entry.New_Data if isinstance(entry.New_Data, dict) else {}
    actor = None
    if entry.Created_By_id and entry.Created_By:
        actor = (
            getattr(entry.Created_By, "username", None)
            or getattr(entry.Created_By, "email", None)
            or str(entry.Created_By_id)
        )
    return {
        "id": entry.id,
        "Subscription_Id": entry.Subscription_Id_id,
        "Action": entry.Action or "Lifecycle Event",
        "Action_Label": str(entry.Action or "Lifecycle Event").replace("_", " ").title(),
        "Old_Status": old_data.get("Status"),
        "New_Status": new_data.get("Status"),
        "Old_Plan": old_data.get("Plan_Name"),
        "New_Plan": new_data.get("Plan_Name"),
        "Old_Data": old_data,
        "New_Data": new_data,
        "Remarks": entry.Remarks or "",
        "Performed_By": actor or "System",
        "Created_Date": _to_iso(entry.Created_Date),
    }


def build_lifecycle_stepper(subscription):
    """Build 4-stage lifecycle summary used in the UI right panel."""
    norm_code, norm_label = normalize_lifecycle_status(subscription)
    today = timezone.localdate()

    trial_done = bool(subscription.Trial_Start_Date or subscription.Trial_Converted_Date)
    is_trial_now = norm_code == "trial"

    was_ever_active = bool(subscription.start_date) or norm_code in (
        "active",
        "expiring",
        "renewal_due",
        "grace_period",
    )
    active_state = (
        "completed"
        if was_ever_active
        else ("pending" if norm_code in ("trial", "pending_payment") else norm_code)
    )
    if norm_code == "cancelled":
        renewal_state = "skipped"
        renewal_detail = "Stopped on Cancel"
    elif getattr(subscription, "Renewal_Date", None):
        renewal_state = "completed"
        renewal_detail = f"Renewed {_to_iso(subscription.Renewal_Date)}"
    elif norm_code in ("expiring", "renewal_due", "grace_period"):
        renewal_state = "due"
        renewal_detail = (
            f"Due {_to_iso(subscription.Next_Renewal_Date or subscription.end_date)}"
            if (subscription.Next_Renewal_Date or subscription.end_date)
            else "Renewal Due"
        )
    else:
        renewal_state = "pending"
        renewal_detail = (
            f"Due {_to_iso(subscription.Next_Renewal_Date or subscription.end_date)}"
            if (subscription.Next_Renewal_Date or subscription.end_date)
            else "Not Scheduled"
        )

    terminal_label = "Auto-Renew"
    terminal_state = "active" if getattr(subscription, "Auto_Renewal_Flag", False) else "pending"
    terminal_detail = "Enabled" if getattr(subscription, "Auto_Renewal_Flag", False) else "Manual"
    if norm_code == "cancelled":
        terminal_label = "Cancelled"
        terminal_state = "cancelled"
        terminal_detail = getattr(subscription, "Cancellation_Reason", None) or "Cancelled"
    elif norm_code == "suspended":
        terminal_label = "Suspended"
        terminal_state = "suspended"
        terminal_detail = getattr(subscription, "Suspension_Reason", None) or "Suspended"
    elif norm_code == "expired":
        terminal_label = "Expired"
        terminal_state = "expired"
        terminal_detail = "Period Ended"
    elif getattr(subscription, "Renewal_Date", None):
        terminal_label = "Renewed"
        terminal_state = "completed"
        terminal_detail = _to_iso(subscription.Renewal_Date)

    return [
        {
            "key": "trial",
            "label": "Trial",
            "status": "in_progress" if is_trial_now else ("completed" if trial_done else "skipped"),
            "detail": "In Progress" if is_trial_now else ("Completed" if trial_done else "Skipped / Direct"),
            "date": _to_iso(subscription.Trial_Converted_Date or subscription.Trial_Start_Date),
        },
        {
            "key": "active",
            "label": "Active",
            "status": active_state,
            "detail": (
                norm_label
                if norm_code in ("active", "expiring", "renewal_due")
                else (_to_iso(subscription.start_date) or active_state.replace("_", " ").title())
            ),
            "date": _to_iso(subscription.start_date),
        },
        {
            "key": "renewal",
            "label": "Renewal",
            "status": renewal_state,
            "detail": renewal_detail,
            "date": _to_iso(subscription.Next_Renewal_Date or subscription.end_date),
        },
        {
            "key": "outcome",
            "label": terminal_label,
            "status": terminal_state,
            "detail": terminal_detail,
            "date": _to_iso(
                getattr(subscription, "Cancelled_Date", None)
                or getattr(subscription, "Suspended_Date", None)
                or getattr(subscription, "Renewal_Date", None)
                or subscription.end_date
            ),
        },
    ]


def build_subscription_detail_payload(subscription):
    """Aggregate complete subscription detail, usage, invoices, payments, renewals, and history."""
    paid_ids = _resolve_paid_subscription_ids([subscription.id])
    summary = serialize_subscription_lifecycle_row(subscription, paid_sub_ids=paid_ids)
    usage = compute_subscription_usage_overview(subscription)
    stepper = build_lifecycle_stepper(subscription)

    # Invoices from both legacy Invoice and PurchaseInvoice
    invoices_out = []
    seen_inv_codes = set()
    legacy_invs = (
        Invoice.objects.filter(
            Q(Subscription_Id=subscription) | Q(Subscriptions=subscription),
            Is_Deleted=False,
        )
        .filter(Q(Is_Archived=False) | Q(Is_Archived__isnull=True))
        .distinct()
        .order_by("-Invoice_Date", "-id")
    )
    for inv in legacy_invs:
        code = inv.Invoice_Id or inv.Invoice_Code or f"INV-{inv.id}"
        seen_inv_codes.add(code)
        invoices_out.append({
            "id": inv.id,
            "source": "invoice",
            "Invoice_No": code,
            "Invoice_Date": _to_iso(inv.Invoice_Date),
            "Due_Date": None,
            "Amount": float(inv.InvoiceAmount or 0),
            "Tax_Amount": float(inv.TaxAmount or 0),
            "Total_Amount": float(inv.NetAmount or inv.InvoiceAmount or 0),
            "Currency": summary["Currency_Code"],
            "Payment_Status": inv.Payment_Status or "Pending",
            "Invoice_For": inv.InvoiceFor or "Subscription",
        })

    purchase_ids = list(
        PurchaseActivation.objects.filter(
            Subscription_Id=subscription,
            Is_Deleted=False,
        ).values_list("id", flat=True)
    )
    if purchase_ids:
        for pinv in PurchaseInvoice.objects.filter(
            Purchase_Id_id__in=purchase_ids,
            Is_Deleted=False,
        ).order_by("-Invoice_Date", "-id"):
            code = pinv.Invoice_No or pinv.Invoice_Code or f"PINV-{pinv.id}"
            if code in seen_inv_codes:
                continue
            invoices_out.append({
                "id": pinv.id,
                "source": "purchase_invoice",
                "Invoice_No": code,
                "Invoice_Date": _to_iso(pinv.Invoice_Date),
                "Due_Date": _to_iso(pinv.Due_Date),
                "Amount": float(pinv.Amount_Excl_Tax or 0),
                "Tax_Amount": float(pinv.Tax_Amount or 0),
                "Total_Amount": float(pinv.Total_Amount or 0),
                "Currency": pinv.Currency or summary["Currency_Code"],
                "Payment_Status": pinv.Status or "Pending",
                "Invoice_For": pinv.Plan_Edition_Name or "Subscription Activation",
            })

    # Payments
    payments_out = []
    for pay in (
        Payments.objects.filter(Subscription_Id=subscription, Is_Deleted=False)
        .filter(Q(Is_Archived=False) | Q(Is_Archived__isnull=True))
        .order_by("-Payment_Date", "-id")[:25]
    ):
        payments_out.append({
            "id": pay.id,
            "Payment_Id": pay.Payment_Id or f"PAY-{pay.id}",
            "Payment_Date": _to_iso(pay.Payment_Date),
            "Amount": float(pay.paid_amount or pay.NetAmount or 0),
            "Payment_Mode": pay.Payment_Mode or "",
            "Status": pay.status or "",
        })
    if purchase_ids:
        for ptx in PurchasePaymentTransaction.objects.filter(
            Purchase_Id_id__in=purchase_ids,
            Is_Deleted=False,
        ).order_by("-Transaction_Date", "-id")[:25]:
            payments_out.append({
                "id": ptx.id,
                "Payment_Id": ptx.Transaction_Id,
                "Payment_Date": _to_iso(ptx.Transaction_Date),
                "Amount": float(ptx.Amount or 0),
                "Payment_Mode": ptx.Payment_Method or "",
                "Status": ptx.Status or "",
            })

    # Renewals
    renewals_out = [
        {
            "id": ren.id,
            "Renewal_Id": ren.Renewal_Id,
            "Renewal_Date": _to_iso(ren.Created_Date),
            "Due_Date": _to_iso(ren.Approved_Date),
            "Amount": float(ren.PlanNetAmount or ren.PlangrossAmount or 0),
            "Status": ren.Renewal_Status or ren.status or "",
            "Payment_Status": ren.Payment_Status or "",
        }
        for ren in Renewal.objects.filter(
            Q(old_Subscription_id=subscription) | Q(new_Subscription_id=subscription),
            Is_Deleted=False,
        ).order_by("-id")[:25]
    ]

    # History
    history_entries = [
        serialize_subscription_history_entry(h)
        for h in SubscriptionHistory.objects.filter(
            Subscription_Id=subscription,
            Is_Deleted=False,
        )
        .select_related("Created_By")
        .order_by("-Created_Date", "-id")[:50]
    ]

    # Tenant Profile
    instance = TenantLifecycleProfile.objects.filter(
        application__subscription=subscription,
    ).first()

    # Eligible plans for Change Plan modal
    available_plans = []
    if subscription.Product_Id_id:
        plan_qs = Plan.objects.filter(
            Product_id=subscription.Product_Id_id,
            Is_Deleted=False,
            Is_Active_Flg=True,
        ).filter(Q(Is_Archived=False) | Q(Is_Archived__isnull=True))
        for pl in plan_qs:
            available_plans.append({
                "id": pl.id,
                "Plan_Id": pl.Plan_Id,
                "Plan_Name": pl.Plan_Name,
                "billing_cycle": pl.billing_cycle or "monthly",
                "Plantype": pl.Plantype or "",
                "UnitPrice": pl.UnitPrice or 0,
                "TotalAmount": pl.TotalAmount or pl.UnitPrice or 0,
                "Currency_Type": pl.Currency_Type or summary["Currency_Code"],
                "No_Of_Users": pl.No_Of_Users or 0,
                "AllocatedStorage": pl.AllocatedStorage or 0,
            })

    return {
        "subscription": summary,
        "lifecycle_steps": stepper,
        "usage": usage,
        "invoices": invoices_out,
        "payments": payments_out,
        "renewals": renewals_out,
        "history": history_entries,
        "instance": {
            "id": instance.id,
            "Instance_Request_No": instance.Instance_Request_No,
            "Tenent_Id": instance.Tenent_Id,
            "Domain_Name": instance.Domain_Name,
            "Database_Name": instance.Database_Name,
            "status": instance.status,
            "Create_Application": instance.Create_Application,
        }
        if instance
        else None,
        "available_plans": available_plans,
    }
