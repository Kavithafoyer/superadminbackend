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
from tenant_management.models import Instance_Creation, TenantLifecycleProfile
from CRMSuperAdmin.DashboardService.superadmin_dashboard_service import (
    _format_inr,
    _sub_monthly_amount,
)


# Total Instances
def get_total_instances():
    return Instance_Creation.objects.filter(Is_Deleted=False).count()


# Instances by Product
def get_instances_by_product():
    return (
        Instance_Creation.objects.filter(Is_Deleted=False)
        .values("product_type")
        .annotate(total=Count("id"))
    )


# Active vs Inactive Instances
def get_instance_status_distribution():
    return (
        Instance_Creation.objects.filter(Is_Deleted=False)
        .values("status")
        .annotate(total=Count("id"))
    )


# Instance Growth Over Time
def get_instance_growth():
    return (
        Instance_Creation.objects.filter(Is_Deleted=False)
        .annotate(month=TruncMonth("Created_Date"))
        .values("month")
        .annotate(total=Count("id"))
        .order_by("month")
    )


# Active Instances Count (KPI Card)
def get_active_instances():
    return Instance_Creation.objects.filter(status="active", Is_Deleted=False).count()


# Instance Churn
def get_instance_churn():
    return Instance_Creation.objects.filter(status="inactive", Is_Deleted=False).count()


# Top Growing Product
def top_product():
    return (
        Instance_Creation.objects.filter(Is_Deleted=False)
        .values("product_type")
        .annotate(total=Count("id"))
        .order_by("-total")
        .first()
    )


# New Instances (Last 7 Days)
def new_instances_last_7_days():
    return Instance_Creation.objects.filter(
        Created_Date__gte=now() - timedelta(days=7),
        Is_Deleted=False
    ).count()


def get_fleet_tenant_details():
    """Return full tenant details directly from tenant_management models enriched with plan/seat telemetry."""
    profiles = list(
        TenantLifecycleProfile.objects.select_related(
            "instance",
            "instance__Product_Id",
            "application",
            "application__product",
        ).order_by("-since_date", "-id")
    )
    all_instances = list(
        Instance_Creation.objects.filter(Is_Deleted=False)
        .select_related("Product_Id")
        .order_by("-Created_Date", "-id")
    )

    sub_ids = set()
    for prof in profiles:
        if prof.instance_id and prof.instance and prof.instance.Subscription_Id_id:
            sub_ids.add(prof.instance.Subscription_Id_id)
        if prof.application_id and prof.application and prof.application.subscription_id:
            sub_ids.add(prof.application.subscription_id)
    for inst in all_instances:
        if inst.Subscription_Id_id:
            sub_ids.add(inst.Subscription_Id_id)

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

    seen_inst_ids = set()
    rows = []
    for prof in profiles:
        inst = prof.instance
        app = prof.application
        if inst:
            seen_inst_ids.add(inst.id)

        sub = None
        if inst and inst.Subscription_Id_id:
            sub = subs_by_id.get(inst.Subscription_Id_id)
        elif app and app.subscription_id:
            sub = subs_by_id.get(app.subscription_id)

        prod_name = (
            (inst.Product_Id.Product_Name or inst.Product_Id.Product_Code)
            if inst and inst.Product_Id_id and inst.Product_Id
            else (
                (app.product.Product_Name or app.product.Product_Code)
                if app and app.product_id and app.product
                else prof.product_name
            )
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
            (inst.Customer_Id_id if inst and getattr(inst, "Customer_Id_id", None) else None)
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
                "instance_id": inst.id if inst else None,
                "instance_status": inst.status if inst else None,
                "application_id": app.id if app else None,
                "account_id": account_id,
                "subdomain": prof.subdomain or (inst.Domain_Name if inst else None),
                "database_name": prof.database_name or (inst.Database_Name if inst else None),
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

    for inst in all_instances:
        if inst.id in seen_inst_ids:
            continue
        sub = subs_by_id.get(inst.Subscription_Id_id) if inst.Subscription_Id_id else None
        prod_name = (
            (inst.Product_Id.Product_Name or inst.Product_Id.Product_Code)
            if inst.Product_Id_id and inst.Product_Id
            else (inst.product_type or "Unassigned")
        )
        plan_name = (
            (
                (sub.Plan_Id.Plan_Name if sub.Plan_Id and sub.Plan_Id.Plan_Name else None)
                or sub.Plan_Name
            )
            if sub
            else "Standard"
        )
        seats = int((sub.No_Of_Users if sub and getattr(sub, "No_Of_Users", None) else 0) or 0)
        mrr_val = round(_sub_monthly_amount(sub), 2) if sub and not getattr(sub, "is_trial", False) else 0.0
        rows.append(
            {
                "id": None,
                "tenant_code": f"TEN-{inst.Tenent_Id or inst.id}",
                "tenant_name": inst.Customer_Name,
                "product_name": prod_name,
                "plan_name": plan_name,
                "status": str(inst.status or "active").title(),
                "instance_id": inst.id,
                "instance_status": inst.status,
                "application_id": None,
                "account_id": inst.Customer_Id_id,
                "subdomain": inst.Domain_Name,
                "database_name": inst.Database_Name,
                "since_date": str(inst.Created_Date.date()) if inst.Created_Date else None,
                "next_renewal_date": str(sub.end_date) if sub and getattr(sub, "end_date", None) else None,
                "seats": seats,
                "mrr": mrr_val,
                "mrr_formatted": _format_inr(mrr_val),
                "primary_contact_name": inst.Customer_Name,
                "primary_contact_email": inst.Customer_Email,
                "primary_contact_phone": None,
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

