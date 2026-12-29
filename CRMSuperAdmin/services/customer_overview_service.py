"""Service layer for Customer Overview: Usage & Adoption, Customer Health, and Usage Trend."""

from datetime import datetime, timedelta
from django.conf import settings
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone

from CRMSuperAdmin.models import (
    Account,
    Cancelplans,
    Invoice,
    ModuleMaster,
    Payments,
    PlanFeature,
    PlanLimit,
    Renewal,
    Subscriptions,
    TicketManagement,
    UserActivity,
)
from tenant_management.models import TenantLifecycleProfile

CLOSED_TICKET_STATUSES = ("fixed", "closed", "resolved")
DEFAULT_LOGINS_PER_SEAT_PER_MONTH = 20
DEFAULT_TREND_MONTHS = 12
DEFAULT_PERIOD_DAYS = 30


def parse_positive_int(raw_value, field_name):
    """Parse a positive integer query parameter or raise ValueError."""
    if raw_value is None or str(raw_value).strip() == "":
        raise ValueError(f"{field_name} is required.")
    try:
        parsed = int(str(raw_value).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid integer primary key.") from exc
    if parsed <= 0:
        raise ValueError(f"{field_name} must be a positive integer.")
    return parsed


def resolve_customer_account(customer_pk):
    """Look up a non-deleted Account strictly by its primary key (id)."""
    return (
        Account.objects.select_related("Organization_Id", "Product_Id")
        .filter(pk=customer_pk, Is_Deleted=False)
        .first()
    )


def _subtract_months(year, month, offset):
    """Return (year, month) offset months earlier."""
    total_months = year * 12 + (month - 1) - offset
    return total_months // 12, (total_months % 12) + 1


def subscription_state(sub, today):
    state = (sub.status or "").strip().lower()
    if state in ("active", "trial"):
        if sub.end_date and sub.end_date < today:
            return "expired"
        if sub.start_date and sub.start_date > today:
            return "scheduled"
    return state


def is_current_subscription(sub, today):
    return subscription_state(sub, today) in ("active", "trial")


def subscription_seats(sub):
    base_users = sub.Base_Users or 0
    if base_users == 0 and sub.Plan_Id and sub.Plan_Id.No_Of_Users:
        base_users = sub.Plan_Id.No_Of_Users
    additional_users = sub.Additional_users or 0
    addon_pack_users = sum(
        (item.No_Of_Users or 0)
        for item in sub.Addtionaluser_Id.all()
        if not item.Is_Deleted
    )
    return base_users + additional_users + addon_pack_users


def _get_customer_scope(account, product_pk=None):
    """Fetch customer subscriptions, instances, and licensed seat capacity."""
    subs_qs = (
        Subscriptions.objects.select_related("Product_Id", "Plan_Id")
        .prefetch_related("Addtionaluser_Id")
        .filter(Customer_Id_id=account.id, Is_Deleted=False)
        .exclude(Is_Archived=True)
    )
    inst_qs = TenantLifecycleProfile.objects.select_related("product", "application__subscription").filter(
        account_id=account.id
    )

    if product_pk is not None:
        subs_qs = subs_qs.filter(Product_Id_id=product_pk)
        inst_qs = inst_qs.filter(product_id=product_pk)

    today = timezone.localdate()
    active_subs = [sub for sub in subs_qs if is_current_subscription(sub, today)]

    instances = list(inst_qs)

    licensed_seats = 0
    licenses = []
    for sub in active_subs:
        seats = subscription_seats(sub)
        licensed_seats += seats
        licenses.append({
            "id": sub.pk,
            "product": sub.Product_Id.Product_Name if sub.Product_Id else None,
            "plan": sub.Plan_Name or (sub.Plan_Id.Plan_Name if sub.Plan_Id else None),
            "seats": seats,
            "status": sub.status,
        })

    details = account.Company_Json if isinstance(account.Company_Json, dict) else {}
    assignments = details.get("product_plans", []) if not subs_qs.exists() else []
    if product_pk is not None:
        assignments = [row for row in assignments if row["product_id"] == product_pk]
    if assignments:
        licensed_seats = sum(row["seats"] for row in assignments)
    elif product_pk is None and not active_subs and not subs_qs.exists():
        try:
            licensed_seats = max(0, int(account.Licensed_User_Seats or 0))
        except (TypeError, ValueError):
            licensed_seats = 0

    return {
        "all_subscriptions": subs_qs,
        "active_subscriptions": active_subs,
        "instances": instances,
        "licenses": licenses,
        "profile_assignments": assignments,
        "licensed_seats": licensed_seats,
    }


def _detect_product_categories(account, subscriptions, instances):
    """Infer normalized product keys ('education', 'retail', 'it', etc.) for module/label matching."""
    categories = set()

    def _collect(text):
        val = (text or "").strip().lower()
        if not val:
            return
        if "edu" in val or "academy" in val:
            categories.add("education")
        elif "retail" in val:
            categories.add("retail")
        elif "it" in val or "crm" in val:
            categories.add("it")

    for inst in instances:
        _collect(getattr(inst, "product_type", None) or getattr(inst, "product_name", None) or getattr(inst, "product_icon", None))
        prod = getattr(inst, "product", None) or getattr(inst, "Product_Id", None)
        if prod:
            _collect(getattr(prod, "Product_Code", None))
            _collect(getattr(prod, "Product_Name", None))

    for sub in subscriptions:
        if sub.Product_Id:
            _collect(sub.Product_Id.Product_Code)
            _collect(sub.Product_Id.Product_Name)

    if account.Product_Id:
        _collect(account.Product_Id.Product_Code)
        _collect(account.Product_Id.Product_Name)

    return categories


def _compute_usage_and_adoption(account, subscriptions, instances, licensed_seats, days=DEFAULT_PERIOD_DAYS):
    """Compute Usage & Adoption metrics over the trailing `days` window from UserActivity."""
    now_dt = timezone.now()
    start_dt = now_dt - timedelta(days=days)

    categories = _detect_product_categories(account, subscriptions, instances)
    login_label = "Student Logins" if "education" in categories else "User Logins"

    if instances:
        activity_qs = UserActivity.objects.exclude(external_user_id__isnull=True).exclude(external_user_id="").filter(
            instance__in=instances,
            created_at__gte=start_dt,
            created_at__lte=now_dt,
        )
        active_users = activity_qs.order_by().values("external_user_id").distinct().count()
        login_count = activity_qs.filter(action__iexact="login").count()
        used_rows = list(activity_qs.values_list("action", "metadata"))
    else:
        active_users = 0
        login_count = 0
        used_rows = []

    active_users_pct = round((active_users / licensed_seats) * 100) if licensed_seats > 0 else 0

    plan_ids = [sub.Plan_Id_id for sub in subscriptions if sub.Plan_Id_id]
    # Capacity limits are not usage targets. Only explicitly period-scoped goals count.
    targets = dict(PlanLimit.objects.filter(
        Plan_Id_id__in=plan_ids, Is_Active=True, Is_Deleted=False, Is_Unlimited=False,
        Limit_Code__iexact=f"LOGIN_TARGET_{days}D", Limit_Value__gt=0,
    ).values_list("Plan_Id_id", "Limit_Value"))
    complete = bool(plan_ids) and len(plan_ids) == len(subscriptions)
    target_logins = (sum(int(targets[pk]) for pk in plan_ids)
                     if complete and set(plan_ids) == set(targets) else 0)
    login_pct = round(login_count * 100 / target_logins) if target_logins else 0

    # A module can include several features. Never substitute the entire catalog.
    modules = {}
    mapped_plans = set()
    mappings = PlanFeature.objects.filter(
        Plan_Id_id__in=plan_ids, Is_Included=True, Is_Active=True, Is_Deleted=False,
        Feature_Id__Module_Id__Is_active=True, Feature_Id__Module_Id__Is_Deleted=False,
    ).values_list("Plan_Id_id", "Feature_Id__Module_Id_id",
                  "Feature_Id__Module_Id__Module_name", "Feature_Id__Module_Id__Module_Code",
                  "Feature_Id__Module_Id__Module_key")
    for plan_id, module_id, *names in mappings:
        mapped_plans.add(plan_id)
        modules[module_id] = {str(n).strip().lower() for n in names if n}
    total_modules = len(modules) if complete and set(plan_ids) == mapped_plans else 0

    used_modules = set()
    for action, metadata in used_rows:
        if isinstance(metadata, dict):
            mod_name = (
                metadata.get("module")
                or metadata.get("module_code")
                or metadata.get("module_name")
            )
            if mod_name:
                used_modules.add(str(mod_name).strip().lower())
                continue

    used_modules.discard("")
    modules_used = len(used_modules)
    if total_modules:
        matches = [{pk for pk, names in modules.items() if label in names} for label in used_modules]
        if all(len(ids) == 1 for ids in matches):
            modules_used = len(set().union(*matches))
        else:
            total_modules = 0
    modules_pct = round(modules_used * 100 / total_modules) if total_modules else 0

    return {
        "active_users": {
            "label": "Active Users",
            "current": active_users,
            "total": licensed_seats,
            "pct": active_users_pct,
        },
        "logins": {
            "label": login_label,
            "current": login_count,
            "total": target_logins,
            "pct": login_pct,
        },
        "key_modules_used": {
            "label": "Key Modules Used",
            "current": modules_used,
            "total": total_modules,
            "pct": modules_pct,
        },
    }


def _count_open_critical_tickets(account, instances):
    """Count open critical tickets for this account's selected tenants or email."""
    instance_refs = set()
    for inst in instances:
        for val in (
            getattr(inst, "Instance_Request_No", None) or getattr(inst, "tenant_code", None),
            getattr(inst, "Domain_Name", None) or getattr(inst, "subdomain", None),
            getattr(inst, "Database_Name", None) or getattr(inst, "database_name", None),
            str(inst.id),
        ):
            if val:
                instance_refs.add(str(val))

    account_mail = (getattr(account, "Mail", None) or "").strip()
    if instances:
        scope_filter = Q(Tenant_Id__in=instances)
        if account.Organization_Id_id:
            scope_filter |= Q(Tenant_Id__isnull=True, Organization_Id_id=account.Organization_Id_id,
                              Instance__in=instance_refs)
    elif account_mail:
        scope_filter = Q(Mail_Id__iexact=account_mail)
        if account.Organization_Id_id:
            scope_filter &= Q(Organization_Id_id=account.Organization_Id_id)
    else:
        return None

    tickets = TicketManagement.objects.filter(
        scope_filter,
        Is_Deleted=False,
        Priority__icontains="critical",
    )
    for closed_status in CLOSED_TICKET_STATUSES:
        tickets = tickets.exclude(Ticket_Status__icontains=closed_status)
    return tickets.count()


def _compute_customer_health(account, all_subscriptions, active_subscriptions, instances):
    """Score business records only. Only verified passes earn points on the fixed 100-point scale."""
    invoices = Invoice.objects.filter(Customer_Id_id=account.id, Is_Deleted=False, Is_Archived=False)
    renewals = Renewal.objects.filter(Customer_Id_id=account.id, Is_Deleted=False)
    latest_payment = Payments.objects.filter(
        Customer_Id_id=account.id, Is_Deleted=False, Is_Archived=False
    ).order_by("-Payment_Date", "-id").first()
    payment_status = (latest_payment.status or "").strip().lower() if latest_payment else ""
    payment_problem = (
        payment_status in {"failed", "overdue"}
        or invoices.filter(Q(Payment_Status__icontains="overdue") | Q(Payment_Status__icontains="failed")).exists()
        or renewals.filter(Q(Payment_Status__icontains="overdue") | Q(Payment_Status__icontains="failed")).exists()
        or all_subscriptions.filter(
            Q(Last_Payment_Status__icontains="overdue") | Q(Last_Payment_Status__icontains="failed")
        ).exists()
    )
    payment_ok = None
    if payment_problem:
        payment_ok = False
    elif (
        payment_status in {"success", "paid", "completed", "successful"}
        or invoices.filter(Payment_Status__iexact="paid").exists()
        or renewals.filter(Payment_Status__iexact="paid").exists()
        or all_subscriptions.filter(Q(Last_Payment_Status__iexact="paid") | Q(payment_confirmed=True)).exists()
    ):
        payment_ok = True

    subscription_ok = bool(active_subscriptions)
    critical = _count_open_critical_tickets(account, instances)

    # Latest renewal outcome (completed/renewed/active vs overdue/failed).
    outcomes = {"completed": True, "renewed": True, "active": True, "overdue": False, "failed": False}
    renewal_ok = None
    for status in renewals.order_by("-Created_Date", "-id").values_list("Renewal_Status", flat=True):
        state = (status or "").strip().lower()
        if state in outcomes:
            renewal_ok = outcomes[state]
            break

    cancellation_ok = None
    cancel_name = (account.Organization_Name or getattr(account, "Account_Name", "") or "").strip()
    if cancel_name:
        cancel_qs = Cancelplans.objects.filter(
            Customer_Name__iexact=cancel_name,
            Is_Deleted=False,
            status=False,
        )
        if account.Organization_Id_id:
            cancel_qs = cancel_qs.filter(OrganizationId_id=account.Organization_Id_id)
        cancellation_ok = not cancel_qs.exists()

    factors = [
        ("on_time_payments", "Billing", 35, payment_ok),
        ("valid_subscription", "Subscription", 20, subscription_ok),
        ("no_open_critical_tickets", "Support", 20, critical == 0 if critical is not None else None),
        ("renewal_history", "Renewal", 15, renewal_ok),
        ("no_pending_cancellation", "Continuity", 10, cancellation_ok),
    ]
    available = sum(weight for _, _, weight, passed in factors if passed is not None)
    earned = sum(weight for _, _, weight, passed in factors if passed)
    score = round((earned / available) * 100) if available > 0 else 0
    if score >= 80:
        status, color = "Healthy", "emerald"
    elif score >= 50:
        status, color = "Needs Attention", "amber"
    else:
        status, color = "At Risk", "rose"
    return {
        "score": score, "status": status, "color": color,
        "open_critical_tickets": critical,
        "available_weight": available,
        "checklist": [
            {"key": key, "label": label, "weight": weight, "passed": passed}
            for key, label, weight, passed in factors
        ],
    }


def _to_aware_datetime(dt):
    """Ensure datetime matches Django's USE_TZ configuration."""
    if getattr(settings, "USE_TZ", True) and timezone.is_naive(dt):
        return timezone.make_aware(dt)
    return dt


def _compute_usage_trend(instances, licensed_seats, days=DEFAULT_PERIOD_DAYS, months=DEFAULT_TREND_MONTHS, year=None):
    """Compute monthly active user trend series and period-over-period growth."""
    now_dt = timezone.now()

    if year is not None:
        month_slots = [(year, m) for m in range(1, 13)]
        range_start = _to_aware_datetime(datetime(year, 1, 1))
        range_end = _to_aware_datetime(datetime(year + 1, 1, 1))
    else:
        month_slots = [
            _subtract_months(now_dt.year, now_dt.month, offset)
            for offset in range(months - 1, -1, -1)
        ]
        first_y, first_m = month_slots[0]
        range_start = _to_aware_datetime(datetime(first_y, first_m, 1))
        range_end = now_dt

    counts_by_month = {}
    if instances:
        rows = (
            UserActivity.objects.exclude(external_user_id__isnull=True).exclude(external_user_id="").filter(
                instance__in=instances,
                created_at__gte=range_start,
                created_at__lte=range_end,
            )
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(active_users=Count("external_user_id", distinct=True))
            .order_by("month")
        )
        for row in rows:
            month_dt = row.get("month")
            if month_dt:
                counts_by_month[(month_dt.year, month_dt.month)] = row.get("active_users", 0)

    monthly_data = []
    for yr, mo in month_slots:
        label = datetime(yr, mo, 1).strftime("%b")
        monthly_data.append(
            {
                "month": label,
                "year_month": f"{yr:04d}-{mo:02d}",
                "active_users": counts_by_month.get((yr, mo), 0),
                "target_users": licensed_seats,
            }
        )

    # Period-over-period active user growth: current `days` vs preceding `days`.
    cur_start = now_dt - timedelta(days=days)
    prev_start = cur_start - timedelta(days=days)
    if instances:
        cur_users = (
            UserActivity.objects.exclude(external_user_id__isnull=True).exclude(external_user_id="").filter(instance__in=instances, created_at__gte=cur_start, created_at__lte=now_dt)
            .order_by().values("external_user_id")
            .distinct()
            .count()
        )
        prev_users = (
            UserActivity.objects.exclude(external_user_id__isnull=True).exclude(external_user_id="").filter(instance__in=instances, created_at__gte=prev_start, created_at__lt=cur_start)
            .order_by().values("external_user_id")
            .distinct()
            .count()
        )
    else:
        cur_users = 0
        prev_users = 0

    if prev_users > 0:
        growth_pct = round(((cur_users - prev_users) / prev_users) * 100)
    else:
        growth_pct = None

    if growth_pct is None:
        direction = "up" if cur_users else "flat"
        growth_label = "New activity since previous period" if cur_users else "No comparison available"
    elif growth_pct > 0:
        direction = "up"
        growth_label = f"+{growth_pct}% vs. previous period"
    elif growth_pct < 0:
        direction = "down"
        growth_label = f"{growth_pct}% vs. previous period"
    else:
        direction = "flat"
        growth_label = "0% vs. previous period"

    max_monthly = max((pt["active_users"] for pt in monthly_data), default=0)
    return {
        "title": "Usage Trend – Active Users",
        "growth_pct": growth_pct,
        "direction": direction,
        "growth_label": growth_label,
        "max_val": max(licensed_seats, max_monthly),
        "monthly_data": monthly_data,
    }


def build_customer_usage_health_overview(account, product_pk=None, days=DEFAULT_PERIOD_DAYS, months=DEFAULT_TREND_MONTHS, year=None):
    """Aggregate Usage & Adoption, Customer Health, and Usage Trend for a given Account."""
    scope = _get_customer_scope(account, product_pk=product_pk)
    usage_and_adoption = _compute_usage_and_adoption(
        account=account,
        subscriptions=scope["active_subscriptions"],
        instances=scope["instances"],
        licensed_seats=scope["licensed_seats"],
        days=days,
    )
    customer_health = _compute_customer_health(
        account=account,
        all_subscriptions=scope["all_subscriptions"],
        active_subscriptions=scope["active_subscriptions"],
        instances=scope["instances"],
    )
    usage_trend = _compute_usage_trend(
        instances=scope["instances"],
        licensed_seats=scope["licensed_seats"],
        days=days,
        months=months,
        year=year,
    )

    customer_name = (
        account.Organization_Name
        or (account.Organization_Id.Organization_Name if account.Organization_Id else None)
        or account.Contact_Name
        or f"Customer #{account.id}"
    )

    return {
        "customer_id": account.id,
        "account_code": account.Account_Id,
        "customer_name": customer_name,
        "product_id": product_pk,
        "period_days": days,
        "linked_tenants": len(scope["instances"]),
        "licenses": scope["licenses"],
        "account_assignment": (
            {"product": ", ".join(row["product"] for row in scope["profile_assignments"]),
             "plan": ", ".join(row["plan"] for row in scope["profile_assignments"]),
             "seats": scope["licensed_seats"]} if scope["profile_assignments"] else
            {"product": account.Primary_Product, "plan": account.Subscribed_Plan,
             "seats": scope["licensed_seats"]}
            if product_pk is None and not scope["all_subscriptions"].exists()
            and (account.Primary_Product or account.Subscribed_Plan or scope["licensed_seats"])
            else None
        ),
        "usage_and_adoption": usage_and_adoption,
        "customer_health": customer_health,
        "usage_trend": usage_trend,
    }
