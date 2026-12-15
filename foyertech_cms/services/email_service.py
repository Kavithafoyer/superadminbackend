"""Isolated SMTP email service and Foyertech HTML notification templates."""

from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr
import html
import logging
import re
import smtplib
from typing import Any

from foyertech_cms.models import FoyertechEmailConfig, FoyertechEmailSettings
from foyertech_cms.services.crypto import decrypt_secret, is_encrypted_secret

logger = logging.getLogger(__name__)

SMTP_TIMEOUT_SECONDS = 10
FOYERTECH_SITE_URL = "https://foyertech.com"
FOYERTECH_CONTACT_EMAIL = "info@foyertech.com"

FOYERTECH_INTEREST_LABELS: dict[str, str] = {
    "custom-software": "Custom Software",
    "ai-automation": "AI & Automation",
    "pegatto-saas": "Pegatto SaaS Demo",
    "qintra-qa": "Software QA / Qintra",
    "general": "Partnership / General",
}

_FONT_STACK = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
)


def _clean_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _sanitize_header(value: Any) -> str:
    return re.sub(r"[\r\n]+", " ", str(value or "")).strip()


def escape_html(value: Any) -> str:
    """Escape HTML special characters including single and double quotes."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def format_interest_label(value: Any) -> str:
    """Map canonical Foyertech interest slugs to display labels, with raw fallback."""
    cleaned = _clean_str(value)
    if not cleaned:
        return "General"
    return FOYERTECH_INTEREST_LABELS.get(cleaned.lower(), cleaned)


def _resolve_smtp_password(config: FoyertechEmailConfig) -> str:
    raw = config.password_encrypted or ""
    if not raw:
        return ""
    if is_encrypted_secret(raw):
        return decrypt_secret(raw)
    return raw


def _get_active_smtp_config() -> FoyertechEmailConfig | None:
    return (
        FoyertechEmailConfig.objects.filter(is_active=True)
        .order_by("-is_default", "id")
        .first()
    )


def _extract_recipients(raw_recipients: Any) -> list[str]:
    if not isinstance(raw_recipients, list):
        return []
    emails: list[str] = []
    for entry in raw_recipients:
        addr = entry.get("email") if isinstance(entry, dict) else entry
        cleaned = _sanitize_header(addr)
        if cleaned:
            emails.append(cleaned)
    return emails


def send_smtp_message(
    config: FoyertechEmailConfig,
    to_emails: list[str],
    subject: str,
    body: str,
    *,
    is_html: bool = True,
    reply_to: str | None = None,
    smtp_module=smtplib,
) -> None:
    """Send an email directly via smtplib using an isolated FoyertechEmailConfig."""
    password = _resolve_smtp_password(config)
    from_email = _sanitize_header(config.from_email)
    from_name = _sanitize_header(config.from_name)
    sanitized_to = [_sanitize_header(addr) for addr in to_emails if _sanitize_header(addr)]
    if not sanitized_to:
        raise ValueError("At least one recipient email address is required.")

    msg = EmailMessage()
    msg["Subject"] = _sanitize_header(subject)
    msg["From"] = formataddr((from_name, from_email)) if from_name else from_email
    msg["To"] = ", ".join(sanitized_to)

    effective_reply_to = (
        _sanitize_header(reply_to)
        if reply_to is not None
        else _sanitize_header(config.reply_to)
    )
    if effective_reply_to:
        msg["Reply-To"] = effective_reply_to

    if is_html:
        msg.set_content(body, subtype="html")
    else:
        msg.set_content(body)

    smtp_cls = smtp_module.SMTP_SSL if config.secure else smtp_module.SMTP
    with smtp_cls(config.host, config.port, timeout=SMTP_TIMEOUT_SECONDS) as server:
        if not config.secure and config.port == 587:
            server.ehlo()
            server.starttls()
            server.ehlo()
        if config.user:
            server.login(config.user, password)
        server.send_message(msg)


def _render_email_shell(
    title: str,
    badge_text: str,
    content_html: str,
    footer_note: str,
) -> str:
    """Wrap body HTML in the branded Foyertech dark-navy/crimson email shell."""
    current_year = datetime.now(timezone.utc).year
    return (
        f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{escape_html(title)}</title>
</head>
<body style="margin: 0; padding: 24px 12px; background-color: #f1f5f9; font-family: {_FONT_STACK}; color: #0f172a; line-height: 1.55;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width: 620px; margin: 0 auto; background-color: #ffffff; border-radius: 12px; overflow: hidden; border: 1px solid #e2e8f0;">
    <tr>
      <td style="background-color: #0f172a; padding: 22px 24px; border-bottom: 3px solid #e11d48;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
          <tr>
            <td style="vertical-align: middle;">
              <span style="font-size: 18px; font-weight: 800; letter-spacing: 0.4px; color: #ffffff;">
                FOYERTECH <span style="color: #e11d48;">&bull;</span> SYSTEMS
              </span>
            </td>
            <td style="vertical-align: middle; text-align: right;">
              <span style="display: inline-block; background-color: #e11d48; color: #ffffff; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px; padding: 4px 10px; border-radius: 9999px;">
                {escape_html(badge_text)}
              </span>
            </td>
          </tr>
        </table>
      </td>
    </tr>
    <tr>
      <td style="padding: 26px 24px;">
        <h1 style="margin: 0 0 16px 0; font-size: 20px; font-weight: 700; color: #0f172a; line-height: 1.3;">
          {escape_html(title)}
        </h1>
        {content_html}
      </td>
    </tr>
    <tr>
      <td style="background-color: #0f172a; padding: 18px 24px; text-align: center; font-size: 12px; color: #cbd5e1; line-height: 1.5;">
        <p style="margin: 0 0 6px 0;">{footer_note}</p>
        <p style="margin: 0; color: #94a3b8;">
          &copy; {current_year} Foyertech &middot;
          <a href="{FOYERTECH_SITE_URL}" style="color: #fda4af; text-decoration: none;">{FOYERTECH_SITE_URL}</a>
          &middot;
          <a href="mailto:{FOYERTECH_CONTACT_EMAIL}" style="color: #fda4af; text-decoration: none;">{FOYERTECH_CONTACT_EMAIL}</a>
        </p>
      </td>
    </tr>
  </table>
</body>
</html>"""
    ).strip()


def _render_key_value_table(rows: list[tuple[str, str]]) -> str:
    """Render a two-column key/value summary table with escaped cells."""
    row_html: list[str] = []
    for label, value_html in rows:
        row_html.append(
            "<tr>"
            '<td style="padding: 10px 14px; font-size: 11px; font-weight: 700; '
            "text-transform: uppercase; letter-spacing: 0.05em; color: #64748b; "
            'width: 34%; vertical-align: top; border-bottom: 1px solid #f1f5f9;">'
            f"{escape_html(label)}</td>"
            '<td style="padding: 10px 14px; font-size: 14px; color: #0f172a; '
            'vertical-align: top; border-bottom: 1px solid #f1f5f9; word-break: break-word;">'
            f"{value_html}</td></tr>"
        )
    return (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="border-collapse: collapse; margin-top: 12px; background-color: #ffffff; '
        'border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden;">'
        f'{"".join(row_html)}</table>'
    )


def _render_message_box(message: str) -> str:
    if not message:
        return ""
    return (
        '<div style="margin-top: 20px;">'
        '<div style="font-size: 12px; font-weight: 700; text-transform: uppercase; '
        'letter-spacing: 0.05em; color: #475569; margin-bottom: 8px;">Project Details / Message</div>'
        '<div style="background-color: #f8fafc; border-left: 4px solid #e11d48; '
        "padding: 14px 16px; border-radius: 0 8px 8px 0; font-size: 14px; "
        f'color: #0f172a; line-height: 1.6; white-space: pre-wrap;">{escape_html(message)}</div>'
        "</div>"
    )


def _build_admin_notification_email(data: dict[str, Any]) -> tuple[str, str]:
    full_name = _clean_str(data.get("fullName")) or "Website Visitor"
    company_name = _clean_str(data.get("companyName")) or "Not provided"
    email = _clean_str(data.get("email"))
    phone = _clean_str(data.get("phone"))
    interest_label = format_interest_label(data.get("interest"))
    timeline = _clean_str(data.get("timeline"))
    page_url = _clean_str(data.get("pageUrl"))
    crm_lead_id = _clean_str(data.get("crmLeadId"))
    message = _clean_str(data.get("message"))

    rows: list[tuple[str, str]] = [
        ("Full Name", f"<strong>{escape_html(full_name)}</strong>"),
        ("Company", f"<strong>{escape_html(company_name)}</strong>"),
        (
            "Email",
            f'<a href="mailto:{escape_html(email)}" style="color: #e11d48; text-decoration: none;">{escape_html(email)}</a>',
        ),
        ("Phone", escape_html(phone)),
        (
            "Area of Interest",
            '<span style="display: inline-block; background-color: #fff1f2; color: #be123c; '
            "border: 1px solid #fecdd3; font-weight: 600; padding: 2px 10px; "
            f'border-radius: 6px; font-size: 13px;">{escape_html(interest_label)}</span>',
        ),
    ]
    if timeline:
        rows.append(("Timeline", escape_html(timeline)))
    if page_url:
        rows.append(
            (
                "Page URL",
                f'<span style="font-family: monospace; font-size: 13px; color: #475569;">{escape_html(page_url)}</span>',
            )
        )
    if crm_lead_id:
        rows.append(("CRM Lead ID", f"<strong>{escape_html(crm_lead_id)}</strong>"))

    content_html = (
        '<p style="margin: 0 0 16px 0; font-size: 14px; color: #475569;">'
        f'New contact inquiry from <strong style="color: #0f172a;">{escape_html(full_name)}</strong> '
        f'at <strong style="color: #0f172a;">{escape_html(company_name)}</strong>.</p>'
        f"{_render_key_value_table(rows)}"
        f"{_render_message_box(message)}"
    )
    subject = f"[New Lead] {interest_label} - {company_name} ({full_name})"
    html_body = _render_email_shell(
        f"Inbound Contact Lead: {company_name}",
        "CONTACT LEAD",
        content_html,
        "Automated lead notification dispatched by Foyertech CMS.",
    )
    return subject, html_body


def _build_visitor_confirmation_email(data: dict[str, Any]) -> tuple[str, str]:
    full_name = _clean_str(data.get("fullName")) or "there"
    company_name = _clean_str(data.get("companyName"))
    interest_label = format_interest_label(data.get("interest"))
    timeline = _clean_str(data.get("timeline"))
    message = _clean_str(data.get("message"))

    rows: list[tuple[str, str]] = [
        ("Area of Interest", escape_html(interest_label)),
    ]
    if company_name:
        rows.append(("Company", escape_html(company_name)))
    if timeline:
        rows.append(("Timeline", escape_html(timeline)))

    content_html = (
        f'<p style="margin: 0 0 12px 0; font-size: 15px; color: #0f172a;">'
        f"Hi <strong>{escape_html(full_name)}</strong>,</p>"
        '<p style="margin: 0 0 16px 0; font-size: 14px; color: #475569;">'
        "Thank you for reaching out to <strong style=\"color: #0f172a;\">Foyertech</strong>. "
        "We have received your inquiry and a member of our team will get back to you within "
        "one business day.</p>"
        f"{_render_key_value_table(rows)}"
        f"{_render_message_box(message)}"
        '<div style="margin-top: 22px; padding: 14px 16px; background-color: #f8fafc; '
        'border: 1px solid #e2e8f0; border-radius: 8px; font-size: 13px; color: #475569;">'
        "Need to share additional context? Simply reply to this email or write to us at "
        f'<a href="mailto:{FOYERTECH_CONTACT_EMAIL}" style="color: #e11d48; font-weight: 600; text-decoration: none;">{FOYERTECH_CONTACT_EMAIL}</a>. '
        f'Learn more at <a href="{FOYERTECH_SITE_URL}" style="color: #e11d48; font-weight: 600; text-decoration: none;">{FOYERTECH_SITE_URL}</a>.'
        "</div>"
    )
    subject = "Thank You for Contacting Foyertech"
    html_body = _render_email_shell(
        "We Received Your Inquiry",
        "CONFIRMATION",
        content_html,
        "You are receiving this confirmation because you submitted a contact request on Foyertech.",
    )
    return subject, html_body


def _skip_result(reason: str) -> dict[str, Any]:
    return {"success": True, "skipped": True, "reason": reason, "error": None}


def _error_result(error: str) -> dict[str, Any]:
    return {"success": False, "skipped": False, "reason": None, "error": error}


def send_contact_admin_notification(data: dict[str, Any]) -> dict[str, Any]:
    """Send contact-form alert to configured admin recipients without raising."""
    try:
        payload = data or {}
        settings_obj = FoyertechEmailSettings.get_solo()
        if not settings_obj.enabled:
            return _skip_result("Email notifications are disabled globally.")
        if not settings_obj.notify_contact:
            return _skip_result("Contact admin notifications are disabled in settings.")

        recipients = _extract_recipients(settings_obj.recipient_emails)
        if not recipients:
            return _skip_result("No recipient email addresses configured.")

        config = _get_active_smtp_config()
        if config is None:
            return _error_result("No active FoyertechEmailConfig SMTP configuration found.")

        subject, html_body = _build_admin_notification_email(payload)
        visitor_email = _sanitize_header(payload.get("email")) or None
        send_smtp_message(
            config,
            recipients,
            subject,
            html_body,
            is_html=True,
            reply_to=visitor_email,
        )
        return {"success": True, "skipped": False, "reason": None, "error": None}
    except Exception as exc:
        logger.warning("send_contact_admin_notification failed: %s", exc)
        return _error_result(str(exc))


def send_contact_visitor_confirmation(data: dict[str, Any]) -> dict[str, Any]:
    """Send contact-form confirmation email to the visitor without raising."""
    try:
        payload = data or {}
        settings_obj = FoyertechEmailSettings.get_solo()
        if not settings_obj.enabled:
            return _skip_result("Email notifications are disabled globally.")
        if not settings_obj.send_visitor_confirmation:
            return _skip_result("Visitor confirmation emails are disabled in settings.")

        visitor_email = _sanitize_header(payload.get("email"))
        if not visitor_email:
            return _error_result("Visitor email address is required.")

        config = _get_active_smtp_config()
        if config is None:
            return _error_result("No active FoyertechEmailConfig SMTP configuration found.")

        support_reply_to = _sanitize_header(config.reply_to) or _sanitize_header(
            config.from_email
        )
        subject, html_body = _build_visitor_confirmation_email(payload)
        send_smtp_message(
            config,
            [visitor_email],
            subject,
            html_body,
            is_html=True,
            reply_to=support_reply_to,
        )
        return {"success": True, "skipped": False, "reason": None, "error": None}
    except Exception as exc:
        logger.warning("send_contact_visitor_confirmation failed: %s", exc)
        return _error_result(str(exc))
