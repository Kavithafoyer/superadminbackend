"""Isolated SMTP verification and test email sender using Python smtplib."""

import smtplib
from email.message import EmailMessage
from email.utils import formataddr

from foyertech_cms.models import FoyertechEmailConfig
from foyertech_cms.services import crypto


def verify_and_send_test_email(config: FoyertechEmailConfig, to_email: str) -> dict:
    """Verify SMTP credentials and send a plain test email without touching Django EMAIL_*."""
    try:
        password = (
            crypto.decrypt_secret(config.password_encrypted)
            if config.password_encrypted
            else ""
        )

        msg = EmailMessage()
        msg["Subject"] = f"Foyertech CMS SMTP Test ({config.name})"
        msg["From"] = (
            formataddr((config.from_name, config.from_email))
            if config.from_name
            else config.from_email
        )
        msg["To"] = to_email
        if config.reply_to:
            msg["Reply-To"] = config.reply_to
        msg.set_content(
            f"This is a test email from Foyertech CMS configuration '{config.name}'."
        )

        smtp_cls = smtplib.SMTP_SSL if config.secure else smtplib.SMTP
        with smtp_cls(config.host, config.port, timeout=10) as server:
            if not config.secure and config.port == 587:
                server.ehlo()
                server.starttls()
                server.ehlo()
            if config.user:
                server.login(config.user, password)
            server.send_message(msg)

        return {"ok": True, "error": None}
    except (smtplib.SMTPException, OSError, ValueError) as exc:
        return {"ok": False, "error": str(exc)}
