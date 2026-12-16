import base64
import hashlib
import os
import smtplib
import tempfile
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import requests
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from PIL import Image

from foyertech_cms.constants import MAX_UPLOAD_BYTES
from foyertech_cms.models import FoyertechEmailConfig, FoyertechEmailSettings
from foyertech_cms.services.crypto import (
    decrypt_secret,
    encrypt_secret,
    is_encrypted_secret,
)
from foyertech_cms.services.email_service import (
    FOYERTECH_INTEREST_LABELS,
    send_contact_admin_notification,
    send_contact_visitor_confirmation,
)
from foyertech_cms.services.email_tester import verify_and_send_test_email
from foyertech_cms.services.r2_storage import delete_media_file, upload_media_file
from foyertech_cms.services.revalidation import trigger_revalidation


class CryptoServiceTest(SimpleTestCase):
    @override_settings(SECRET_KEY="django-fallback-secret")
    def test_encrypt_decrypt_roundtrip_and_format(self):
        with patch.dict(os.environ, {"FOYERTECH_EMAIL_ENCRYPTION_KEY": "explicit-env-key"}, clear=False):
            token = encrypt_secret("super-smtp-password")
            self.assertTrue(is_encrypted_secret(token))
            self.assertFalse(is_encrypted_secret("plain-text"))

            parts = token.split(":")
            self.assertEqual(len(parts), 5)
            self.assertEqual(parts[0], "enc")
            self.assertEqual(parts[1], "v1")
            iv = base64.b64decode(parts[2])
            tag = base64.b64decode(parts[3])
            ct = base64.b64decode(parts[4])
            self.assertEqual(len(iv), 12)
            self.assertEqual(len(tag), 16)
            self.assertGreater(len(ct), 0)

            self.assertEqual(decrypt_secret(token), "super-smtp-password")

            # Cross-check exact Node crypto.ts scrypt + AES-256-GCM parameters
            derived = hashlib.scrypt(
                b"explicit-env-key",
                salt=b"foyertech-email-config-v1",
                n=16384,
                r=8,
                p=1,
                dklen=32,
            )
            self.assertEqual(
                AESGCM(derived).decrypt(iv, ct + tag, None).decode("utf-8"),
                "super-smtp-password",
            )

            # Wrong key fails decryption with ValueError
            with self.assertRaises(ValueError):
                decrypt_secret(token, key_material="wrong-key")

        # Fallback to settings.SECRET_KEY when env var is blank
        with patch.dict(os.environ, {"FOYERTECH_EMAIL_ENCRYPTION_KEY": "   "}, clear=False):
            fallback_token = encrypt_secret("fallback-secret")
            self.assertEqual(decrypt_secret(fallback_token), "fallback-secret")
            self.assertEqual(
                decrypt_secret(fallback_token, key_material="django-fallback-secret"),
                "fallback-secret",
            )

        # Invalid inputs raise ValueError
        with self.assertRaises(ValueError):
            encrypt_secret("")
        with self.assertRaises(ValueError):
            decrypt_secret("not-encrypted")
        with self.assertRaises(ValueError):
            decrypt_secret("enc:v1:only:two")
        with self.assertRaises(ValueError):
            decrypt_secret(f"enc:v1:{base64.b64encode(b'short').decode()}:aaaa:bbbb")


class R2StorageServiceTest(SimpleTestCase):
    def _make_png_bytes(self, width=32, height=16) -> bytes:
        buf = BytesIO()
        Image.new("RGB", (width, height), color=(255, 0, 0)).save(buf, format="PNG")
        return buf.getvalue()

    def test_r2_upload_uses_foyertech_env_vars_and_builds_public_url(self):
        png_bytes = self._make_png_bytes(width=48, height=24)
        uploaded = SimpleUploadedFile("hero banner.png", png_bytes, content_type="image/png")

        mock_client = MagicMock()
        env = {
            "FOYERTECH_R2_ACCESS_KEY_ID": "r2-access",
            "FOYERTECH_R2_SECRET_ACCESS_KEY": "r2-secret",
            "FOYERTECH_R2_ENDPOINT": "https://acct.r2.cloudflarestorage.com",
            "FOYERTECH_R2_BUCKET": "foyertech-bucket",
            "FOYERTECH_R2_PUBLIC_URL": "https://cdn.foyertech.test/",
            "FOYERTECH_R2_PREFIX": "cms/media",
        }
        with patch.dict(os.environ, env, clear=False), patch(
            "foyertech_cms.services.r2_storage.boto3.client", return_value=mock_client
        ) as mock_boto:
            result = upload_media_file(uploaded, "hero banner.png", "image/png")

            mock_boto.assert_called_once()
            call_args, call_kwargs = mock_boto.call_args
            self.assertEqual(call_args[0], "s3")
            self.assertEqual(call_kwargs["endpoint_url"], "https://acct.r2.cloudflarestorage.com")
            self.assertEqual(call_kwargs["aws_access_key_id"], "r2-access")
            self.assertEqual(call_kwargs["aws_secret_access_key"], "r2-secret")
            self.assertEqual(call_kwargs["region_name"], "auto")
            self.assertEqual(call_kwargs["config"].s3, {"addressing_style": "path"})

            mock_client.put_object.assert_called_once()
            put_kwargs = mock_client.put_object.call_args.kwargs
            self.assertEqual(put_kwargs["Bucket"], "foyertech-bucket")
            self.assertTrue(put_kwargs["Key"].startswith("cms/media/"))
            self.assertEqual(put_kwargs["ContentType"], "image/png")
            self.assertEqual(put_kwargs["CacheControl"], "public, max-age=31536000, immutable")
            self.assertEqual(put_kwargs["Body"], png_bytes)

            self.assertEqual(result["r2_key"], put_kwargs["Key"])
            self.assertEqual(result["url"], f"https://cdn.foyertech.test/{put_kwargs['Key']}")
            self.assertEqual(result["mime_type"], "image/png")
            self.assertEqual(result["filesize"], len(png_bytes))
            self.assertEqual(result["width"], 48)
            self.assertEqual(result["height"], 24)
            self.assertTrue(result["filename"].endswith(".png"))

            delete_media_file(result["r2_key"])
            mock_client.delete_object.assert_called_once_with(
                Bucket="foyertech-bucket", Key=result["r2_key"]
            )

    def test_r2_local_fallback_when_bucket_unset(self):
        svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
        uploaded = SimpleUploadedFile("logo.svg", svg_bytes, content_type="image/svg+xml")

        with tempfile.TemporaryDirectory() as tmp_dir:
            with override_settings(MEDIA_ROOT=tmp_dir), patch.dict(
                os.environ, {"FOYERTECH_R2_BUCKET": ""}, clear=False
            ):
                result = upload_media_file(uploaded, "logo.svg", "image/svg+xml")

                self.assertTrue(result["r2_key"].startswith("foyertech/"))
                self.assertEqual(result["url"], f"/media/{result['r2_key']}")
                self.assertEqual(result["mime_type"], "image/svg+xml")
                self.assertEqual(result["filesize"], len(svg_bytes))
                self.assertIsNone(result["width"])
                self.assertIsNone(result["height"])

                saved_path = Path(tmp_dir) / result["r2_key"]
                self.assertTrue(saved_path.is_file())
                self.assertEqual(saved_path.read_bytes(), svg_bytes)

                delete_media_file(result["r2_key"])
                self.assertFalse(saved_path.exists())

    def test_r2_upload_rejects_oversized_file(self):
        oversized = SimpleNamespace(size=MAX_UPLOAD_BYTES + 1, read=lambda n=-1: b"")
        with self.assertRaises(ValueError):
            upload_media_file(oversized, "huge.bin", "application/octet-stream")


class RevalidationServiceTest(SimpleTestCase):
    def test_revalidation_posts_tags_and_swallows_timeout(self):
        with patch.dict(
            os.environ,
            {
                "FOYERTECH_REVALIDATE_URL": "https://foyertech.test/api/revalidate",
                "FOYERTECH_REVALIDATE_SECRET": "reval-secret",
            },
            clear=False,
        ):
            ok_resp = MagicMock(status_code=200, ok=True, text="ok")
            with patch(
                "foyertech_cms.services.revalidation.requests.post", return_value=ok_resp
            ) as mock_post:
                res = trigger_revalidation(["pages", "services", "pages", "industries"])
                self.assertEqual(
                    res,
                    {
                        "triggered": True,
                        "tags": ["pages", "services", "industries"],
                        "error": None,
                    },
                )
                mock_post.assert_called_once_with(
                    "https://foyertech.test/api/revalidate",
                    json={"tags": ["pages", "services", "industries"]},
                    headers={"X-Revalidate-Secret": "reval-secret"},
                    timeout=5,
                )

            with patch(
                "foyertech_cms.services.revalidation.requests.post",
                side_effect=requests.Timeout("timed out"),
            ), self.assertLogs("foyertech_cms.services.revalidation", level="WARNING") as logs:
                res = trigger_revalidation(["pages", "pages"])
                self.assertFalse(res["triggered"])
                self.assertEqual(res["tags"], ["pages"])
                self.assertIn("timed out", res["error"])
                self.assertTrue(logs.output)

            bad_resp = MagicMock(status_code=502, ok=False, text="bad gateway")
            with patch(
                "foyertech_cms.services.revalidation.requests.post",
                return_value=bad_resp,
            ), self.assertLogs("foyertech_cms.services.revalidation", level="WARNING"):
                res = trigger_revalidation(["media"])
                self.assertFalse(res["triggered"])
                self.assertEqual(res["tags"], ["media"])
                self.assertIn("502", res["error"])

        # Unset URL or empty tags returns triggered=False, error=None without HTTP call
        with patch.dict(os.environ, {"FOYERTECH_REVALIDATE_URL": ""}, clear=False), patch(
            "foyertech_cms.services.revalidation.requests.post"
        ) as mock_post:
            res = trigger_revalidation(["pages"])
            self.assertEqual(res, {"triggered": False, "tags": ["pages"], "error": None})
            mock_post.assert_not_called()

        with patch.dict(
            os.environ, {"FOYERTECH_REVALIDATE_URL": "https://foyertech.test/api/revalidate"}, clear=False
        ), patch("foyertech_cms.services.revalidation.requests.post") as mock_post:
            res = trigger_revalidation([])
            self.assertEqual(res, {"triggered": False, "tags": [], "error": None})
            mock_post.assert_not_called()


class EmailTesterServiceTest(SimpleTestCase):
    @override_settings(SECRET_KEY="test-secret-key")
    def test_email_tester_uses_smtplib_without_django_email_settings(self):
        with patch.dict(os.environ, {"FOYERTECH_EMAIL_ENCRYPTION_KEY": "smtp-key"}, clear=False):
            encrypted_pw = encrypt_secret("my-smtp-password")
            config = FoyertechEmailConfig(
                name="Primary",
                host="smtp.example.com",
                port=587,
                secure=False,
                user="mailer@example.com",
                password_encrypted=encrypted_pw,
                from_name="Foyertech",
                from_email="noreply@example.com",
                reply_to="support@example.com",
            )

            mock_smtp = MagicMock()
            mock_smtp.__enter__.return_value = mock_smtp
            with patch("foyertech_cms.services.email_tester.smtplib.SMTP", return_value=mock_smtp) as smtp_cls, patch(
                "django.core.mail.send_mail"
            ) as django_send_mail:
                result = verify_and_send_test_email(config, "dest@example.com")
                self.assertEqual(result, {"ok": True, "error": None})
                django_send_mail.assert_not_called()
                smtp_cls.assert_called_once_with("smtp.example.com", 587, timeout=10)
                mock_smtp.starttls.assert_called_once()
                mock_smtp.login.assert_called_once_with("mailer@example.com", "my-smtp-password")
                mock_smtp.send_message.assert_called_once()
                sent_msg = mock_smtp.send_message.call_args.args[0]
                self.assertEqual(sent_msg["To"], "dest@example.com")
                self.assertEqual(sent_msg["Reply-To"], "support@example.com")
                self.assertIn("noreply@example.com", sent_msg["From"])

            # SSL mode on port 465 does not call starttls
            ssl_config = FoyertechEmailConfig(
                name="SSL",
                host="smtp.example.com",
                port=465,
                secure=True,
                user="mailer@example.com",
                password_encrypted=encrypted_pw,
                from_email="noreply@example.com",
            )
            mock_ssl = MagicMock()
            mock_ssl.__enter__.return_value = mock_ssl
            with patch("foyertech_cms.services.email_tester.smtplib.SMTP_SSL", return_value=mock_ssl) as ssl_cls:
                result = verify_and_send_test_email(ssl_config, "dest@example.com")
                self.assertEqual(result, {"ok": True, "error": None})
                ssl_cls.assert_called_once_with("smtp.example.com", 465, timeout=10)
                mock_ssl.starttls.assert_not_called()
                mock_ssl.login.assert_called_once_with("mailer@example.com", "my-smtp-password")

            # SMTP errors are caught cleanly
            with patch(
                "foyertech_cms.services.email_tester.smtplib.SMTP",
                side_effect=smtplib.SMTPAuthenticationError(535, b"Bad credentials"),
            ):
                result = verify_and_send_test_email(config, "dest@example.com")
                self.assertFalse(result["ok"])
                self.assertIn("Bad credentials", result["error"])


class EmailServiceTest(TestCase):
    def setUp(self):
        self.env_patch = patch.dict(
            os.environ, {"FOYERTECH_EMAIL_ENCRYPTION_KEY": "smtp-key"}, clear=False
        )
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

        self.config = FoyertechEmailConfig.objects.create(
            name="Primary SMTP",
            purpose="notifications",
            is_active=True,
            is_default=True,
            host="smtp.example.com",
            port=587,
            secure=False,
            user="mailer@example.com",
            password_encrypted=encrypt_secret("my-smtp-password"),
            from_name="Foyertech",
            from_email="noreply@foyertech.com",
            reply_to="support@foyertech.com",
        )
        self.email_settings = FoyertechEmailSettings.get_solo()
        self.email_settings.enabled = True
        self.email_settings.recipient_emails = [
            "info@foyertech.com",
            "karthik@foyertech.com",
        ]
        self.email_settings.notify_contact = True
        self.email_settings.send_visitor_confirmation = True
        self.email_settings.save()

    def _base_payload(self, **overrides):
        payload = {
            "fullName": "Alice <script>alert(1)</script>",
            "companyName": 'Acme "Corp" & Co',
            "email": "alice@example.com",
            "phone": "+91 9876543210",
            "interest": "ai-automation",
            "timeline": "Q2 2026",
            "pageUrl": "https://foyertech.com/contact?ref=<xss>",
            "crmLeadId": "SA-101",
            "message": 'Need help <script>evil()</script> & "quotes"',
        }
        payload.update(overrides)
        return payload

    def test_admin_notification_renders_escaped_html_and_sanitizes_headers(self):
        self.assertEqual(
            FOYERTECH_INTEREST_LABELS,
            {
                "custom-software": "Custom Software",
                "ai-automation": "AI & Automation",
                "pegatto-saas": "Pegatto SaaS Demo",
                "qintra-qa": "Software QA / Qintra",
                "general": "Partnership / General",
            },
        )

        mock_smtp = MagicMock()
        mock_smtp.__enter__.return_value = mock_smtp
        payload = self._base_payload(email="alice@example.com\r\nBcc: evil@attacker.com")

        with patch(
            "foyertech_cms.services.email_service.smtplib.SMTP", return_value=mock_smtp
        ):
            result = send_contact_admin_notification(payload)

        self.assertEqual(
            result, {"success": True, "skipped": False, "reason": None, "error": None}
        )
        mock_smtp.send_message.assert_called_once()
        sent_msg = mock_smtp.send_message.call_args.args[0]

        self.assertIn("info@foyertech.com", sent_msg["To"])
        self.assertIn("karthik@foyertech.com", sent_msg["To"])
        self.assertNotIn("\r", sent_msg["Reply-To"])
        self.assertNotIn("\n", sent_msg["Reply-To"])
        self.assertNotIn("\r", sent_msg["Subject"])
        self.assertNotIn("\n", sent_msg["Subject"])
        self.assertNotIn("\r", sent_msg["From"])
        self.assertNotIn("\n", sent_msg["From"])
        self.assertNotIn("\r", sent_msg["To"])
        self.assertNotIn("\n", sent_msg["To"])

        body = sent_msg.get_content()
        self.assertIn("#0f172a", body)
        self.assertIn("#e11d48", body)
        self.assertNotIn("<script>", body)
        self.assertIn("Alice &lt;script&gt;alert(1)&lt;/script&gt;", body)
        self.assertIn("Acme &quot;Corp&quot; &amp; Co", body)
        self.assertIn("+91 9876543210", body)
        self.assertIn("AI &amp; Automation", body)
        self.assertIn("Q2 2026", body)
        self.assertIn("https://foyertech.com/contact?ref=&lt;xss&gt;", body)
        self.assertIn("SA-101", body)
        self.assertIn("Need help &lt;script&gt;evil()&lt;/script&gt; &amp; &quot;quotes&quot;", body)

        # Raw fallback when interest key is not in FOYERTECH_INTEREST_LABELS
        mock_smtp.reset_mock()
        with patch(
            "foyertech_cms.services.email_service.smtplib.SMTP", return_value=mock_smtp
        ):
            fallback_res = send_contact_admin_notification(
                self._base_payload(interest="Custom Legacy <Audit>")
            )
        self.assertTrue(fallback_res["success"])
        fallback_body = mock_smtp.send_message.call_args.args[0].get_content()
        self.assertIn("Custom Legacy &lt;Audit&gt;", fallback_body)

    def test_visitor_confirmation_addresses_visitor_with_support_reply_to(self):
        mock_smtp = MagicMock()
        mock_smtp.__enter__.return_value = mock_smtp
        payload = self._base_payload(email="visitor@example.com")

        with patch(
            "foyertech_cms.services.email_service.smtplib.SMTP", return_value=mock_smtp
        ):
            result = send_contact_visitor_confirmation(payload)

        self.assertEqual(
            result, {"success": True, "skipped": False, "reason": None, "error": None}
        )
        sent_msg = mock_smtp.send_message.call_args.args[0]
        self.assertEqual(sent_msg["To"], "visitor@example.com")
        self.assertEqual(sent_msg["Reply-To"], "support@foyertech.com")
        self.assertNotEqual(sent_msg["Reply-To"], "visitor@example.com")

        body = sent_msg.get_content()
        self.assertIn("info@foyertech.com", body)
        self.assertIn("https://foyertech.com", body)
        self.assertNotIn("<script>", body)
        self.assertIn("Alice &lt;script&gt;alert(1)&lt;/script&gt;", body)

        # Falls back to config.from_email when config.reply_to is empty
        self.config.reply_to = ""
        self.config.save()
        mock_smtp.reset_mock()
        with patch(
            "foyertech_cms.services.email_service.smtplib.SMTP", return_value=mock_smtp
        ):
            send_contact_visitor_confirmation(payload)
        sent_msg_fallback = mock_smtp.send_message.call_args.args[0]
        self.assertEqual(sent_msg_fallback["Reply-To"], "noreply@foyertech.com")

    def test_settings_gates_and_empty_recipients_skip_independently(self):
        mock_smtp = MagicMock()
        mock_smtp.__enter__.return_value = mock_smtp
        payload = self._base_payload()

        # enabled=False skips both
        self.email_settings.enabled = False
        self.email_settings.save()
        with patch(
            "foyertech_cms.services.email_service.smtplib.SMTP", return_value=mock_smtp
        ):
            admin_res = send_contact_admin_notification(payload)
            visitor_res = send_contact_visitor_confirmation(payload)
        self.assertTrue(admin_res["success"])
        self.assertTrue(admin_res["skipped"])
        self.assertTrue(visitor_res["success"])
        self.assertTrue(visitor_res["skipped"])
        mock_smtp.send_message.assert_not_called()

        # notify_contact=False skips admin while visitor still sends
        self.email_settings.enabled = True
        self.email_settings.notify_contact = False
        self.email_settings.send_visitor_confirmation = True
        self.email_settings.save()
        with patch(
            "foyertech_cms.services.email_service.smtplib.SMTP", return_value=mock_smtp
        ):
            admin_res = send_contact_admin_notification(payload)
            visitor_res = send_contact_visitor_confirmation(payload)
        self.assertTrue(admin_res["skipped"])
        self.assertFalse(visitor_res["skipped"])
        self.assertTrue(visitor_res["success"])
        mock_smtp.send_message.assert_called_once()
        self.assertEqual(
            mock_smtp.send_message.call_args.args[0]["To"], "alice@example.com"
        )

        # send_visitor_confirmation=False skips visitor while admin still sends
        mock_smtp.reset_mock()
        self.email_settings.notify_contact = True
        self.email_settings.send_visitor_confirmation = False
        self.email_settings.save()
        with patch(
            "foyertech_cms.services.email_service.smtplib.SMTP", return_value=mock_smtp
        ):
            admin_res = send_contact_admin_notification(payload)
            visitor_res = send_contact_visitor_confirmation(payload)
        self.assertFalse(admin_res["skipped"])
        self.assertTrue(admin_res["success"])
        self.assertTrue(visitor_res["skipped"])
        mock_smtp.send_message.assert_called_once()
        self.assertIn("info@foyertech.com", mock_smtp.send_message.call_args.args[0]["To"])

        # recipient_emails=[] skips admin cleanly while visitor still sends
        mock_smtp.reset_mock()
        self.email_settings.notify_contact = True
        self.email_settings.send_visitor_confirmation = True
        self.email_settings.recipient_emails = []
        self.email_settings.save()
        with patch(
            "foyertech_cms.services.email_service.smtplib.SMTP", return_value=mock_smtp
        ):
            admin_res = send_contact_admin_notification(payload)
            visitor_res = send_contact_visitor_confirmation(payload)
        self.assertTrue(admin_res["success"])
        self.assertTrue(admin_res["skipped"])
        self.assertFalse(visitor_res["skipped"])
        self.assertTrue(visitor_res["success"])
        mock_smtp.send_message.assert_called_once()

    def test_smtp_exception_returns_error_dict_without_raising(self):
        payload = self._base_payload()
        with patch(
            "foyertech_cms.services.email_service.smtplib.SMTP",
            side_effect=smtplib.SMTPException("SMTP connection refused"),
        ):
            admin_res = send_contact_admin_notification(payload)
            visitor_res = send_contact_visitor_confirmation(payload)

        self.assertEqual(
            admin_res,
            {
                "success": False,
                "skipped": False,
                "reason": None,
                "error": "SMTP connection refused",
            },
        )
        self.assertEqual(
            visitor_res,
            {
                "success": False,
                "skipped": False,
                "reason": None,
                "error": "SMTP connection refused",
            },
        )

        # Missing active config also returns error dict without raising
        self.config.is_active = False
        self.config.save()
        admin_missing = send_contact_admin_notification(payload)
        visitor_missing = send_contact_visitor_confirmation(payload)
        self.assertFalse(admin_missing["success"])
        self.assertFalse(admin_missing["skipped"])
        self.assertIsNone(admin_missing["reason"])
        self.assertTrue(admin_missing["error"])
        self.assertFalse(visitor_missing["success"])
        self.assertFalse(visitor_missing["skipped"])
        self.assertIsNone(visitor_missing["reason"])
        self.assertTrue(visitor_missing["error"])
