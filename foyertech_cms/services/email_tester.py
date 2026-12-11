"""Isolated SMTP verification and test email sender using Python smtplib."""

import smtplib

from foyertech_cms.models import FoyertechEmailConfig
from foyertech_cms.services.email_service import send_smtp_message


def verify_and_send_test_email(config: FoyertechEmailConfig, to_email: str) -> dict:
    """Verify SMTP credentials and send a plain test email without touching Django EMAIL_*."""
    try:
        send_smtp_message(
            config,
            [to_email],
            f"Foyertech CMS SMTP Test ({config.name})",
            f"This is a test email from Foyertech CMS configuration '{config.name}'.",
            is_html=False,
            smtp_module=smtplib,
        )
        return {"ok": True, "error": None}
    except (smtplib.SMTPException, OSError, ValueError) as exc:
        return {"ok": False, "error": str(exc)}
