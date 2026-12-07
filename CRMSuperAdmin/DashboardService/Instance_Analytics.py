# # Total Instances
# def get_total_instances():
#     return Instance.objects.filter(is_deleted=False).count()
# # Instances by Product
# from django.db.models import Count

# def get_instances_by_product():
#     return (
#         Instance.objects.filter(is_deleted=False)
#         .values("product_type")
#         .annotate(total=Count("id"))
#     )

# # output like
# # [
# #   {"product_type": "education", "total": 120},
# #   {"product_type": "retail", "total": 80}
# # ]

# # Active vs Inactive Instances
# def get_instance_status_distribution():
#     return (
#         Instance.objects.filter(is_deleted=False)
#         .values("status")
#         .annotate(total=Count("id"))
#     )
# # [
# #   {"status": "active", "total": 150},
# #   {"status": "inactive", "total": 30}
# # ]
# # Instance Growth Over Time
# from django.db.models.functions import TruncMonth

# def get_instance_growth():
#     return (
#         Instance.objects.filter(is_deleted=False)
#         .annotate(month=TruncMonth("created_at"))
#         .values("month")
#         .annotate(total=Count("id"))
#         .order_by("month")
#     )

# # Active Instances Count (KPI Card)
# def get_active_instances():
#     return Instance.objects.filter(status="active").count()

# # Combine All Analytics
# def get_instance_analytics():
#     return {
#         "total_instances": get_total_instances(),
#         "active_instances": get_active_instances(),
#         "instances_by_product": list(get_instances_by_product()),
#         "status_distribution": list(get_instance_status_distribution()),
#         "growth": list(get_instance_growth()),
#     }

# # Add Caching
# from django.core.cache import cache

# def get_cached_instance_analytics():
#     data = cache.get("instance_analytics")

#     if not data:
#         data = get_instance_analytics()
#         cache.set("instance_analytics", data, timeout=300)

#     return data

# # 1. Instance Churn
# def get_instance_churn():
#     return Instance.objects.filter(status="inactive").count()

# # 2. Top Growing Product
# def top_product():
#     return (
#         Instance.objects.values("product_type")
#         .annotate(total=Count("id"))
#         .order_by("-total")
#         .first()
#     )

# # 3. New Instances (Last 7 Days)
# from datetime import timedelta
# from django.utils.timezone import now

# def new_instances_last_7_days():
#     return Instance.objects.filter(
#         created_at__gte=now() - timedelta(days=7)
#     ).count()

from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.core.cache import cache
from datetime import timedelta
from django.utils.timezone import now
from rest_framework.views import APIView
from rest_framework.response import Response
from ..models import Subscriptions
from tenant_management.models import TenantLifecycleProfile
from CRMSuperAdmin.DashboardService.superadmin_dashboard_service import (
    _format_inr,
    _sub_monthly_amount,
)


# Total Instances
def get_total_instances():
    return TenantLifecycleProfile.objects.count()


# Instances by Product
def get_instances_by_product():
    return (
        TenantLifecycleProfile.objects.all()
        .values("product_name")
        .annotate(total=Count("id"))
    )


# Active vs Inactive Instances
def get_instance_status_distribution():
    return (
        TenantLifecycleProfile.objects.all()
        .values("status")
        .annotate(total=Count("id"))
    )


# Instance Growth Over Time
def get_instance_growth():
    return (
        TenantLifecycleProfile.objects.all()
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(total=Count("id"))
        .order_by("month")
    )


# Active Instances Count (KPI Card)
def get_active_instances():
    return TenantLifecycleProfile.objects.filter(status__iexact="Active").count()


# Instance Churn
def get_instance_churn():
    return TenantLifecycleProfile.objects.filter(status__in=["Suspended", "Terminated", "Inactive"]).count()


# Top Growing Product
def top_product():
    return (
        TenantLifecycleProfile.objects.all()
        .values("product_name")
        .annotate(total=Count("id"))
        .order_by("-total")
        .first()
    )


# New Instances (Last 7 Days)
def new_instances_last_7_days():
    return TenantLifecycleProfile.objects.filter(
        created_at__gte=now() - timedelta(days=7)
    ).count()


def get_fleet_tenant_details():
    """Return full tenant details directly from TenantLifecycleProfile enriched with plan/seat telemetry."""
    profiles = list(
        TenantLifecycleProfile.objects.select_related(
            "account",
            "product",
            "application",
            "application__product",
        ).order_by("-since_date", "-id")
    )

    sub_ids = set()
    for prof in profiles:
        if prof.application_id and prof.application and prof.application.subscription_id:
            sub_ids.add(prof.application.subscription_id)

    subs_by_id = (
        {
            sub.id: sub
            for sub in Subscriptions.objects.filter(
                id__in=sub_ids, Is_Deleted=False
            ).select_related("Plan_Id")
        }
        if sub_ids
        else {}
    )

    rows = []
    for prof in profiles:
        app = prof.application
        sub = subs_by_id.get(app.subscription_id) if app and app.subscription_id else None

        prod_obj = prof.product or (app.product if app and app.product_id else None)
        prod_name = (
            (prod_obj.Product_Name or prod_obj.Product_Code)
            if prod_obj
            else prof.product_name
        )
        plan_name = (
            (
                (sub.Plan_Id.Plan_Name if sub.Plan_Id and sub.Plan_Id.Plan_Name else None)
                or sub.Plan_Name
            )
            if sub
            else ((app.plan_name if app and app.plan_name else None) or prof.plan_name)
        )
        seats = int(
            (sub.No_Of_Users if sub and getattr(sub, "No_Of_Users", None) else None)
            or (app.expected_users if app and getattr(app, "expected_users", None) else 0)
            or 0
        )
        mrr_val = round(_sub_monthly_amount(sub), 2) if sub and not getattr(sub, "is_trial", False) else 0.0
        account_id = (
            prof.account_id
            or (app.account_id if app else None)
            or (sub.Customer_Id_id if sub and getattr(sub, "Customer_Id_id", None) else None)
        )
        renewal_date = (
            str(prof.next_renewal_date)
            if prof.next_renewal_date
            else (str(sub.end_date) if sub and getattr(sub, "end_date", None) else None)
        )

        rows.append(
            {
                "id": prof.id,
                "tenant_code": prof.tenant_code,
                "tenant_name": prof.tenant_name,
                "product_name": prod_name,
                "plan_name": plan_name,
                "status": prof.status,
                "instance_id": None,
                "instance_status": str(prof.status or "active").lower(),
                "application_id": app.id if app else None,
                "account_id": account_id,
                "subdomain": prof.subdomain,
                "database_name": prof.database_name,
                "since_date": str(prof.since_date) if prof.since_date else None,
                "next_renewal_date": renewal_date,
                "seats": seats,
                "mrr": mrr_val,
                "mrr_formatted": _format_inr(mrr_val),
                "primary_contact_name": prof.primary_contact_name,
                "primary_contact_email": prof.primary_contact_email,
                "primary_contact_phone": prof.primary_contact_phone,
                "source": "tenant_management",
            }
        )

    return rows


def get_tenant_growth_series():
    """Build cumulative monthly active and trial tenant series from tenant_management.TenantLifecycleProfile."""
    profiles = list(TenantLifecycleProfile.objects.values("since_date", "status"))
    buckets = {}
    for row in profiles:
        sd = row.get("since_date")
        if not sd:
            continue
        ym = (sd.year, sd.month)
        if ym not in buckets:
            buckets[ym] = {"active": 0, "trial": 0, "other": 0}
        st = str(row.get("status") or "").lower()
        if st == "trial":
            buckets[ym]["trial"] += 1
        elif st == "active":
            buckets[ym]["active"] += 1
        else:
            buckets[ym]["other"] += 1

    running_active = 0
    running_trial = 0
    running_total = 0
    series = []
    for yr, mo in sorted(buckets.keys()):
        b = buckets[(yr, mo)]
        running_active += b["active"]
        running_trial += b["trial"]
        running_total += b["active"] + b["trial"] + b["other"]
        series.append(
            {
                "month": f"{yr:04d}-{mo:02d}",
                "period": now().replace(year=yr, month=mo, day=1).strftime("%b"),
                "active": running_active,
                "trial": running_trial,
                "total": running_total,
            }
        )
    return series


# Combine All Analytics
def get_instance_analytics():
    tenant_details = get_fleet_tenant_details()
    provisioned_seats = sum(int(item.get("seats") or 0) for item in tenant_details)
    return {
        "total_instances": get_total_instances(),
        "active_instances": get_active_instances(),
        "total_tenants": TenantLifecycleProfile.objects.count(),
        "active_tenants": TenantLifecycleProfile.objects.filter(status__iexact="active").count(),
        "provisioned_seats": provisioned_seats,
        "instances_by_product": list(get_instances_by_product()),
        "status_distribution": list(get_instance_status_distribution()),
        "growth": list(get_instance_growth()),
        "tenant_growth": get_tenant_growth_series(),
        "tenant_details": tenant_details,
    }


# Add Caching
def get_cached_instance_analytics():
    data = cache.get("instance_analytics")

    if not data or "tenant_details" not in data:
        data = get_instance_analytics()
        cache.set("instance_analytics", data, timeout=300)

    return data

