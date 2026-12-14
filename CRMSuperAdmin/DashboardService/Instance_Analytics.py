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

from django.db import connections
from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.conf import settings
from django.core.cache import cache
from datetime import timedelta
import shutil
import time as time_mod
from urllib.parse import urlparse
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


def get_live_infrastructure_telemetry():
    """Collect real-time PostgreSQL, disk storage, and Redis telemetry."""
    db_status = "Healthy"
    db_latency_ms = None
    active_conns = 0
    max_conns = 100
    try:
        t0 = time_mod.perf_counter()
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database();")
            active_conns = int(cursor.fetchone()[0])
            cursor.execute("SHOW max_connections;")
            max_conns = int(cursor.fetchone()[0])
        db_latency_ms = round((time_mod.perf_counter() - t0) * 1000, 1)
    except Exception:
        db_status = "Degraded"

    disk_used_gb = 0.0
    disk_total_gb = 0.0
    disk_pct = 0
    try:
        usage = shutil.disk_usage(settings.BASE_DIR)
        disk_used_gb = round(usage.used / (1024 ** 3), 1)
        disk_total_gb = round(usage.total / (1024 ** 3), 1)
        disk_pct = round((usage.used / usage.total) * 100) if usage.total else 0
    except Exception:
        pass

    redis_status = "Unconfigured"
    redis_backlog = None
    broker_url = getattr(settings, "CELERY_BROKER_URL", "")
    if broker_url and "redis" in broker_url:
        try:
            import redis
            parsed = urlparse(broker_url)
            r_client = redis.Redis(
                host=parsed.hostname or "127.0.0.1",
                port=parsed.port or 6379,
                db=int((parsed.path or "/0").lstrip("/") or 0),
                socket_connect_timeout=1,
                socket_timeout=1,
            )
            r_client.ping()
            redis_backlog = int(r_client.llen("celery"))
            redis_status = "Connected"
        except Exception:
            redis_status = "Offline"

    return {
        "db_status": db_status,
        "db_latency_ms": db_latency_ms,
        "db_connections_active": active_conns,
        "db_connections_max": max_conns,
        "db_connections_pct": round((active_conns / max_conns) * 100, 1) if max_conns else 0.0,
        "disk_used_gb": disk_used_gb,
        "disk_total_gb": disk_total_gb,
        "disk_utilization_pct": disk_pct,
        "redis_status": redis_status,
        "redis_queue_backlog": redis_backlog,
    }


# Combine All Analytics
def get_instance_analytics():
    tenant_details = get_fleet_tenant_details()
    provisioned_seats = sum(int(item.get("seats") or 0) for item in tenant_details)
    total_mrr = round(sum(float(item.get("mrr") or 0.0) for item in tenant_details), 2)
    total_tenants = TenantLifecycleProfile.objects.count()
    active_tenants = TenantLifecycleProfile.objects.filter(status__iexact="active").count()
    trial_tenants = TenantLifecycleProfile.objects.filter(status__iexact="trial").count()
    suspended_tenants = TenantLifecycleProfile.objects.filter(
        status__in=["Suspended", "Terminated", "Inactive"]
    ).count()
    fleet_health_pct = round((active_tenants / total_tenants) * 100, 1) if total_tenants else 0.0

    by_product = [
        {
            "product_name": row.get("product_name") or "Unassigned",
            "product_type": row.get("product_name") or "Unassigned",
            "total": row.get("total", 0),
        }
        for row in get_instances_by_product()
    ]

    return {
        "total_instances": get_total_instances(),
        "active_instances": get_active_instances(),
        "total_tenants": total_tenants,
        "active_tenants": active_tenants,
        "trial_tenants": trial_tenants,
        "suspended_tenants": suspended_tenants,
        "new_last_7_days": new_instances_last_7_days(),
        "fleet_health_pct": fleet_health_pct,
        "provisioned_seats": provisioned_seats,
        "total_mrr": total_mrr,
        "total_mrr_formatted": _format_inr(total_mrr),
        "instances_by_product": by_product,
        "status_distribution": list(get_instance_status_distribution()),
        "growth": list(get_instance_growth()),
        "tenant_growth": get_tenant_growth_series(),
        "tenant_details": tenant_details,
        "infrastructure": get_live_infrastructure_telemetry(),
    }


# Add Caching
def get_cached_instance_analytics():
    data = cache.get("instance_analytics")

    if not data or "tenant_details" not in data or "infrastructure" not in data:
        data = get_instance_analytics()
        cache.set("instance_analytics", data, timeout=300)

    return data

