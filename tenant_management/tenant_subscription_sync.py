import logging

import requests
from django.utils import timezone

from .models import TenantLifecycleProfile, TenantSubscriptionLog

logger = logging.getLogger(__name__)


def serialize_tenant_subscription_log(log_obj):
    return {
        "id": log_obj.id,
        "tenant_profile_id": log_obj.tenant_profile_id,
        "tenant_name": getattr(log_obj.tenant_profile, "tenant_name", None) if log_obj.tenant_profile_id else None,
        "tenant_code": getattr(log_obj.tenant_profile, "tenant_code", None) if log_obj.tenant_profile_id else None,
        "subscription_id": log_obj.subscription_id,
        "subscription_code": log_obj.subscription_code,
        "account_id": log_obj.account_id,
        "product_id": log_obj.product_id,
        "tenant_domain": log_obj.tenant_domain,
        "target_url": log_obj.target_url,
        "remote_id": log_obj.remote_id,
        "remote_tenant_subscription_id": log_obj.remote_tenant_subscription_id,
        "action": log_obj.action,
        "status": log_obj.status,
        "http_status": log_obj.http_status,
        "request_payload": log_obj.request_payload,
        "response_body": log_obj.response_body,
        "error_message": log_obj.error_message,
        "triggered_by_id": log_obj.triggered_by_id,
        "created_at": log_obj.created_at.isoformat() if log_obj.created_at else None,
    }


def _resolve_tenant_domain(*, explicit_domain=None, pipeline=None, tenant_profile=None):
    if explicit_domain and str(explicit_domain).strip():
        return str(explicit_domain).strip()
    if pipeline:
        checklist = getattr(pipeline, "checklist_data", None)
        if isinstance(checklist, dict) and checklist.get("godaddy_domain"):
            return str(checklist["godaddy_domain"]).strip()
        if getattr(pipeline, "subdomain", None):
            return str(pipeline.subdomain).strip()
    if tenant_profile:
        onboarding = getattr(tenant_profile, "onboarding", None)
        if onboarding and isinstance(getattr(onboarding, "checklist_data", None), dict):
            gd = onboarding.checklist_data.get("godaddy_domain")
            if gd:
                return str(gd).strip()
        if getattr(tenant_profile, "subdomain", None):
            return str(tenant_profile.subdomain).strip()
    return None


def _resolve_subscription(*, subscription=None, pipeline=None, tenant_profile=None):
    if subscription:
        return subscription
    app = None
    if pipeline and getattr(pipeline, "application", None):
        app = pipeline.application
    elif tenant_profile and getattr(tenant_profile, "application", None):
        app = tenant_profile.application
    if app and getattr(app, "subscription", None):
        return app.subscription

    account = None
    if tenant_profile and getattr(tenant_profile, "account", None):
        account = tenant_profile.account
    elif pipeline and getattr(pipeline, "account", None):
        account = pipeline.account
    elif app and getattr(app, "account", None):
        account = app.account

    if account:
        from CRMSuperAdmin.models import Subscriptions

        return (
            Subscriptions.objects.filter(Customer_Id=account, Is_Deleted=False)
            .order_by("-id")
            .first()
        )
    return None


def build_tenant_subscription_payload(subscription, *, tenant_profile=None, org_id_override=None):
    """Build payload matching the user-side TenantSubscription model constraints."""
    plan = getattr(subscription, "Plan_Id", None) if subscription else None
    account = (
        (getattr(subscription, "Customer_Id", None) if subscription else None)
        or (getattr(tenant_profile, "account", None) if tenant_profile else None)
    )
    product = (
        (getattr(subscription, "Product_Id", None) if subscription else None)
        or (getattr(tenant_profile, "product", None) if tenant_profile else None)
    )

    raw_status = str(getattr(subscription, "status", "") or "").strip().lower()
    mapped_status = "inactive" if raw_status in ("expired", "cancelled", "suspended", "inactive") else "active"

    sub_code = str(
        getattr(subscription, "Subscription_Id", "") or getattr(subscription, "id", "") or ""
    )[:20]
    old_sub = getattr(subscription, "previous_subscription", None)
    old_sub_code = str(getattr(old_sub, "Subscription_Id", "") or "")[:20] if old_sub else ""
    plan_code = str(
        getattr(plan, "Plan_Id", "") or getattr(plan, "id", "") or ""
    )[:20] if plan else ""
    plan_name = str(
        getattr(subscription, "Plan_Name", "") or getattr(plan, "Plan_Name", "") or ""
    )[:20]
    sub_name = str(
        getattr(subscription, "Subscription_Name", "") or plan_name or sub_code
    )[:20]
    customer_name = str(
        getattr(account, "Organization_Name", "")
        or getattr(account, "Contact_Name", "")
        or getattr(subscription, "Customer_Name", "")
        or ""
    )[:100]
    customer_id = str(
        getattr(account, "Account_Id", "") or getattr(account, "id", "") or ""
    )[:100] if account else ""
    product_id = str(
        getattr(product, "Product_Code", "") or getattr(product, "id", "") or ""
    )[:250] if product else ""

    features = []
    if plan and hasattr(plan, "Product_Feature"):
        try:
            features = list(plan.Product_Feature.values_list("Feature_Name", flat=True))
        except Exception:
            features = []

    addon_names = []
    if subscription and hasattr(subscription, "AllocatedAddons"):
        try:
            addon_names = [
                str(a) for a in subscription.AllocatedAddons.values_list("Addon_Name", flat=True) if a
            ]
        except Exception:
            addon_names = []
    addons_csv = ", ".join(addon_names)[:100]

    org_id = org_id_override if org_id_override is not None else getattr(subscription, "Organization_Id_id", None)
    base_users = getattr(subscription, "Base_Users", None)
    if base_users is None and plan:
        base_users = getattr(plan, "No_Of_Users", 0)
    base_storage = getattr(subscription, "Basestorage_Size", None)
    if base_storage is None and plan:
        base_storage = getattr(plan, "AllocatedStorage", 0)

    start_date = getattr(subscription, "start_date", None) or getattr(subscription, "SubscriptionDate", None)
    end_date = getattr(subscription, "end_date", None)
    next_renewal = getattr(subscription, "Next_Renewal_Date", None)

    payload = {
        "Status": mapped_status,
        "Organization_Id": int(org_id) if org_id is not None and str(org_id).isdigit() else None,
        "Base_users": int(base_users or 0),
        "Additional_users": int(getattr(subscription, "Additional_users", 0) or 0),
        "Base_storage": int(base_storage or 0),
        "Additional_storage": int(getattr(subscription, "Additional_storage", 0) or 0),
        "Plan_name": plan_name,
        "Plan_Id": plan_code,
        "Subscription_name": sub_name,
        "Subscription_id": sub_code,
        "Customername": customer_name,
        "Customer_Id": customer_id,
        "Subscription_date": str(start_date) if start_date else None,
        "Expiry_date": str(end_date) if end_date else None,
        "Next_Renewal_Date": str(next_renewal) if next_renewal else None,
        "Last_Payment_Status": str(getattr(subscription, "Last_Payment_Status", "") or "paid")[:20],
        "Auto_Renewal_Flag": bool(getattr(subscription, "Auto_Renewal_Flag", False)),
        "Features": features,
        "Addon_Feature": addons_csv,
        "Additional_Addon": addons_csv,
        "old_Subscriptionid": old_sub_code,
        "product_id": product_id,
        "subscription_extended": False,
        "subscription_extended_id": "",
    }
    return {k: v for k, v in payload.items() if v is not None}


def create_and_log_tenant_subscription(
    *,
    subscription=None,
    tenant_profile=None,
    pipeline=None,
    tenant_domain=None,
    triggered_by=None,
    org_id_override=None,
    force=False,
):
    """
    Idempotently create (POST) or update (PATCH when force=True and remote_id exists)
    the user-side TenantSubscription record and always record a TenantSubscriptionLog row.
    """
    if not tenant_profile and pipeline:
        tenant_profile = TenantLifecycleProfile.objects.filter(onboarding=pipeline).first()
    if not tenant_profile and pipeline and getattr(pipeline, "tenant_name", None):
        tenant_profile = TenantLifecycleProfile.objects.filter(tenant_name=pipeline.tenant_name).first()

    resolved_sub = _resolve_subscription(
        subscription=subscription,
        pipeline=pipeline,
        tenant_profile=tenant_profile,
    )
    resolved_domain = _resolve_tenant_domain(
        explicit_domain=tenant_domain,
        pipeline=pipeline,
        tenant_profile=tenant_profile,
    )
    account = (
        (getattr(tenant_profile, "account", None) if tenant_profile else None)
        or (getattr(resolved_sub, "Customer_Id", None) if resolved_sub else None)
        or (getattr(pipeline, "account", None) if pipeline else None)
    )
    product = (
        (getattr(tenant_profile, "product", None) if tenant_profile else None)
        or (getattr(resolved_sub, "Product_Id", None) if resolved_sub else None)
        or (getattr(pipeline, "product", None) if pipeline else None)
    )
    sub_code = str(
        getattr(resolved_sub, "Subscription_Id", "") or getattr(resolved_sub, "id", "") or ""
    )[:50] if resolved_sub else ""
    actor = triggered_by if (triggered_by and getattr(triggered_by, "pk", None)) else None

    if not resolved_domain or not resolved_sub:
        reason = (
            "Tenant domain/subdomain could not be resolved."
            if not resolved_domain
            else "No Subscription linked to this tenant."
        )
        log = TenantSubscriptionLog.objects.create(
            tenant_profile=tenant_profile,
            subscription=resolved_sub,
            account=account,
            product=product,
            tenant_domain=resolved_domain or "",
            subscription_code=sub_code,
            action="create",
            status="SKIPPED",
            error_message=reason,
            triggered_by=actor,
        )
        return {"already_synced": False, "log": log, "status": "SKIPPED"}

    # Idempotency check
    existing_success = (
        TenantSubscriptionLog.objects.filter(
            tenant_domain=resolved_domain,
            subscription_code=sub_code,
            status="SUCCESS",
        )
        .order_by("-created_at", "-id")
        .first()
    )
    if existing_success and not force:
        return {"already_synced": True, "log": existing_success, "status": "SUCCESS"}

    payload = build_tenant_subscription_payload(
        resolved_sub,
        tenant_profile=tenant_profile,
        org_id_override=org_id_override,
    )
    target_url = f"https://backend.crmfarm.app/{resolved_domain}/user/TenantSubscriptionCRUD/"
    action = "create"
    http_method = requests.post
    if force and existing_success and existing_success.remote_id:
        action = "update"
        payload["id"] = existing_success.remote_id
        http_method = requests.patch
    elif existing_success is None and TenantSubscriptionLog.objects.filter(
        tenant_domain=resolved_domain, subscription_code=sub_code, status="FAILED"
    ).exists():
        action = "retry"

    http_status = None
    response_json = {}
    error_message = ""
    remote_id = None
    remote_code = ""
    sync_status = "FAILED"

    try:
        resp = http_method(url=target_url, json=payload, timeout=15)
        http_status = resp.status_code
        try:
            parsed = resp.json()
            response_json = parsed if isinstance(parsed, dict) else {"data": parsed}
        except Exception:
            response_json = {"raw": (resp.text or "")[:1000]}

        if resp.status_code in (200, 201):
            sync_status = "SUCCESS"
            data_node = response_json.get("data") if isinstance(response_json.get("data"), dict) else response_json
            if isinstance(data_node, dict):
                raw_rid = data_node.get("id")
                if raw_rid is not None and str(raw_rid).isdigit():
                    remote_id = int(raw_rid)
                remote_code = str(data_node.get("TenantSubscription_Id") or "")[:50]
            if not remote_id and existing_success and existing_success.remote_id:
                remote_id = existing_success.remote_id
            if not remote_code and existing_success and existing_success.remote_tenant_subscription_id:
                remote_code = existing_success.remote_tenant_subscription_id
        else:
            error_message = f"HTTP {resp.status_code}: {(resp.text or '')[:400]}"
            logger.warning("TenantSubscription sync failed for %s (%s): %s", resolved_domain, sub_code, error_message)
    except Exception as exc:
        error_message = str(exc)
        logger.warning("TenantSubscription sync exception for %s (%s): %s", resolved_domain, sub_code, exc)

    log = TenantSubscriptionLog.objects.create(
        tenant_profile=tenant_profile,
        subscription=resolved_sub,
        account=account,
        product=product,
        tenant_domain=resolved_domain,
        subscription_code=sub_code,
        target_url=target_url,
        remote_id=remote_id,
        remote_tenant_subscription_id=remote_code,
        action=action,
        status=sync_status,
        http_status=http_status,
        request_payload=payload,
        response_body=response_json,
        error_message=error_message,
        triggered_by=actor,
        created_at=timezone.now(),
    )
    return {"already_synced": False, "log": log, "status": sync_status}
