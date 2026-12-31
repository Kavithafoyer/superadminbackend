import html as _html
import logging

import razorpay
import requests
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from rest_framework.views import APIView

from sa_notifications.models import Notification as SANotification
from sa_notifications.services import NotificationService

from .models import (
    Account,
    Additionalstoragerequest,
    Additionallicenserequest,
    Addsubscriptionrequest,
    Invoice,
    Payments,
    Subscriptions,
    UserAdmin,
    UserMailConfiguration,
    UserNotification,
)
from .serializer import Paymentsserializer, UserNotificationSerializer

logger = logging.getLogger(__name__)


REQUEST_SPECS = {
    "license": {
        "model": Additionallicenserequest,
        "code_field": "Licensereqid",
        "label": "Additional Licence",
        "invoice_for": "Additional Licence",
        "qty_field": "Requestedusers",
        "unit_field": "UserPerAmount",
        "total_field": "UserTotalAmount",
        "user_path": "Additionallicenserequest/",
        "frontend_link": "/request-module/additional-licence",
        "qty_unit": "Users",
    },
    "storage": {
        "model": Additionalstoragerequest,
        "code_field": "AddStorageRequestKey",
        "label": "Additional Storage",
        "invoice_for": "Additional Storage",
        "qty_field": "Requestedstorage",
        "unit_field": "storagePerAmount",
        "total_field": "storageTotalAmount",
        "user_path": "Additionalstoragerequest/",
        "frontend_link": "/request-module/additional-storage",
        "qty_unit": "GB",
    },
    "addon": {
        "model": Addsubscriptionrequest,
        "code_field": "Addonsubscriptionid",
        "label": "Additional Subscription",
        "invoice_for": "Additional Subscription",
        "qty_field": "Requestedaddon",
        "unit_field": "addonPerAmount",
        "total_field": "addonTotalAmount",
        "user_path": "Addsubscriptionrequest/",
        "frontend_link": "/request-module/addon-subscription",
        "qty_unit": "Add-ons",
    },
}


def normalize_request_type(raw_type):
    val = str(raw_type or "").strip().lower()
    if val in ("license", "licence", "additional_license", "additional-licence", "additional_licence", "additionallicenserequest"):
        return "license"
    if val in ("storage", "additional_storage", "additional-storage", "additionalstoragerequest"):
        return "storage"
    if val in ("addon", "add_on", "addon_subscription", "addon-subscription", "additional_subscription", "additional-subscription", "addsubscriptionrequest"):
        return "addon"
    return None


def _get_views_helpers():
    """Late import to avoid circular import with CRMSuperAdmin.views."""
    from . import views as v

    return v


def _build_request_email_html(
    *,
    org_name,
    sender_name,
    account_name,
    label,
    request_code,
    invoice_code,
    subscription_name,
    qty_display,
    invoice_date,
    formatted_total,
    payment_link,
    website_url,
    custom_message="",
):
    safe_org = _html.escape(str(org_name or "SuperAdmin"))
    safe_sender = _html.escape(str(sender_name or org_name or "Billing Team"))
    safe_account = _html.escape(str(account_name or "Customer"))
    safe_label = _html.escape(str(label or "Request"))
    safe_req_code = _html.escape(str(request_code or ""))
    safe_inv_code = _html.escape(str(invoice_code or ""))
    safe_sub = _html.escape(str(subscription_name or "Subscription"))
    safe_qty = _html.escape(str(qty_display or "—"))
    safe_inv_date = _html.escape(str(invoice_date or ""))
    safe_website = _html.escape(str(website_url or ""))

    if custom_message:
        safe_custom = _html.escape(custom_message).replace("\r\n", "\n").replace("\n", "<br />")
        if "{{PAYMENT_LINK}}" in safe_custom:
            inline_link = (
                f'<a href="{_html.escape(str(payment_link))}" style="color:#6222cc;font-weight:600;text-decoration:underline;word-break:break-all;">{_html.escape(str(payment_link))}</a>'
                if payment_link
                else '<span style="color:#64748b;font-style:italic;">(Payment link attached below)</span>'
            )
            safe_custom = safe_custom.replace("{{PAYMENT_LINK}}", inline_link)
        intro_html = f'<p style="margin:0 0 20px 0;font-size:13.5px;color:#334155;line-height:1.6;">{safe_custom}</p>'
    else:
        intro_html = (
            f'<p style="margin:0 0 10px 0;font-size:14.5px;font-weight:700;color:#0f172a;">Dear {safe_account},</p>'
            f'<p style="margin:0 0 20px 0;font-size:13.5px;color:#475569;line-height:1.6;">'
            f'An invoice has been generated for your {safe_label.lower()} request. Please review the summary below and complete your payment so we can activate it promptly.'
            f'</p>'
        )

    req_row = (
        f'<tr>'
        f'<td align="left" width="42%" style="padding:10px 16px;color:#64748b;font-size:12.5px;border-bottom:1px solid #eef2f7;vertical-align:top;">Request Reference</td>'
        f'<td align="right" width="58%" style="padding:10px 16px;color:#6222cc;font-size:12.5px;font-weight:700;border-bottom:1px solid #eef2f7;vertical-align:top;">{safe_req_code}</td>'
        f'</tr>'
        if safe_req_code
        else ""
    )

    button_html = ""
    if payment_link:
        safe_pay = _html.escape(str(payment_link))
        button_html = f"""
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin:20px 0 8px 0;">
          <tr>
            <td align="center">
              <table role="presentation" cellspacing="0" cellpadding="0" border="0">
                <tr>
                  <td align="center" bgcolor="#6222cc" style="background-color:#6222cc;border-radius:6px;">
                    <a href="{safe_pay}"
                       style="display:inline-block;padding:8px 18px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;font-size:12px;font-weight:600;color:#ffffff;text-decoration:none;border-radius:6px;line-height:1.2;">
                      Pay &#8377; {formatted_total}
                    </a>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
        </table>
        <p style="margin:8px 0 0 0;font-size:11px;color:#64748b;text-align:center;line-height:1.5;">
          Having trouble with the button? Open this link:<br />
          <a href="{safe_pay}" style="color:#6222cc;text-decoration:underline;word-break:break-all;">{safe_pay}</a>
        </p>"""

    footer_html = (
        f'Visit us at <a href="{safe_website}" style="color:#6222cc;text-decoration:none;font-weight:600;">{safe_website}</a>'
        if safe_website
        else f"&copy; {safe_org} &middot; Subscription Billing Team"
    )

    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Invoice {safe_inv_code}</title>
</head>
<body style="margin:0;padding:0;background-color:#f4f3f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#1e293b;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color:#f4f3f9;padding:28px 14px;">
    <tr>
      <td align="center">
        <table role="presentation" width="580" cellspacing="0" cellpadding="0" border="0" style="max-width:580px;width:100%;background-color:#ffffff;border:1px solid #e6e3f2;border-collapse:collapse;">
          <tr>
            <td bgcolor="#6222cc" style="background-color:#6222cc;padding:22px 28px;">
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                <tr>
                  <td align="left" style="vertical-align:middle;">
                    <div style="font-size:17px;font-weight:800;color:#ffffff;letter-spacing:-0.2px;">{safe_org}</div>
                    <div style="font-size:11px;color:#e9d5ff;margin-top:3px;">{safe_label} Billing Notice</div>
                  </td>
                  <td align="right" width="120" style="vertical-align:middle;">
                    <span style="display:inline-block;background-color:#ffffff;color:#6222cc;font-size:10px;font-weight:700;padding:4px 10px;border-radius:999px;letter-spacing:0.5px;">
                      INVOICE DUE
                    </span>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:26px 28px;">
              {intro_html}
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="width:100%;border:1px solid #e2e8f0;border-collapse:collapse;background-color:#ffffff;">
                <tr>
                  <td colspan="2" bgcolor="#f8f7fc" style="background-color:#f8f7fc;padding:9px 16px;font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.7px;color:#6222cc;border-bottom:1px solid #e2e8f0;">
                    Invoice Summary
                  </td>
                </tr>
                <tr>
                  <td align="left" width="42%" style="padding:10px 16px;color:#64748b;font-size:12.5px;border-bottom:1px solid #eef2f7;vertical-align:top;">Invoice Number</td>
                  <td align="right" width="58%" style="padding:10px 16px;color:#0f172a;font-size:12.5px;font-weight:700;border-bottom:1px solid #eef2f7;vertical-align:top;">{safe_inv_code}</td>
                </tr>
                {req_row}
                <tr>
                  <td align="left" width="42%" style="padding:10px 16px;color:#64748b;font-size:12.5px;border-bottom:1px solid #eef2f7;vertical-align:top;">Request Type</td>
                  <td align="right" width="58%" style="padding:10px 16px;color:#0f172a;font-size:12.5px;font-weight:600;border-bottom:1px solid #eef2f7;vertical-align:top;">{safe_label}</td>
                </tr>
                <tr>
                  <td align="left" width="42%" style="padding:10px 16px;color:#64748b;font-size:12.5px;border-bottom:1px solid #eef2f7;vertical-align:top;">Subscription</td>
                  <td align="right" width="58%" style="padding:10px 16px;color:#0f172a;font-size:12.5px;font-weight:600;border-bottom:1px solid #eef2f7;vertical-align:top;">{safe_sub}</td>
                </tr>
                <tr>
                  <td align="left" width="42%" style="padding:10px 16px;color:#64748b;font-size:12.5px;border-bottom:1px solid #eef2f7;vertical-align:top;">Requested Quantity</td>
                  <td align="right" width="58%" style="padding:10px 16px;color:#334155;font-size:12.5px;border-bottom:1px solid #eef2f7;vertical-align:top;">{safe_qty}</td>
                </tr>
                <tr>
                  <td align="left" width="42%" style="padding:10px 16px;color:#64748b;font-size:12.5px;border-bottom:1px solid #e2e8f0;vertical-align:top;">Invoice Date</td>
                  <td align="right" width="58%" style="padding:10px 16px;color:#334155;font-size:12.5px;border-bottom:1px solid #e2e8f0;vertical-align:top;">{safe_inv_date}</td>
                </tr>
                <tr>
                  <td align="left" width="42%" bgcolor="#f5f3ff" style="background-color:#f5f3ff;padding:12px 16px;color:#0f172a;font-size:13.5px;font-weight:800;vertical-align:middle;">Total Amount Due</td>
                  <td align="right" width="58%" bgcolor="#f5f3ff" style="background-color:#f5f3ff;padding:12px 16px;color:#6222cc;font-size:16px;font-weight:800;vertical-align:middle;">&#8377; {formatted_total}</td>
                </tr>
              </table>
              {button_html}
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin-top:20px;background-color:#f8fafc;border:1px solid #e2e8f0;border-collapse:collapse;">
                <tr>
                  <td style="padding:10px 14px;font-size:11.5px;color:#475569;line-height:1.5;">
                    <strong style="color:#0f172a;">Secure Payment:</strong> Payments are processed safely via Razorpay. Once your payment is confirmed, your request status will be updated automatically.
                  </td>
                </tr>
              </table>
              <p style="margin:22px 0 0 0;font-size:12.5px;color:#475569;line-height:1.6;">
                Warm regards,<br />
                <strong style="color:#0f172a;">{safe_sender}</strong><br />
                <span style="color:#64748b;">{safe_org}</span>
              </p>
            </td>
          </tr>
          <tr>
            <td bgcolor="#f8fafc" style="background-color:#f8fafc;border-top:1px solid #e2e8f0;padding:14px 28px;text-align:center;font-size:11px;color:#64748b;">
              {footer_html}
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _apply_request_to_subscription(request_type, req_obj, subscription):
    """Idempotently apply the paid request's quantity/addon to the SuperAdmin Subscriptions record."""
    if not subscription or not req_obj:
        return
    if str(getattr(req_obj, "sync_status", "") or "").lower() == "synced":
        return

    if request_type == "license":
        qty = int(getattr(req_obj, "Requestedusers", 0) or 0)
        if qty > 0:
            subscription.Additional_users = (subscription.Additional_users or 0) + qty
        user_master_id = getattr(req_obj, "userMasterid_id", None)
        if user_master_id:
            subscription.Addtionaluser_Id.add(user_master_id)
        subscription.Updated_Date = timezone.now()
        subscription.save(update_fields=["Additional_users", "Updated_Date"])
    elif request_type == "storage":
        qty = int(getattr(req_obj, "Requestedstorage", 0) or 0)
        if qty > 0:
            subscription.Additional_storage = (subscription.Additional_storage or 0) + qty
        subscription.Updated_Date = timezone.now()
        subscription.save(update_fields=["Additional_storage", "Updated_Date"])
    elif request_type == "addon":
        addon_id = getattr(req_obj, "addonMasterid_id", None)
        if addon_id:
            subscription.AllocatedAddons.add(addon_id)
        subscription.Updated_Date = timezone.now()
        subscription.save(update_fields=["Updated_Date"])


def _sync_user_side_for_request(request_type, req_obj, subscription, invoice=None):
    """Sync both TenantSubscriptionCRUD and the matching user-side request table."""
    spec = REQUEST_SPECS[request_type]
    v = _get_views_helpers()
    tenant = v._resolve_tenant_domain_for_subscription(subscription) if subscription else None
    if not tenant:
        return {"tenant_sync": "SKIPPED", "user_request_sync": "SKIPPED"}

    tenant_sub_id = getattr(req_obj, "TenantSubscription_Id", None) or 0
    tenant_sync = "SKIPPED"
    if tenant_sub_id:
        ts_payload = {"id": tenant_sub_id}
        if request_type == "license":
            ts_payload["Additional_users"] = int(getattr(req_obj, "Requestedusers", 0) or 0)
        elif request_type == "storage":
            ts_payload["Additionalstorage"] = int(getattr(req_obj, "Requestedstorage", 0) or 0)
        elif request_type == "addon":
            addon_id = getattr(req_obj, "addonMasterid_id", None)
            ts_payload["addon_ids"] = [addon_id] if addon_id else []
        try:
            resp = requests.patch(
                url=f"https://backend.crmfarm.app/{tenant}/user/TenantSubscriptionCRUD/",
                json=ts_payload,
                timeout=10,
            )
            tenant_sync = "SUCCESS" if resp.status_code in (200, 201) else "FAILED"
            if tenant_sync == "FAILED":
                logger.warning(
                    "TenantSubscriptionCRUD sync returned %s for %s #%s: %s",
                    resp.status_code,
                    request_type,
                    getattr(req_obj, "id", None),
                    resp.text[:300],
                )
        except Exception as exc:
            logger.warning("TenantSubscriptionCRUD sync error for %s #%s: %s", request_type, getattr(req_obj, "id", None), exc)
            tenant_sync = "FAILED"

    req_code = getattr(req_obj, spec["code_field"], None)
    user_req_payload = {
        spec["code_field"]: str(req_code)[:100] if req_code else None,
        "Invoiceflg": bool(getattr(req_obj, "Invoiceflg", False)),
        "Paymentsflg": bool(getattr(req_obj, "Paymentsflg", False)),
        "sync_status": str(getattr(req_obj, "sync_status", "") or "Synced")[:100],
        "TenantSubscription_Id": int(tenant_sub_id),
    }
    if invoice and getattr(invoice, "Invoice_Id", None):
        user_req_payload["Invoice_Id"] = str(invoice.Invoice_Id)[:100]
    # Remove None values so partial PATCH never wipes existing user-side fields
    user_req_payload = {k: val for k, val in user_req_payload.items() if val is not None}

    user_request_sync = "FAILED"
    try:
        resp = requests.patch(
            url=f"https://backend.crmfarm.app/{tenant}/user/{spec['user_path']}",
            json=user_req_payload,
            timeout=10,
        )
        if resp.status_code in (200, 201):
            user_request_sync = "SUCCESS"
        else:
            logger.warning(
                "User-side %s sync returned %s for #%s: %s",
                spec["user_path"],
                resp.status_code,
                getattr(req_obj, "id", None),
                resp.text[:300],
            )
    except Exception as exc:
        logger.warning("User-side %s sync error for #%s: %s", spec["user_path"], getattr(req_obj, "id", None), exc)
        user_request_sync = "FAILED"

    return {"tenant_sync": tenant_sync, "user_request_sync": user_request_sync}


def _notify_request_payment_received(
    *,
    request_type,
    req_obj,
    account,
    subscription=None,
    invoice=None,
    payment_obj=None,
    actor=None,
):
    """Send customer receipt email, team alert email, and in-app notifications once payment is confirmed."""
    spec = REQUEST_SPECS[request_type]
    v = _get_views_helpers()
    result = {
        "notifications_sent": 0,
        "customer_email_sent": False,
        "team_email_sent": False,
    }

    payment_ref = str(
        getattr(payment_obj, "Transaction_No", None)
        or getattr(payment_obj, "Payment_Id", None)
        or ""
    ).strip()
    dedupe_key = payment_ref or str(getattr(payment_obj, "id", "") or "")
    if dedupe_key:
        try:
            if SANotification.objects.filter(
                payload__event="request_payment_received",
                payload__payment_id=dedupe_key,
                payload__request_type=request_type,
            ).exists():
                return result
        except Exception as exc:
            logger.warning("Request notification dedupe check failed: %s", exc)

    org_obj = (
        getattr(invoice, "Organization_Id", None)
        or getattr(subscription, "Organization_Id", None)
        or getattr(payment_obj, "Organization_Id", None)
    )
    org_name = getattr(org_obj, "Organization_Name", None) or "SuperAdmin Billing"
    customer_name = (
        getattr(account, "Contact_Name", None)
        or getattr(account, "Organization_Name", None)
        or getattr(req_obj, "Customername", None)
        or "Customer"
    )
    customer_email = str(getattr(account, "Mail", None) or "").strip()
    inv_code = getattr(invoice, "Invoice_Id", None) or "—"
    req_code = getattr(req_obj, spec["code_field"], None) or f"REQ-{getattr(req_obj, 'id', '')}"
    qty = getattr(req_obj, spec["qty_field"], None)
    qty_display = f"{qty} {spec['qty_unit']}" if qty is not None else "—"
    amount_val = float(getattr(payment_obj, "paid_amount", None) or getattr(invoice, "NetAmount", None) or 0)
    formatted_amount = f"{amount_val:,.2f}"

    title = f"{spec['label']} Payment Received — {req_code} ({inv_code})"
    plain_message = (
        f"Payment of INR {formatted_amount} received from {customer_name} "
        f"for {spec['label']} ({qty_display}), Invoice {inv_code} / {req_code}"
        f"{f' (Ref: {payment_ref})' if payment_ref else ''}."
    )

    recipient_map = {}
    for candidate in (
        actor,
        getattr(req_obj, "Created_By", None),
        getattr(invoice, "Created_By", None),
    ):
        if candidate and getattr(candidate, "id", None):
            recipient_map[candidate.id] = candidate
    try:
        for admin_user in UserAdmin.objects.filter(is_active=True, is_superuser=True)[:10]:
            if getattr(admin_user, "id", None):
                recipient_map[admin_user.id] = admin_user
    except Exception as exc:
        logger.warning("Failed querying superusers for request payment notification: %s", exc)

    ws_service = NotificationService()
    for user_obj in recipient_map.values():
        try:
            notif = SANotification.objects.create(
                user=user_obj,
                title=title[:255],
                message=plain_message,
                link=spec["frontend_link"],
                payload={
                    "event": "request_payment_received",
                    "request_type": request_type,
                    "request_id": getattr(req_obj, "id", None),
                    "request_code": req_code,
                    "invoice_id": getattr(invoice, "id", None),
                    "invoice_code": inv_code,
                    "payment_id": dedupe_key,
                    "amount": amount_val,
                    "customer_name": customer_name,
                },
            )
            result["notifications_sent"] += 1
            ws_service._send_websocket_notification(
                user_obj.id,
                {
                    "id": notif.id,
                    "title": notif.title,
                    "message": notif.message,
                    "link": notif.link,
                    "payload": notif.payload,
                    "is_read": False,
                    "created_at": notif.created_at.isoformat(),
                },
            )
        except Exception as exc:
            logger.warning("Failed creating SANotification for user %s: %s", getattr(user_obj, "id", None), exc)

    try:
        legacy_actor = actor or next(iter(recipient_map.values()), None)
        if org_obj and legacy_actor:
            UserNotification.objects.create(
                Organization_Id=org_obj,
                Notification_Id="NOT" + str(v.ID(UserNotification, UserNotificationSerializer, "Notification_Id")),
                NotificationModule=spec["label"],
                Notificationname=title[:5000],
                NotificationMsg=plain_message[:50000],
                Created_By=legacy_actor,
                Updated_By=legacy_actor,
            )
    except Exception as exc:
        logger.warning("Failed creating UserNotification for request payment: %s", exc)

    mail_config = None
    for candidate in (
        actor,
        getattr(invoice, "Created_By", None),
        getattr(req_obj, "Created_By", None),
    ):
        if candidate and getattr(candidate, "id", None):
            try:
                mail_config = UserMailConfiguration.objects.filter(User_Id=candidate.id).first()
                if mail_config:
                    break
            except Exception:
                pass
    if not mail_config:
        try:
            mail_config = UserMailConfiguration.objects.first()
        except Exception:
            mail_config = None
    if not mail_config:
        return result

    safe_org = _html.escape(str(org_name))
    safe_cust = _html.escape(str(customer_name))
    safe_inv = _html.escape(str(inv_code))
    safe_req = _html.escape(str(req_code))
    safe_label = _html.escape(str(spec["label"]))
    safe_qty = _html.escape(str(qty_display))
    safe_ref = _html.escape(str(payment_ref or "—"))

    if customer_email:
        customer_html = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8" /></head>
<body style="margin:0;padding:0;background-color:#f4f3f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#1e293b;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="padding:28px 14px;">
    <tr><td align="center">
      <table role="presentation" width="580" cellspacing="0" cellpadding="0" border="0" style="max-width:580px;width:100%;background:#ffffff;border:1px solid #e6e3f2;border-collapse:collapse;">
        <tr><td bgcolor="#6222cc" style="background:#6222cc;padding:22px 28px;color:#ffffff;">
          <div style="font-size:17px;font-weight:800;">{safe_org}</div>
          <div style="font-size:11px;color:#e9d5ff;margin-top:3px;">{safe_label} Payment Receipt</div>
        </td></tr>
        <tr><td style="padding:26px 28px;font-size:13px;line-height:1.6;">
          <p style="margin:0 0 10px 0;font-weight:700;font-size:14.5px;color:#0f172a;">Dear {safe_cust},</p>
          <p style="margin:0 0 18px 0;color:#475569;">Thank you! We have received your payment for your {safe_label.lower()} request.</p>
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="border:1px solid #e2e8f0;border-collapse:collapse;font-size:12.5px;">
            <tr><td align="left" width="42%" style="padding:9px 14px;color:#64748b;border-bottom:1px solid #eef2f7;">Invoice</td><td align="right" width="58%" style="padding:9px 14px;font-weight:700;color:#0f172a;border-bottom:1px solid #eef2f7;">{safe_inv}</td></tr>
            <tr><td align="left" width="42%" style="padding:9px 14px;color:#64748b;border-bottom:1px solid #eef2f7;">Request Reference</td><td align="right" width="58%" style="padding:9px 14px;font-weight:700;color:#6222cc;border-bottom:1px solid #eef2f7;">{safe_req}</td></tr>
            <tr><td align="left" width="42%" style="padding:9px 14px;color:#64748b;border-bottom:1px solid #eef2f7;">Quantity</td><td align="right" width="58%" style="padding:9px 14px;font-weight:600;color:#0f172a;border-bottom:1px solid #eef2f7;">{safe_qty}</td></tr>
            <tr><td align="left" width="42%" style="padding:9px 14px;color:#64748b;border-bottom:1px solid #eef2f7;">Payment Reference</td><td align="right" width="58%" style="padding:9px 14px;font-weight:600;color:#0f172a;border-bottom:1px solid #eef2f7;">{safe_ref}</td></tr>
            <tr><td align="left" width="42%" bgcolor="#f0fdf4" style="background:#f0fdf4;padding:12px 14px;font-weight:800;color:#166534;">Amount Paid</td><td align="right" width="58%" bgcolor="#f0fdf4" style="background:#f0fdf4;padding:12px 14px;font-weight:800;font-size:15px;color:#15803d;">&#8377; {formatted_amount}</td></tr>
          </table>
          <p style="margin:20px 0 0 0;color:#475569;">Warm regards,<br/><strong style="color:#0f172a;">{safe_org}</strong></p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""
        try:
            resp = v.RazorSendMailWithAttachment(
                subject=f"Payment Received — {inv_code} ({req_code})",
                From=mail_config.MailId,
                To=customer_email,
                Body=customer_html,
                Host=mail_config.SMTPHost,
                Port=mail_config.SMTPPort,
                Password=mail_config.MailPassword,
                mail_username=mail_config.MailId,
            )
            result["customer_email_sent"] = bool(resp.get("success"))
        except Exception as exc:
            logger.warning("Customer request payment email failed: %s", exc)

    team_emails = set()
    if getattr(mail_config, "MailId", None):
        team_emails.add(str(mail_config.MailId).strip().lower())
    for user_obj in recipient_map.values():
        em = str(getattr(user_obj, "email", None) or "").strip().lower()
        if em and em != customer_email.lower():
            team_emails.add(em)

    team_html = (
        f"<p><strong>{safe_label} Payment Received</strong></p>"
        f"<p>{_html.escape(plain_message)}</p>"
        f"<p><strong>Customer:</strong> {safe_cust}<br/>"
        f"<strong>Invoice:</strong> {safe_inv}<br/>"
        f"<strong>Request Ref:</strong> {safe_req}<br/>"
        f"<strong>Quantity:</strong> {safe_qty}<br/>"
        f"<strong>Payment Ref:</strong> {safe_ref}<br/>"
        f"<strong>Amount Paid:</strong> &#8377; {formatted_amount}</p>"
    )
    for to_addr in team_emails:
        try:
            resp = v.RazorSendMailWithAttachment(
                subject=title,
                From=mail_config.MailId,
                To=to_addr,
                Body=team_html,
                Host=mail_config.SMTPHost,
                Port=mail_config.SMTPPort,
                Password=mail_config.MailPassword,
                mail_username=mail_config.MailId,
            )
            if resp.get("success"):
                result["team_email_sent"] = True
        except Exception as exc:
            logger.warning("Team request payment email failed for %s: %s", to_addr, exc)

    return result


def process_request_payment(
    request_type,
    req_obj,
    invoice,
    account,
    *,
    payment_id=None,
    amount=None,
    payment_link_id=None,
    signature="",
    actor=None,
    mark_applied=False,
):
    """Unified atomic post-payment handler for License, Storage, and Addon Subscription requests."""
    spec = REQUEST_SPECS[request_type]
    v = _get_views_helpers()
    subscription = getattr(req_obj, "Subscription_Id", None) or getattr(invoice, "Subscription_Id", None)
    total = float(getattr(invoice, "NetAmount", 0) or 0)
    resolved_actor = actor or getattr(invoice, "Updated_By", None) or getattr(invoice, "Created_By", None) or getattr(req_obj, "Created_By", None)
    duplicate = False

    with transaction.atomic():
        payment_obj = None
        if payment_id:
            existing = Payments.objects.filter(Transaction_No=payment_id, Is_Deleted=False).first()
            if existing:
                payment_obj = existing
                duplicate = True
            else:
                paid_amt = float(amount) if amount is not None else total
                payment_auto_id = "PAY" + str(v.ID(Payments, Paymentsserializer, "Payment_Id"))
                payment_obj = Payments.objects.create(
                    Organization_Id=invoice.Organization_Id,
                    Subscription_Id=subscription,
                    Invoice_Id=invoice,
                    Payment_Id=payment_auto_id,
                    Payment_Mode="RAZORPAY",
                    Payment_details=f"{spec['label']} payment via Razorpay",
                    Transaction_No=payment_id,
                    razorpay_order_id=payment_link_id,
                    razorpay_payment_id=payment_id,
                    razorpay_signature=signature or "",
                    Customer_Name=account.Organization_Name if account else "",
                    Customer_Id=account,
                    InvoiceFor=invoice.InvoiceFor or spec["invoice_for"],
                    InvoiceAmount=invoice.InvoiceAmount,
                    TaxAmount=invoice.TaxAmount,
                    NetAmount=invoice.NetAmount,
                    grossAmount=invoice.NetAmount,
                    paid_amount=paid_amt,
                    status="Paid",
                    Created_By=resolved_actor,
                    Updated_By=resolved_actor,
                )
        else:
            payment_obj = Payments.objects.filter(Invoice_Id=invoice, Is_Deleted=False).order_by("-id").first()

        paid_total = sum(
            float(p.paid_amount or 0)
            for p in Payments.objects.filter(Invoice_Id=invoice, Is_Deleted=False)
        )
        fully_paid = (
            (paid_total >= total and total > 0)
            or (total == 0 and str(invoice.Payment_Status or "").lower() == "paid")
            or (not payment_id and str(invoice.Payment_Status or "").lower() == "paid")
        )

        if duplicate and not mark_applied:
            return {
                "duplicate": True,
                "request_type": request_type,
                "request_id": req_obj.id,
                "payment_id": payment_id,
                "invoice_status": invoice.Payment_Status,
                "sync_status": getattr(req_obj, "sync_status", None),
                "tenant_sync": "SKIPPED",
                "user_request_sync": "SKIPPED",
                "notifications_sent": 0,
                "customer_email_sent": False,
                "team_email_sent": False,
            }

        if mark_applied and not fully_paid and not getattr(req_obj, "Paymentsflg", False):
            return {
                "duplicate": False,
                "not_paid": True,
                "request_type": request_type,
                "request_id": req_obj.id,
                "invoice_status": invoice.Payment_Status,
                "sync_status": getattr(req_obj, "sync_status", None),
                "tenant_sync": "SKIPPED",
                "user_request_sync": "SKIPPED",
                "notifications_sent": 0,
                "customer_email_sent": False,
                "team_email_sent": False,
            }

        if paid_total >= total and total > 0:
            invoice.Payment_Status = "Paid"
            invoice.save(update_fields=["Payment_Status"])
        elif not fully_paid:
            invoice.Payment_Status = "Unpaid"
            invoice.save(update_fields=["Payment_Status"])

        now = timezone.now()
        if fully_paid:
            _apply_request_to_subscription(request_type, req_obj, subscription)
            req_obj.Invoice_Id = invoice
            req_obj.Invoiceflg = True
            req_obj.Paymentsflg = True
            req_obj.sync_status = "Synced" if mark_applied else (req_obj.sync_status or "Paid")
            req_obj.Updated_Date = now
            fields = ["Invoice_Id", "Invoiceflg", "Paymentsflg", "sync_status", "Updated_Date"]
            if resolved_actor:
                req_obj.Updated_By = resolved_actor
                fields.append("Updated_By")
            req_obj.save(update_fields=fields)

    sync_res = {"tenant_sync": "SKIPPED", "user_request_sync": "SKIPPED"}
    notif_res = {"notifications_sent": 0, "customer_email_sent": False, "team_email_sent": False}
    if fully_paid:
        sync_res = _sync_user_side_for_request(request_type, req_obj, subscription, invoice=invoice)
        if not duplicate and payment_obj:
            notif_res = _notify_request_payment_received(
                request_type=request_type,
                req_obj=req_obj,
                account=account,
                subscription=subscription,
                invoice=invoice,
                payment_obj=payment_obj,
                actor=resolved_actor,
            )

    return {
        "duplicate": duplicate,
        "request_type": request_type,
        "request_id": req_obj.id,
        "payment_id": getattr(payment_obj, "Transaction_No", None),
        "payment_db_id": getattr(payment_obj, "id", None),
        "invoice_status": invoice.Payment_Status,
        "payments_flag": bool(getattr(req_obj, "Paymentsflg", False)),
        "sync_status": getattr(req_obj, "sync_status", None),
        "tenant_sync": sync_res["tenant_sync"],
        "user_request_sync": sync_res["user_request_sync"],
        "notifications_sent": notif_res["notifications_sent"],
        "customer_email_sent": notif_res["customer_email_sent"],
        "team_email_sent": notif_res["team_email_sent"],
    }


def handle_webhook_request_payment(
    *,
    request_type,
    request_id,
    invoice_id,
    account,
    payment_id,
    amount,
    payment_link_id,
    signature,
):
    """Entry point invoked by RazorpayWebhookCRM when notes contain request_type + request_id."""
    normalized = normalize_request_type(request_type)
    if not normalized:
        return JsonResponse({"error": "Invalid request_type"}, status=400)
    spec = REQUEST_SPECS[normalized]
    req_obj = spec["model"].objects.filter(id=request_id).first()
    invoice = Invoice.objects.filter(id=invoice_id, Is_Deleted=False).first()
    if not req_obj or not invoice:
        return JsonResponse({"error": "Invalid request or invoice data"}, status=400)

    result = process_request_payment(
        normalized,
        req_obj,
        invoice,
        account,
        payment_id=payment_id,
        amount=amount,
        payment_link_id=payment_link_id,
        signature=signature,
        mark_applied=False,
    )
    if result.get("duplicate"):
        return JsonResponse({"message": "Already recorded"}, status=200)
    return JsonResponse({
        "message": "Payment recorded successfully",
        **result,
    }, status=200)


class RequestRazorpayFeeMailAPI(APIView):
    """Send a Razorpay payment link email for Additionallicenserequest, Additionalstoragerequest, or Addsubscriptionrequest."""

    def post(self, request, *args, **kwargs):
        try:
            v = _get_views_helpers()
            request_type = normalize_request_type(request.data.get("request_type"))
            request_id = request.data.get("request_id")
            account_id = request.data.get("Account_Id")
            invoice_id = request.data.get("Invoice_Id")
            user_id = request.data.get("User_Id")
            subject = (request.data.get("subject") or "").strip()
            website_url = (request.data.get("website_url") or "").strip()
            custom_message = (request.data.get("message") or request.data.get("body") or "").strip()
            attachment = request.FILES.get("attachment")

            if not request_type or not request_id or not account_id or not invoice_id or not subject:
                return JsonResponse(
                    {"error": "request_type, request_id, Account_Id, Invoice_Id, and subject are required."},
                    status=400,
                )

            spec = REQUEST_SPECS[request_type]
            req_obj = spec["model"].objects.filter(id=int(str(request_id).strip())).first()
            if not req_obj:
                return JsonResponse({"error": f"{spec['label']} request not found."}, status=404)

            account = Account.objects.filter(id=int(str(account_id).strip()), Is_Deleted=False).first()
            if not account:
                return JsonResponse({"error": "Account not found."}, status=404)

            email = (account.Mail or "").strip()
            if not email:
                return JsonResponse({"error": "Customer account has no email address."}, status=400)

            invoice = Invoice.objects.filter(id=int(str(invoice_id).strip()), Customer_Id=account.id, Is_Deleted=False).first()
            if not invoice:
                return JsonResponse({"error": "Invoice not found for this customer."}, status=404)

            mail_config = UserMailConfiguration.objects.filter(User_Id=user_id).first()
            if not mail_config:
                return JsonResponse({"error": "Mail config not found."}, status=400)

            total = float(invoice.NetAmount or 0)
            client = razorpay.Client(auth=(v.RAZORPAY_KEY, v.RAZORPAY_SECRET))
            payment_link = None
            payment_link_id = None
            if total > 0:
                link = client.payment_link.create({
                    "amount": int(round(total * 100)),
                    "currency": "INR",
                    "description": f"{spec['label']} Invoice - {invoice.Invoice_Id}",
                    "customer": {
                        "name": account.Contact_Name or account.Organization_Name or "Customer",
                        "email": email,
                    },
                    "notify": {"email": False},
                    "notes": {
                        "invoice_id": str(invoice.id),
                        "account_id": str(account.id),
                        "request_type": request_type,
                        "request_id": str(req_obj.id),
                    },
                })
                payment_link = link.get("short_url")
                payment_link_id = link.get("id")

            subscription = getattr(req_obj, "Subscription_Id", None) or invoice.Subscription_Id
            subscription_name = getattr(subscription, "Subscription_Name", "Subscription") if subscription else "Subscription"
            qty = getattr(req_obj, spec["qty_field"], None)
            qty_display = f"{qty} {spec['qty_unit']}" if qty is not None else "—"
            request_code = getattr(req_obj, spec["code_field"], None) or f"REQ-{req_obj.id}"
            sender_name = mail_config.User_Id.first_name
            org_name = mail_config.Organization_Id.Organization_Name

            body_html = _build_request_email_html(
                org_name=org_name,
                sender_name=sender_name,
                account_name=account.Contact_Name or account.Organization_Name or "Customer",
                label=spec["label"],
                request_code=request_code,
                invoice_code=invoice.Invoice_Id,
                subscription_name=subscription_name,
                qty_display=qty_display,
                invoice_date=invoice.Invoice_Date.strftime("%d %B %Y") if invoice.Invoice_Date else "",
                formatted_total=f"{total:,.2f}",
                payment_link=payment_link,
                website_url=website_url,
                custom_message=custom_message,
            )

            email_resp = v.RazorSendMailWithAttachment(
                subject=subject,
                Body=body_html,
                From=mail_config.MailId,
                To=email,
                Host=mail_config.SMTPHost,
                Port=mail_config.SMTPPort,
                Password=mail_config.MailPassword,
                attachment_file=attachment,
                mail_username=mail_config.MailId,
            )

            if email_resp.get("success"):
                req_obj.Invoice_Id = invoice
                req_obj.Invoiceflg = True
                req_obj.Updated_Date = timezone.now()
                req_obj.save(update_fields=["Invoice_Id", "Invoiceflg", "Updated_Date"])
                return JsonResponse({
                    "sent": 1,
                    "success": [{
                        "account_id": account.id,
                        "invoice_id": invoice.id,
                        "request_type": request_type,
                        "request_id": req_obj.id,
                        "payment_link": payment_link,
                        "payment_link_id": payment_link_id,
                    }],
                    "failed": [],
                })

            return JsonResponse({
                "sent": 0,
                "success": [],
                "failed": [{
                    "account": account.Contact_Name or account.Organization_Name or "Customer",
                    "error": email_resp.get("message"),
                }],
            })
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class RequestPaymentUpdateAPI(APIView):
    """Unified post-payment Apply API for License, Storage, and Addon Subscription requests."""

    def post(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            request_type = normalize_request_type(data.get("request_type"))
            request_id = data.get("request_id") or data.get("id")
            invoice_id = data.get("invoice_id") or data.get("Invoice_Id")
            payment_id = data.get("payment_id") or data.get("razorpay_payment_id")
            payment_link_id = data.get("payment_link_id") or data.get("razorpay_order_id")
            signature = data.get("razorpay_signature") or ""
            amount = data.get("amount")
            mark_applied = bool(data.get("mark_applied", True))
            approved_by_id = data.get("approved_by") or data.get("user_id")

            if not request_type or not request_id:
                return JsonResponse(
                    {"status": False, "message": "request_type and request_id are required."},
                    status=400,
                )

            actor = None
            if approved_by_id and str(approved_by_id).isdigit():
                actor = UserAdmin.objects.filter(id=int(approved_by_id)).first()
            if not actor and getattr(request, "user", None) and getattr(request.user, "is_authenticated", False):
                actor = request.user

            spec = REQUEST_SPECS[request_type]
            req_obj = spec["model"].objects.filter(id=int(str(request_id).strip())).first()
            if not req_obj:
                return JsonResponse(
                    {"status": False, "message": f"{spec['label']} request not found."},
                    status=404,
                )

            invoice = None
            if invoice_id:
                invoice = Invoice.objects.filter(id=int(str(invoice_id).strip()), Is_Deleted=False).first()
            elif getattr(req_obj, "Invoice_Id_id", None):
                invoice = req_obj.Invoice_Id
            if not invoice:
                return JsonResponse(
                    {"status": False, "message": "Invoice not found for this request."},
                    status=404,
                )

            account = (
                getattr(req_obj, "Customer_Id", None)
                or (getattr(getattr(req_obj, "Subscription_Id", None), "Customer_Id", None))
                or invoice.Customer_Id
            )
            if not account:
                return JsonResponse(
                    {"status": False, "message": "Customer account not found."},
                    status=404,
                )

            result = process_request_payment(
                request_type,
                req_obj,
                invoice,
                account,
                payment_id=payment_id,
                amount=amount,
                payment_link_id=payment_link_id,
                signature=signature,
                actor=actor,
                mark_applied=mark_applied,
            )
            if result.get("not_paid"):
                return JsonResponse(
                    {
                        "status": False,
                        "message": "Invoice payment is not completed yet. Complete payment before applying this request.",
                        "data": result,
                    },
                    status=400,
                )

            return JsonResponse({
                "status": True,
                "message": "Request payment updated and synced successfully.",
                "data": result,
            }, status=200)
        except Exception as e:
            return JsonResponse({"status": False, "error": str(e)}, status=500)
