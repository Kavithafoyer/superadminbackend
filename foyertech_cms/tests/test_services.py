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
from django.test import SimpleTestCase, override_settings
from PIL import Image

from foyertech_cms.constants import MAX_UPLOAD_BYTES
from foyertech_cms.models import FoyertechEmailConfig
from foyertech_cms.services.crypto import (
    decrypt_secret,
    encrypt_secret,
    is_encrypted_secret,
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
