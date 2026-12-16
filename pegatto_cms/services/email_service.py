"""Isolated SMTP email notification engine and Pegatto HTML templates."""

from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr
import html
import logging
import os
import re
import smtplib
from typing import Any

from pegatto_cms.models import PegattoEmailConfig, PegattoEmailSettings
from pegatto_cms.services.crypto import decrypt_secret, is_encrypted_secret

logger = logging.getLogger(__name__)

DEFAULT_SITE_URL = "https://pegatto.in"
SMTP_TIMEOUT_SECONDS = 10

CHANNEL_FIELD_MAP: dict[str, str] = {
    "contact": "notify_contact",
    "product_enquiry": "notify_product_enquiry",
    "assessment": "notify_assessment_submission",
    "assessment_demo": "notify_assessment_demo",
    "newsletter": "notify_newsletter",
    "comment": "notify_comments",
    "partner_registration": "notify_contact",
}

BADGE_STYLES: dict[str, dict[str, str]] = {
    "blue": {"bg": "#0e274a", "text": "#38bdf8", "border": "#158bff"},
    "green": {"bg": "#064e3b", "text": "#34d399", "border": "#10b981"},
    "red": {"bg": "#450a0a", "text": "#f87171", "border": "#ef4444"},
    "amber": {"bg": "#451a03", "text": "#fbbf24", "border": "#f59e0b"},
}

PRODUCT_LABELS: dict[str, str] = {
    "education": "Pegatto Education",
    "it": "Pegatto IT",
    "retail": "Pegatto Retail",
    "real-estate": "Pegatto Real Estate",
    "people": "Pegatto People (HR)",
}

_FONT_STACK = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
)


def _clean_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _pick(data: dict[str, Any], *keys: str, default: Any = "") -> Any:
    for key in keys:
        if key in data and data[key] is not None:
            return data[key]
    return default


def _pick_str(data: dict[str, Any], *keys: str, default: str = "") -> str:
    for key in keys:
        val = _clean_str(data.get(key))
        if val:
            return val
    return default


def _sanitize_header(value: Any) -> str:
    return re.sub(r"[\r\n]+", " ", str(value or "")).strip()


def escape_html(value: Any) -> str:
    """Escape HTML special characters including single and double quotes."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def format_product_label(key: str | None) -> str:
    """Convert an internal product key into its human-readable Pegatto label."""
    cleaned = _clean_str(key)
    if not cleaned:
        return "General"
    mapped = PRODUCT_LABELS.get(cleaned.lower())
    if mapped:
        return mapped
    return cleaned[:1].upper() + cleaned[1:]


def _get_admin_base_url() -> str:
    raw = (
        (os.getenv("PEGATTO_SUPERADMIN_UI_URL") or "").strip()
        or (os.getenv("PEGATTO_SITE_URL") or "").strip()
        or DEFAULT_SITE_URL
    )
    return raw.rstrip("/")


def _get_site_base_url() -> str:
    raw = (os.getenv("PEGATTO_SITE_URL") or "").strip() or DEFAULT_SITE_URL
    return raw.rstrip("/")


def _get_active_smtp_config() -> PegattoEmailConfig | None:
    return (
        PegattoEmailConfig.objects.filter(is_active=True)
        .order_by("-is_default", "id")
        .first()
    )


def _resolve_smtp_password(config: PegattoEmailConfig) -> str:
    raw = config.password_encrypted or ""
    if not raw:
        return ""
    if is_encrypted_secret(raw):
        return decrypt_secret(raw)
    return raw


def _send_smtp_message(
    config: PegattoEmailConfig,
    to_emails: list[str],
    subject: str,
    body: str,
    *,
    is_html: bool = True,
) -> None:
    password = _resolve_smtp_password(config)
    from_email = _sanitize_header(config.from_email or "notifications@pegatto.in")
    from_name = _sanitize_header(config.from_name)

    msg = EmailMessage()
    msg["Subject"] = _sanitize_header(subject)
    msg["From"] = formataddr((from_name, from_email)) if from_name else from_email
    msg["To"] = ", ".join(_sanitize_header(addr) for addr in to_emails)
    if config.reply_to:
        msg["Reply-To"] = _sanitize_header(config.reply_to)

    if is_html:
        msg.set_content(body, subtype="html")
    else:
        msg.set_content(body)

    smtp_cls = smtplib.SMTP_SSL if config.secure else smtplib.SMTP
    with smtp_cls(config.host, config.port, timeout=SMTP_TIMEOUT_SECONDS) as server:
        if not config.secure:
            server.ehlo()
            server.starttls()
            server.ehlo()
        if config.user:
            server.login(config.user, password)
        server.send_message(msg)


def render_email_shell(
    title: str,
    badge_text: str,
    badge_color: str = "blue",
    content_html: str = "",
) -> str:
    """Wrap notification HTML in the branded Pegatto dark-header/light-card shell."""
    current_year = datetime.now(timezone.utc).year
    badge_style = BADGE_STYLES.get(badge_color, BADGE_STYLES["blue"])

    return (
        f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{escape_html(title)}</title>
</head>
<body style="margin: 0; padding: 24px 0; background-color: #f8fafc; font-family: {_FONT_STACK}; color: #0f172a; line-height: 1.5;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width: 620px; margin: 0 auto; background-color: #ffffff; border-radius: 12px; overflow: hidden; border: 1px solid #e2e8f0; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);">
    <tr>
      <td style="background-color: #0b101e; padding: 22px 24px; border-bottom: 2px solid #158bff;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
          <tr>
            <td style="vertical-align: middle;">
              <span style="font-size: 18px; font-weight: 800; letter-spacing: -0.2px; color: #ffffff;">
                PEGATTO <span style="color: #158bff;">•</span> NOTIFICATIONS
              </span>
            </td>
            <td style="vertical-align: middle; text-align: right;">
              <span style="display: inline-block; background-color: {badge_style['bg']}; color: {badge_style['text']}; border: 1px solid {badge_style['border']}; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; padding: 4px 10px; border-radius: 9999px;">
                {escape_html(badge_text)}
              </span>
            </td>
          </tr>
        </table>
      </td>
    </tr>
    <tr>
      <td style="padding: 24px;">
        <h2 style="margin: 0 0 16px 0; font-size: 18px; font-weight: 700; color: #0f172a; line-height: 1.3;">
          {escape_html(title)}
        </h2>
        {content_html}
      </td>
    </tr>
    <tr>
      <td style="background-color: #f8fafc; padding: 18px 24px; border-top: 1px solid #e2e8f0; text-align: center; font-size: 12px; color: #64748b; line-height: 1.5;">
        <p style="margin: 0 0 4px 0;">This is an automated operational alert dispatched by Pegatto Systems.</p>
        <p style="margin: 0;">&copy; {current_year} Pegatto. All rights reserved.</p>
      </td>
    </tr>
  </table>
</body>
</html>"""
    ).strip()


def render_key_value_card(rows: list[dict[str, str]]) -> str:
    """Render an email-safe two-column key/value metadata card."""
    row_parts: list[str] = []
    for row in rows:
        label = escape_html(row.get("label", ""))
        value_html = (
            row.get("value_html")
            if "value_html" in row
            else row.get("valueHtml", "")
        )
        row_parts.append(
            f"""
    <tr>
      <td style="padding: 10px 14px; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: #64748b; width: 32%; vertical-align: top; border-bottom: 1px solid #f1f5f9;">
        {label}
      </td>
      <td style="padding: 10px 14px; font-size: 14px; color: #0f172a; vertical-align: top; border-bottom: 1px solid #f1f5f9; word-break: break-word;">
        {value_html}
      </td>
    </tr>"""
        )

    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'style="border-collapse: collapse; margin-top: 12px; background-color: #ffffff; '
        f'border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden;">'
        f'{"".join(row_parts)}</table>'
    )


def render_action_button(
    label: str,
    url: str,
    variant: str = "primary",
) -> str:
    """Render an inline-styled email CTA button with safe URL/label escaping."""
    if variant == "primary":
        style = (
            f"display: inline-block; background-color: #158bff; color: #ffffff; "
            f"padding: 10px 20px; font-size: 14px; font-weight: 600; "
            f"text-decoration: none; border-radius: 6px; font-family: {_FONT_STACK};"
        )
    else:
        style = (
            f"display: inline-block; background-color: #ffffff; color: #0f172a; "
            f"border: 1px solid #e2e8f0; padding: 10px 20px; font-size: 14px; "
            f"font-weight: 600; text-decoration: none; border-radius: 6px; "
            f"font-family: {_FONT_STACK};"
        )

    is_web_link = bool(re.match(r"^https?://", url or "", re.IGNORECASE))
    target_attr = ' target="_blank" rel="noopener noreferrer"' if is_web_link else ""
    return f'<a href="{escape_html(url)}" style="{style}"{target_attr}>{escape_html(label)}</a>'


def _render_action_buttons(buttons: list[str]) -> str:
    if not buttons:
        return ""
    cells = []
    for idx, btn in enumerate(buttons):
        pad = "padding-right: 12px; " if idx < len(buttons) - 1 else ""
        cells.append(f'<td style="{pad}vertical-align: middle;">{btn}</td>')
    return (
        '<table role="presentation" cellpadding="0" cellspacing="0" '
        'style="margin-top: 24px; border-collapse: collapse;">'
        f'<tr>{"".join(cells)}</tr></table>'
    )


def _format_phone_row(
    phone: str,
    country_code: str,
    *,
    label: str = "Phone",
    bold: bool = False,
) -> dict[str, str] | None:
    if not phone:
        return None
    full_phone = f"{country_code} {phone}" if country_code else phone
    raw_tel = re.sub(r"\s+", "", f"{country_code}{phone}")
    weight = " font-weight: bold;" if bold else ""
    return {
        "label": label,
        "value_html": (
            f'<a href="tel:{escape_html(raw_tel)}" '
            f'style="color: #158bff; text-decoration: none;{weight}">'
            f"{escape_html(full_phone)}</a>"
        ),
    }


def _mailto_html(email: str, color: str = "#158bff", extra_style: str = "") -> str:
    return (
        f'<a href="mailto:{escape_html(email)}" '
        f'style="color: {color}; text-decoration: none;{extra_style}">'
        f"{escape_html(email)}</a>"
    )


def _product_pill_html(label: str) -> str:
    return (
        '<span style="display: inline-block; background-color: #eff6ff; color: #1d4ed8; '
        "border: 1px solid #bfdbfe; font-weight: 600; padding: 3px 10px; "
        f'border-radius: 6px; font-size: 13px;">{escape_html(label)}</span>'
    )


def _band_pill_style(band: str) -> str:
    if band == "WELL CONNECTED":
        return "background-color: #dcfce7; color: #166534; border: 1px solid #86efac;"
    if band == "PARTLY CONNECTED":
        return "background-color: #fef3c7; color: #92400e; border: 1px solid #fde68a;"
    return "background-color: #fee2e2; color: #991b1b; border: 1px solid #fca5a5;"


def _render_diagnostic_list(
    items: Any,
    heading: str,
    *,
    bg_color: str,
    border_color: str,
    heading_color: str,
    text_color: str,
    margin_top: str = "18px",
) -> str:
    if not isinstance(items, list) or not items:
        return ""

    list_items: list[str] = []
    for item in items:
        if isinstance(item, str):
            list_items.append(f'<li style="margin-bottom: 6px;">{escape_html(item)}</li>')
            continue
        if isinstance(item, dict):
            question = _clean_str(
                item.get("questionText") or item.get("question_text") or item.get("question")
            )
            diagnosis = _clean_str(item.get("diagnosis"))
            if question and diagnosis:
                body = f"<strong>{escape_html(question)}</strong>: {escape_html(diagnosis)}"
            elif question:
                body = f"<strong>{escape_html(question)}</strong>"
            else:
                body = escape_html(diagnosis)
            list_items.append(f'<li style="margin-bottom: 6px;">{body}</li>')

    if not list_items:
        return ""

    return (
        f'<div style="margin-top: {margin_top}; padding: 14px 16px; '
        f"background-color: {bg_color}; border: 1px solid {border_color}; "
        f'border-radius: 8px;">'
        f'<div style="font-size: 13px; font-weight: 700; color: {heading_color}; '
        f'margin-bottom: 8px;">{escape_html(heading)}</div>'
        f'<ul style="margin: 0; padding-left: 20px; font-size: 13px; color: {text_color}; '
        f'line-height: 1.6;">{"".join(list_items)}</ul></div>'
    )


def _render_inquiry_message_box(
    message: str, heading: str = "Inquiry Message:"
) -> str:
    if not message:
        return ""
    return (
        '<div style="margin-top: 20px;">'
        '<div style="font-size: 12px; font-weight: 700; text-transform: uppercase; '
        f'letter-spacing: 0.05em; color: #475569; margin-bottom: 8px;">{escape_html(heading)}</div>'
        '<div style="background-color: #f0f7ff; border-left: 4px solid #158bff; '
        "padding: 14px 16px; border-radius: 0 8px 8px 0; font-size: 14px; "
        f'color: #1e293b; line-height: 1.6; white-space: pre-wrap;">{escape_html(message)}</div>'
        "</div>"
    )


def _resolve_assessment_band(score: Any, explicit_band: str) -> str:
    if explicit_band:
        return explicit_band
    try:
        numeric_score = int(float(score))
    except (TypeError, ValueError):
        numeric_score = 0
    if numeric_score >= 8:
        return "WELL CONNECTED"
    if numeric_score >= 4:
        return "PARTLY CONNECTED"
    return "MOSTLY MANUAL"


def _build_contact_or_enquiry_email(
    event_type: str, data: dict[str, Any], admin_base: str
) -> tuple[str, str]:
    raw_company = _pick_str(data, "company", "companyName", "company_name")
    company = raw_company or "Unknown Company"
    raw_name = _pick_str(data, "name", "fullName", "full_name")
    name = raw_name or "Anonymous"
    email = _pick_str(data, "email")
    phone = _pick_str(data, "phone")
    country_code = _pick_str(data, "country_code", "countryCode")
    team_size = _pick_str(data, "team_size", "teamSize")
    topic = _pick_str(data, "topic")
    product = _pick_str(data, "product", "productKey", "product_key")
    page_url = _pick_str(data, "page_url", "pageUrl")
    message = _pick_str(data, "message")
    prod_label = format_product_label(product)

    is_enquiry = event_type == "product_enquiry"
    rows: list[dict[str, str]] = []
    if is_enquiry:
        rows.append({"label": "Target Product", "value_html": _product_pill_html(prod_label)})

    rows.extend(
        [
            {"label": "Sender Name", "value_html": f"<strong>{escape_html(name)}</strong>"},
            {"label": "Company", "value_html": f"<strong>{escape_html(company)}</strong>"},
            {"label": "Email", "value_html": _mailto_html(email)},
        ]
    )
    phone_row = _format_phone_row(phone, country_code)
    if phone_row:
        rows.append(phone_row)
    if team_size:
        rows.append({"label": "Team Size", "value_html": escape_html(team_size)})
    if topic:
        rows.append({"label": "Topic", "value_html": escape_html(topic)})
    if not is_enquiry and product:
        rows.append({"label": "Product", "value_html": _product_pill_html(prod_label)})
    if page_url:
        rows.append(
            {
                "label": "Page URL",
                "value_html": f'<span style="font-family: monospace; font-size: 13px; color: #475569;">{escape_html(page_url)}</span>',
            }
        )

    company_clause = (
        f' at <strong style="color: #0f172a;">{escape_html(raw_company)}</strong>'
        if raw_company
        else ""
    )
    if is_enquiry:
        subject = f"[Product Enquiry] {prod_label} - {company} ({name})"
        badge = "PRODUCT ENQUIRY"
        shell_title = f"Product Enquiry: {prod_label}"
        intro = (
            f'Product enquiry for <strong style="color: #0f172a;">{escape_html(prod_label)}</strong> '
            f'from <strong style="color: #0f172a;">{escape_html(name)}</strong>{company_clause}'
        )
    else:
        subject = f"[New Lead] Contact Form Inquiry - {company} ({name})"
        badge = "CONTACT LEAD"
        shell_title = f"Inbound Lead: {company}"
        intro = (
            f'Inquiry from <strong style="color: #0f172a;">{escape_html(name)}</strong>'
            f"{company_clause} via website contact form"
        )

    reply_label = f"Reply to {raw_name}" if raw_name else "Reply to Lead"
    buttons = _render_action_buttons(
        [
            render_action_button(reply_label, f"mailto:{email}", "primary"),
            render_action_button("View in CRM", f"{admin_base}/leads", "secondary"),
        ]
    )
    content_html = (
        '<div style="margin-bottom: 20px;">'
        '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
        'letter-spacing: 0.08em; color: #158bff; margin-bottom: 4px;">New Inbound Inquiry</div>'
        f'<p style="margin: 0; font-size: 14px; color: #64748b;">{intro}</p>'
        "</div>"
        f"{render_key_value_card(rows)}"
        f"{_render_inquiry_message_box(message)}"
        f"{buttons}"
    )
    return subject, render_email_shell(shell_title, badge, "blue", content_html)


def _build_assessment_email(
    event_type: str, data: dict[str, Any], admin_base: str
) -> tuple[str, str]:
    is_demo = event_type == "assessment_demo"
    company_name = _pick_str(
        data, "companyName", "company_name", "submitter_company", "company", default="Unknown Company"
    )
    raw_name = _pick_str(data, "name", "fullName", "full_name", "submitter_name")
    email = _pick_str(data, "email", "submitter_email")
    phone = _pick_str(data, "phone", "submitter_phone")
    country_code = _pick_str(data, "countryCode", "country_code")
    product_key = _pick_str(data, "productKey", "product_key", "product")
    page_url = _pick_str(data, "pageUrl", "page_url")
    score = _pick(data, "score", default=0)
    max_score = _pick(data, "maxScore", "max_score", default=10) or 10
    band = _resolve_assessment_band(score, _pick_str(data, "band"))
    gap_findings = _pick(data, "gapFindings", "gap_findings", default=[])
    strengths = _pick(data, "strengths", default=[])

    prod_label = format_product_label(product_key)
    score_display = f"{score}/{max_score}"
    band_style = _band_pill_style(band)
    score_badge_html = (
        '<span style="display: inline-block; background-color: #0b101e; color: #ffffff; '
        "border: 1px solid #158bff; font-weight: 800; font-size: 14px; padding: 4px 12px; "
        f'border-radius: 6px;">{escape_html(score_display)}</span>'
    )
    band_pill_html = (
        '<span style="display: inline-block; font-weight: 700; font-size: 12px; '
        f'padding: 4px 10px; border-radius: 6px; {band_style}">{escape_html(band)}</span>'
    )

    rows: list[dict[str, str]] = [
        {"label": "Company", "value_html": f"<strong>{escape_html(company_name)}</strong>"},
        {
            "label": "Contact Name" if is_demo else "Lead Name",
            "value_html": (
                f"<strong>{escape_html(raw_name or 'Anonymous')}</strong>"
                if is_demo
                else escape_html(raw_name or "Anonymous")
            ),
        },
        {"label": "Email", "value_html": _mailto_html(email)},
    ]
    phone_row = _format_phone_row(phone, country_code, bold=is_demo)
    if phone_row:
        rows.append(phone_row)

    rows.extend(
        [
            {
                "label": "Target Product" if is_demo else "Industry Module",
                "value_html": _product_pill_html(prod_label),
            },
            {"label": "Maturity Score", "value_html": score_badge_html},
            {
                "label": "Maturity Band" if is_demo else "Operational Band",
                "value_html": band_pill_html,
            },
        ]
    )
    if page_url:
        rows.append(
            {
                "label": "Page URL",
                "value_html": f'<span style="font-family: monospace; font-size: 13px; color: #475569;">{escape_html(page_url)}</span>',
            }
        )

    if is_demo:
        header_block = (
            '<div style="margin-bottom: 20px; padding: 16px; background-color: #fef2f2; '
            'border: 2px solid #ef4444; border-radius: 8px;">'
            '<div style="font-size: 13px; font-weight: 800; color: #991b1b; text-transform: uppercase; '
            'letter-spacing: 0.05em; margin-bottom: 6px;">'
            '<span style="display: inline-block; background-color: #ef4444; color: #ffffff; '
            'font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 4px; '
            'margin-right: 6px; vertical-align: middle;">URGENT</span>'
            "🔥 HOT DEMO REQUEST"
            "</div>"
            '<p style="margin: 0; font-size: 13px; color: #7f1d1d; line-height: 1.5;">'
            "Prospect reviewed diagnostic assessment results and requested an immediate follow-up product demonstration."
            "</p></div>"
        )
        strengths_block = ""
        name_part = f" ({raw_name})" if raw_name else ""
        subject = f"🔥 [Hot Demo Request] Assessment Follow-up - {company_name}{name_part}"
        shell_title = f"🔥 Hot Demo Request: {company_name}"
        badge = "HOT DEMO REQUEST"
        badge_color = "red"
    else:
        header_block = (
            '<div style="margin-bottom: 20px;">'
            '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
            'letter-spacing: 0.08em; color: #158bff; margin-bottom: 4px;">'
            "Assessment Diagnostic Completed</div>"
            '<p style="margin: 0; font-size: 14px; color: #64748b;">'
            f'Diagnostic completed for <strong style="color: #0f172a;">{escape_html(company_name)}</strong> '
            f'(<strong style="color: #0f172a;">{escape_html(prod_label)}</strong>)</p></div>'
        )
        strengths_block = _render_diagnostic_list(
            strengths,
            "Current Strengths:",
            bg_color="#f0fdf4",
            border_color="#bbf7d0",
            heading_color="#166534",
            text_color="#14532d",
            margin_top="14px",
        )
        subject = f"[Assessment Lead] {prod_label} ({score_display} - {band}) - {company_name}"
        shell_title = f"Assessment Completed: {company_name}"
        badge = "ASSESSMENT LEAD"
        badge_color = "blue"

    gaps_block = _render_diagnostic_list(
        gap_findings,
        "Identified Operational Gaps:",
        bg_color="#fff1f2",
        border_color="#fecdd3",
        heading_color="#9f1239",
        text_color="#881337",
        margin_top="18px",
    )
    reply_label = f"Reply to {raw_name}" if raw_name else "Reply to Lead"
    buttons = _render_action_buttons(
        [
            render_action_button(reply_label, f"mailto:{email}", "primary"),
            render_action_button(
                "View Assessment in CMS",
                f"{admin_base}/website-cms/pegatto/assessments",
                "secondary",
            ),
        ]
    )

    content_html = f"{header_block}{render_key_value_card(rows)}{gaps_block}{strengths_block}{buttons}"
    return subject, render_email_shell(shell_title, badge, badge_color, content_html)


def _build_newsletter_email(data: dict[str, Any], admin_base: str) -> tuple[str, str]:
    email = _pick_str(data, "email")
    name = _pick_str(data, "name")
    source = _pick_str(data, "source", default="blog_cta")
    subject = f"[New Subscriber] Newsletter Signup - {email}"

    name_clause = (
        f' (<strong style="color: #0f172a;">{escape_html(name)}</strong>)' if name else ""
    )
    rows: list[dict[str, str]] = []
    if name:
        rows.append({"label": "Subscriber Name", "value_html": f"<strong>{escape_html(name)}</strong>"})
    rows.extend(
        [
            {
                "label": "Subscriber Email",
                "value_html": _mailto_html(email, color="#10b981", extra_style=" font-weight: 600;"),
            },
            {
                "label": "Signup Source",
                "value_html": (
                    '<span style="display: inline-block; background-color: #ecfdf5; color: #047857; '
                    "border: 1px solid #a7f3d0; font-weight: 600; padding: 2px 10px; border-radius: 6px; "
                    f'font-size: 12px; font-family: monospace;">{escape_html(source)}</span>'
                ),
            },
        ]
    )

    buttons = _render_action_buttons(
        [
            render_action_button(
                "View Subscribers in CMS",
                f"{admin_base}/website-cms/pegatto/newsletter",
                "primary",
            )
        ]
    )
    content_html = (
        '<div style="margin-bottom: 20px;">'
        '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
        'letter-spacing: 0.08em; color: #10b981; margin-bottom: 4px;">Audience Growth</div>'
        '<p style="margin: 0; font-size: 14px; color: #64748b;">'
        f"A new reader has subscribed to the Pegatto newsletter{name_clause}.</p></div>"
        '<div style="background-color: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; '
        'padding: 16px 20px; margin-bottom: 16px;">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse: collapse;">'
        '<tr><td style="width: 44px; vertical-align: middle;">'
        '<div style="width: 36px; height: 36px; border-radius: 50%; background-color: #dcfce7; '
        "border: 1px solid #86efac; text-align: center; line-height: 36px; font-size: 16px; "
        'color: #166534;">✉</div></td>'
        '<td style="vertical-align: middle; padding-left: 12px;">'
        '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
        'letter-spacing: 0.05em; color: #166534; margin-bottom: 2px;">Subscriber Email</div>'
        '<div style="font-size: 15px; font-weight: 700; color: #14532d;">'
        f'{_mailto_html(email, color="#15803d")}</div></td></tr></table></div>'
        f"{render_key_value_card(rows)}{buttons}"
    )
    return subject, render_email_shell("New Newsletter Subscriber", "NEWSLETTER", "green", content_html)


def _build_comment_email(data: dict[str, Any], admin_base: str) -> tuple[str, str]:
    post_title = _pick_str(data, "postTitle", "post_title")
    post_slug = _pick_str(data, "postSlug", "post_slug")
    raw_author = _pick_str(data, "authorName", "author_name", "commenter_name")
    author_email = _pick_str(data, "authorEmail", "author_email", "commenter_email")
    content = _pick_str(data, "content")

    subject = f'[New Comment] On Post: "{post_title}" by {raw_author}'
    rows = [
        {
            "label": "Author Name",
            "value_html": f"<strong>{escape_html(raw_author or 'Anonymous')}</strong>",
        },
        {"label": "Author Email", "value_html": _mailto_html(author_email)},
    ]

    comment_block = ""
    if content:
        comment_block = (
            '<div style="margin-top: 18px;">'
            '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
            'letter-spacing: 0.05em; color: #64748b; margin-bottom: 6px;">Submitted Comment</div>'
            '<div style="background-color: #f8fafc; border-left: 3px solid #158bff; '
            "padding: 14px 16px; border-radius: 4px; font-size: 14px; font-style: italic; "
            'color: #1e293b; line-height: 1.6; white-space: pre-wrap; word-break: break-word;">'
            f"{escape_html(content)}</div></div>"
        )

    reply_label = f"Reply to {raw_author}" if raw_author else "Reply to Author"
    buttons = _render_action_buttons(
        [
            render_action_button(
                "Moderate in CMS",
                f"{admin_base}/website-cms/pegatto/comments",
                "primary",
            ),
            render_action_button(reply_label, f"mailto:{author_email}", "secondary"),
        ]
    )
    content_html = (
        '<div style="margin-bottom: 20px;">'
        '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
        'letter-spacing: 0.08em; color: #158bff; margin-bottom: 4px;">Community &amp; Feedback</div>'
        '<p style="margin: 0; font-size: 14px; color: #64748b;">'
        "A new blog comment was submitted and is pending moderation.</p></div>"
        '<div style="padding: 14px 16px; background-color: #eff6ff; border: 1px solid #bfdbfe; '
        'border-radius: 8px; margin-bottom: 16px;">'
        '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
        'letter-spacing: 0.05em; color: #1d4ed8; margin-bottom: 4px;">Article Reference</div>'
        f'<div style="font-size: 15px; font-weight: 700; color: #1e3a8a; line-height: 1.4;">{escape_html(post_title)}</div>'
        f'<div style="font-size: 12px; color: #3b82f6; font-family: monospace; margin-top: 4px;">/{escape_html(post_slug)}</div>'
        "</div>"
        f"{render_key_value_card(rows)}{comment_block}{buttons}"
    )
    return subject, render_email_shell(
        f"New Comment on: {post_title}", "BLOG COMMENT", "blue", content_html
    )


def _build_partner_registration_email(
    data: dict[str, Any], admin_base: str
) -> tuple[str, str]:
    company = _pick_str(data, "company", "companyName", "company_name") or None
    raw_name = _pick_str(data, "name", "fullName", "full_name")
    name = raw_name or "Anonymous"
    partner_type = _pick_str(data, "partnerType", "partner_type")
    email = _pick_str(data, "email")
    phone = _pick_str(data, "phone")
    country_code = _pick_str(data, "countryCode", "country_code")
    page_url = _pick_str(data, "pageUrl", "page_url")

    subject = (
        f"[Partner Registration] {company} ({name}) - {partner_type}"
        if company
        else f"[Partner Registration] {name} - {partner_type}"
    )

    rows: list[dict[str, str]] = [
        {"label": "Applicant Name", "value_html": f"<strong>{escape_html(name)}</strong>"}
    ]
    if company:
        rows.append({"label": "Company", "value_html": f"<strong>{escape_html(company)}</strong>"})
    rows.extend(
        [
            {"label": "Partner Type", "value_html": _product_pill_html(partner_type)},
            {"label": "Email", "value_html": _mailto_html(email)},
        ]
    )
    phone_row = _format_phone_row(phone, country_code, label="Mobile Number")
    if phone_row:
        rows.append(phone_row)
    if page_url:
        rows.append(
            {
                "label": "Page URL",
                "value_html": f'<span style="font-family: monospace; font-size: 13px; color: #475569;">{escape_html(page_url)}</span>',
            }
        )

    company_clause = (
        f' from <strong style="color: #0f172a;">{escape_html(company)}</strong>'
        if company
        else ""
    )
    reply_label = f"Reply to {raw_name}" if raw_name else "Reply to Applicant"
    buttons = _render_action_buttons(
        [
            render_action_button(reply_label, f"mailto:{email}", "primary"),
            render_action_button("View in CRM", f"{admin_base}/leads", "secondary"),
        ]
    )
    content_html = (
        '<div style="margin-bottom: 20px;">'
        '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
        'letter-spacing: 0.08em; color: #158bff; margin-bottom: 4px;">'
        "New Partner Program Application</div>"
        '<p style="margin: 0; font-size: 14px; color: #64748b;">'
        f'Partner registration submitted by <strong style="color: #0f172a;">{escape_html(name)}</strong>'
        f"{company_clause} ({escape_html(partner_type)}).</p></div>"
        f"{render_key_value_card(rows)}{buttons}"
    )
    return subject, render_email_shell(
        f"Partner Application: {company or name}", "PARTNER LEAD", "blue", content_html
    )


def build_email_content(event_type: str, data: dict[str, Any]) -> tuple[str, str]:
    """Render (subject, html) for one of the 7 Pegatto operational email templates."""
    admin_base = _get_admin_base_url()
    if event_type in ("contact", "product_enquiry"):
        return _build_contact_or_enquiry_email(event_type, data, admin_base)
    if event_type in ("assessment", "assessment_demo"):
        return _build_assessment_email(event_type, data, admin_base)
    if event_type == "newsletter":
        return _build_newsletter_email(data, admin_base)
    if event_type == "comment":
        return _build_comment_email(data, admin_base)
    if event_type == "partner_registration":
        return _build_partner_registration_email(data, admin_base)
    raise ValueError(f"Unsupported notification event type: {event_type}")


def _extract_recipients(raw_recipients: Any) -> list[str]:
    if not isinstance(raw_recipients, list):
        return []
    emails: list[str] = []
    for entry in raw_recipients:
        addr = entry.get("email") if isinstance(entry, dict) else entry
        cleaned = _clean_str(addr)
        if cleaned:
            emails.append(cleaned)
    return emails


def send_notification_email(event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    """Send an operational admin alert email gated by PegattoEmailSettings without raising."""
    try:
        channel_field = CHANNEL_FIELD_MAP.get(event_type)
        if not channel_field:
            return {
                "success": False,
                "skipped": False,
                "reason": None,
                "error": f"Unsupported notification event type: {event_type}",
            }

        settings_obj = PegattoEmailSettings.get_solo()
        if not settings_obj.enabled:
            return {
                "success": True,
                "skipped": True,
                "reason": "Email notifications are disabled globally (master switch).",
                "error": None,
            }

        if not getattr(settings_obj, channel_field, True):
            return {
                "success": True,
                "skipped": True,
                "reason": (
                    f"Email notifications for channel '{channel_field}' are disabled in settings."
                ),
                "error": None,
            }

        recipients = _extract_recipients(settings_obj.recipient_emails)
        if not recipients:
            return {
                "success": True,
                "skipped": True,
                "reason": "No recipient email addresses configured in email settings.",
                "error": None,
            }

        config = _get_active_smtp_config()
        if config is None:
            return {
                "success": False,
                "skipped": False,
                "reason": None,
                "error": "No active PegattoEmailConfig SMTP configuration found.",
            }

        subject, html_body = build_email_content(event_type, data or {})
        _send_smtp_message(config, recipients, subject, html_body, is_html=True)
        return {"success": True, "skipped": False, "reason": None, "error": None}
    except Exception as exc:
        logger.warning("send_notification_email failed for %s: %s", event_type, exc)
        return {
            "success": False,
            "skipped": False,
            "reason": None,
            "error": str(exc),
        }


def send_partner_confirmation_email(data: dict[str, Any]) -> dict[str, Any]:
    """Send confirmation email directly to partner applicant, bypassing notification toggles."""
    try:
        payload = data or {}
        recipient = _pick_str(payload, "email").lower()
        if not recipient:
            return {
                "success": False,
                "skipped": False,
                "error": "Applicant email address is required.",
            }

        config = _get_active_smtp_config()
        if config is None:
            return {
                "success": False,
                "skipped": False,
                "error": "No active PegattoEmailConfig SMTP configuration found.",
            }

        name = _pick_str(payload, "name", "fullName", "full_name", default="Partner Applicant")
        company = _pick_str(payload, "company", "companyName", "company_name") or None
        partner_type = _pick_str(payload, "partnerType", "partner_type")
        phone = _pick_str(payload, "phone")
        country_code = _pick_str(payload, "countryCode", "country_code")
        full_phone = f"{country_code} {phone}" if phone and country_code else (phone or "N/A")
        site_url = _get_site_base_url()

        rows: list[dict[str, str]] = [
            {"label": "Full Name", "value_html": f"<strong>{escape_html(name)}</strong>"}
        ]
        if company:
            rows.append({"label": "Company", "value_html": f"<strong>{escape_html(company)}</strong>"})
        rows.extend(
            [
                {"label": "Partner Type", "value_html": _product_pill_html(partner_type)},
                {"label": "Email", "value_html": _mailto_html(recipient)},
                {"label": "Mobile Number", "value_html": escape_html(full_phone)},
            ]
        )

        company_phrase = (
            f' on behalf of <strong>{escape_html(company)}</strong>' if company else ""
        )
        buttons = _render_action_buttons(
            [
                render_action_button("Explore Partner Program", f"{site_url}/partners", "primary"),
                render_action_button(
                    "Contact Partner Support", "mailto:sales@foyertech.com", "secondary"
                ),
            ]
        )
        content_html = (
            '<div style="margin-bottom: 20px;">'
            '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
            'letter-spacing: 0.08em; color: #158bff; margin-bottom: 6px;">'
            "Partner Program Interest Received</div>"
            '<p style="margin: 0 0 12px 0; font-size: 15px; color: #0f172a; line-height: 1.6;">'
            f"Hi <strong>{escape_html(name)}</strong>,</p>"
            '<p style="margin: 0; font-size: 14px; color: #475569; line-height: 1.6;">'
            "Thank you for expressing your interest in joining the "
            f"<strong>Pegatto Global Implementation Partner Program</strong>{company_phrase}. "
            "We have received your details, and our Partner Relations team will contact you shortly "
            "to discuss the program and share the official registration link to complete your main "
            "partner application.</p></div>"
            f"{render_key_value_card(rows)}"
            '<div style="margin-top: 20px; padding: 16px 18px; background-color: #f0f7ff; '
            'border-left: 4px solid #158bff; border-radius: 0 8px 8px 0;">'
            '<div style="font-size: 12px; font-weight: 700; text-transform: uppercase; '
            'letter-spacing: 0.05em; color: #1e3a8a; margin-bottom: 8px;">What Happens Next</div>'
            '<ol style="margin: 0; padding-left: 18px; font-size: 13px; color: #1e293b; line-height: 1.6;">'
            '<li style="margin-bottom: 6px;"><strong>Team Follow-Up &amp; Discussion:</strong> '
            "Our Partner Relations team will contact you within 1–2 business days to align on your "
            "goals and answer any initial questions.</li>"
            '<li style="margin-bottom: 6px;"><strong>Official Registration Link:</strong> '
            "After connecting with you, our team will share the official registration link to "
            "complete your main Partner Program application.</li>"
            "<li><strong>50-Hour Training &amp; 50% Revenue Share:</strong> "
            "Once registered, complete the academy certification and start delivering client "
            "implementations with a 50% fee share.</li>"
            "</ol></div>"
            f"{buttons}"
        )

        subject = "Thank You for Your Interest: Pegatto Global Implementation Partner Program"
        html_body = render_email_shell(
            "Thank You for Your Interest in Becoming a Partner",
            "PARTNER PROGRAM",
            "blue",
            content_html,
        )
        _send_smtp_message(config, [recipient], subject, html_body, is_html=True)
        return {"success": True, "skipped": False, "error": None}
    except Exception as exc:
        logger.warning("send_partner_confirmation_email failed: %s", exc)
        return {"success": False, "skipped": False, "error": str(exc)}


_VISITOR_CONFIRMATION_EVENTS = {"contact", "product_enquiry", "assessment_demo"}


def _build_visitor_contact_confirmation(
    data: dict[str, Any], site_url: str
) -> tuple[str, str]:
    name = _pick_str(data, "name", "fullName", "full_name", default="there")
    company = _pick_str(data, "company", "companyName", "company_name")
    topic = _pick_str(data, "topic")
    message = _pick_str(data, "message")

    rows: list[dict[str, str]] = []
    if topic:
        rows.append({"label": "Topic", "value_html": escape_html(topic)})
    if company:
        rows.append(
            {"label": "Company", "value_html": f"<strong>{escape_html(company)}</strong>"}
        )

    card_html = render_key_value_card(rows) if rows else ""
    message_html = _render_inquiry_message_box(message, heading="Your Message:")
    buttons = _render_action_buttons(
        [
            render_action_button("Visit Pegatto", site_url, "primary"),
            render_action_button(
                "Explore Solutions", f"{site_url}/industries", "secondary"
            ),
        ]
    )
    content_html = (
        '<div style="margin-bottom: 20px;">'
        '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
        'letter-spacing: 0.08em; color: #158bff; margin-bottom: 6px;">'
        "Message Received</div>"
        '<p style="margin: 0 0 12px 0; font-size: 15px; color: #0f172a; line-height: 1.6;">'
        f"Hi <strong>{escape_html(name)}</strong>,</p>"
        '<p style="margin: 0; font-size: 14px; color: #475569; line-height: 1.6;">'
        "Thank you for contacting Pegatto. We have received your inquiry and our team "
        "will follow up within 1 business day.</p></div>"
        f"{card_html}{message_html}{buttons}"
    )
    subject = (
        f"Thank You for Contacting Pegatto — {topic}"
        if topic
        else "Thank You for Contacting Pegatto"
    )
    return subject, render_email_shell(
        "Thank You for Reaching Out", "CONFIRMATION", "blue", content_html
    )


def _build_visitor_product_enquiry_confirmation(
    data: dict[str, Any], site_url: str
) -> tuple[str, str]:
    name = _pick_str(data, "name", "fullName", "full_name", default="there")
    company = _pick_str(data, "company", "companyName", "company_name")
    team_size = _pick_str(data, "teamSize", "team_size")
    product_key = _pick_str(data, "product", "productKey", "product_key")
    message = _pick_str(data, "message")
    prod_label = format_product_label(product_key)

    clean_slug = product_key.lower()
    if clean_slug.startswith("pegatto-"):
        clean_slug = clean_slug[len("pegatto-") :]
    product_url = (
        f"{site_url}/industries/pegatto-{clean_slug}"
        if clean_slug
        else f"{site_url}/industries"
    )

    rows: list[dict[str, str]] = [
        {"label": "Product", "value_html": _product_pill_html(prod_label)}
    ]
    if company:
        rows.append(
            {"label": "Company", "value_html": f"<strong>{escape_html(company)}</strong>"}
        )
    if team_size:
        rows.append({"label": "Team Size", "value_html": escape_html(team_size)})

    message_html = _render_inquiry_message_box(message, heading="Your Enquiry:")
    buttons = _render_action_buttons(
        [
            render_action_button(f"Explore {prod_label}", product_url, "primary"),
            render_action_button("Visit Pegatto", site_url, "secondary"),
        ]
    )
    content_html = (
        '<div style="margin-bottom: 20px;">'
        '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
        'letter-spacing: 0.08em; color: #158bff; margin-bottom: 6px;">'
        "Product Enquiry Received</div>"
        '<p style="margin: 0 0 12px 0; font-size: 15px; color: #0f172a; line-height: 1.6;">'
        f"Hi <strong>{escape_html(name)}</strong>,</p>"
        '<p style="margin: 0; font-size: 14px; color: #475569; line-height: 1.6;">'
        f"Thank you for enquiring about <strong>{escape_html(prod_label)}</strong>. "
        "We have received your details and our team will follow up within 1 business day "
        "with tailored information and next steps.</p></div>"
        f"{render_key_value_card(rows)}{message_html}{buttons}"
    )
    subject = f"Thank You for Your {prod_label} Enquiry"
    return subject, render_email_shell(
        f"Your {prod_label} Enquiry", "PRODUCT ENQUIRY", "blue", content_html
    )


def _build_visitor_assessment_demo_confirmation(
    data: dict[str, Any], site_url: str
) -> tuple[str, str]:
    name = _pick_str(data, "name", "fullName", "full_name", default="there")
    company = _pick_str(data, "companyName", "company_name", "company")
    product_key = _pick_str(data, "productKey", "product_key", "product")
    prod_label = format_product_label(product_key)
    score = _pick(data, "score", default=0)
    max_score = _pick(data, "maxScore", "max_score", default=10) or 10
    band = _resolve_assessment_band(score, _pick_str(data, "band"))

    score_display = f"{score}/{max_score}"
    band_style = _band_pill_style(band)
    score_badge_html = (
        '<span style="display: inline-block; background-color: #0b101e; color: #ffffff; '
        "border: 1px solid #158bff; font-weight: 800; font-size: 14px; padding: 4px 12px; "
        f'border-radius: 6px;">{escape_html(score_display)}</span>'
    )
    band_pill_html = (
        '<span style="display: inline-block; font-weight: 700; font-size: 12px; '
        f'padding: 4px 10px; border-radius: 6px; {band_style}">{escape_html(band)}</span>'
    )

    rows: list[dict[str, str]] = [
        {"label": "Product", "value_html": _product_pill_html(prod_label)}
    ]
    if company:
        rows.append(
            {"label": "Company", "value_html": f"<strong>{escape_html(company)}</strong>"}
        )
    rows.extend(
        [
            {"label": "Readiness Score", "value_html": score_badge_html},
            {"label": "Readiness Band", "value_html": band_pill_html},
        ]
    )

    buttons = _render_action_buttons(
        [render_action_button("Visit Pegatto", site_url, "primary")]
    )
    content_html = (
        '<div style="margin-bottom: 20px;">'
        '<div style="font-size: 11px; font-weight: 700; text-transform: uppercase; '
        'letter-spacing: 0.08em; color: #158bff; margin-bottom: 6px;">'
        "Live Demo Request Confirmed</div>"
        '<p style="margin: 0 0 12px 0; font-size: 15px; color: #0f172a; line-height: 1.6;">'
        f"Hi <strong>{escape_html(name)}</strong>,</p>"
        '<p style="margin: 0; font-size: 14px; color: #475569; line-height: 1.6;">'
        f"We have confirmed your demo request for <strong>{escape_html(prod_label)}</strong>. "
        "A product specialist will reach out shortly to schedule your live walkthrough "
        "tailored to your readiness assessment.</p></div>"
        f"{render_key_value_card(rows)}{buttons}"
    )
    subject = f"Demo Request Confirmed: {prod_label}"
    return subject, render_email_shell(
        f"Demo Request Confirmed: {prod_label}", "DEMO CONFIRMED", "blue", content_html
    )


def _build_visitor_confirmation_content(
    event_type: str, payload: dict[str, Any], site_url: str
) -> tuple[str, str]:
    if event_type == "contact":
        return _build_visitor_contact_confirmation(payload, site_url)
    if event_type == "product_enquiry":
        return _build_visitor_product_enquiry_confirmation(payload, site_url)
    if event_type == "assessment_demo":
        return _build_visitor_assessment_demo_confirmation(payload, site_url)
    raise ValueError(f"Unsupported visitor confirmation event type: {event_type}")


def send_visitor_confirmation_email(
    event_type: str, data: dict[str, Any]
) -> dict[str, Any]:
    """Send a confirmation email to a website visitor, gated by master switch only."""
    try:
        if event_type not in _VISITOR_CONFIRMATION_EVENTS:
            return {
                "success": False,
                "skipped": False,
                "error": f"Unsupported visitor confirmation event type: {event_type}",
            }

        settings_obj = PegattoEmailSettings.get_solo()
        if not settings_obj.enabled:
            return {
                "success": True,
                "skipped": True,
                "reason": "Email notifications are disabled globally (master switch).",
                "error": None,
            }

        payload = data or {}
        recipient = _pick_str(payload, "email").lower()
        if not recipient:
            return {
                "success": False,
                "skipped": False,
                "error": "Visitor email address is required.",
            }

        config = _get_active_smtp_config()
        if config is None:
            return {
                "success": False,
                "skipped": False,
                "error": "No active PegattoEmailConfig SMTP configuration found.",
            }

        site_url = _get_site_base_url()
        subject, html_body = _build_visitor_confirmation_content(
            event_type, payload, site_url
        )
        _send_smtp_message(config, [recipient], subject, html_body, is_html=True)
        return {"success": True, "skipped": False, "error": None}
    except Exception as exc:
        logger.warning(
            "send_visitor_confirmation_email failed for %s: %s", event_type, exc
        )
        return {"success": False, "skipped": False, "error": str(exc)}


def verify_and_send_test_email(config: PegattoEmailConfig, to_email: str) -> dict[str, Any]:
    """Verify SMTP credentials and send a plain test email without touching Django EMAIL_*."""
    recipient = _clean_str(to_email)
    if not recipient:
        return {"ok": False, "error": "Recipient email address is required."}

    try:
        _send_smtp_message(
            config,
            [recipient],
            f"Pegatto CMS SMTP Test ({config.name})",
            f"This is a test email from Pegatto CMS configuration '{config.name}'.",
            is_html=False,
        )
        return {"ok": True, "error": None}
    except (smtplib.SMTPException, OSError, ValueError) as exc:
        return {"ok": False, "error": str(exc)}
