import os
import tempfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from foyertech_cms.constants import MAX_UPLOAD_BYTES
from foyertech_cms.models import FoyertechEmailConfig, FoyertechMedia, FoyertechPage
from foyertech_cms.services.crypto import decrypt_secret, is_encrypted_secret
from partner.models import Partner

User = get_user_model()


def _make_png_bytes(width: int = 32, height: int = 16) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (width, height), color=(10, 120, 220)).save(buf, format="PNG")
    return buf.getvalue()


class AdminApiTests(APITestCase):
    BASE = "/foyertech/foyertech-cms/admin"

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="cms_superadmin",
            email="admin@foyertech.com",
            password="StrongPassword123!",
            UserType="SuperAdmin",
        )
        self.partner = Partner.objects.create(
            Partner_Code="PARTNER001",
            Legal_Name="Test Partner LLC",
            Primary_Email="partner@example.com",
        )
        self.partner_user = User.objects.create_user(
            username="partner_user",
            email="partneruser@example.com",
            password="StrongPassword123!",
            UserType="Admin",
            Partner_Id=self.partner,
        )
        self.admin_token = str(AccessToken.for_user(self.admin_user))
        self.partner_token = str(AccessToken.for_user(self.partner_user))

    def _auth_admin(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.admin_token}")

    def _auth_partner(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.partner_token}")

    def test_admin_endpoints_reject_unauthenticated_and_partner_users(self):
        media = FoyertechMedia.objects.create(
            alt="Existing media",
            filename="existing.png",
            r2_key="foyertech/existing.png",
            url="/media/foyertech/existing.png",
            mime_type="image/png",
            filesize=100,
        )
        email_cfg = FoyertechEmailConfig.objects.create(
            name="Primary",
            host="smtp.example.com",
            port=587,
            user="mailer@example.com",
            from_email="noreply@example.com",
        )

        endpoints = [
            ("get", f"{self.BASE}/media/"),
            ("post", f"{self.BASE}/media/"),
            ("get", f"{self.BASE}/media/{media.pk}/"),
            ("patch", f"{self.BASE}/media/{media.pk}/"),
            ("delete", f"{self.BASE}/media/{media.pk}/"),
            ("get", f"{self.BASE}/email-configs/"),
            ("post", f"{self.BASE}/email-configs/"),
            ("get", f"{self.BASE}/email-configs/{email_cfg.pk}/"),
            ("patch", f"{self.BASE}/email-configs/{email_cfg.pk}/"),
            ("delete", f"{self.BASE}/email-configs/{email_cfg.pk}/"),
            ("post", f"{self.BASE}/email-configs/{email_cfg.pk}/test/"),
        ]

        # Unauthenticated -> 401
        self.client.credentials()
        for method, url in endpoints:
            resp = getattr(self.client, method)(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_401_UNAUTHORIZED,
                f"Expected 401 for unauthenticated {method.upper()} {url}, got {resp.status_code}",
            )

        # Partner user -> 403
        self._auth_partner()
        for method, url in endpoints:
            resp = getattr(self.client, method)(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_403_FORBIDDEN,
                f"Expected 403 for partner {method.upper()} {url}, got {resp.status_code}",
            )

    def test_media_upload_list_update_alt_and_delete_guard(self):
        self._auth_admin()

        with tempfile.TemporaryDirectory() as tmp_dir, override_settings(
            MEDIA_ROOT=tmp_dir
        ), patch.dict(os.environ, {"FOYERTECH_R2_BUCKET": ""}, clear=False):
            # Missing file / alt -> 400
            resp = self.client.post(f"{self.BASE}/media/", {"alt": "No file"}, format="multipart")
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

            png_file = SimpleUploadedFile("hero.png", _make_png_bytes(40, 20), content_type="image/png")
            resp = self.client.post(f"{self.BASE}/media/", {"file": png_file}, format="multipart")
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

            # Oversized (> 50 MB limit) -> 400
            self.assertEqual(MAX_UPLOAD_BYTES, 50 * 1024 * 1024)
            oversized = SimpleUploadedFile("huge.bin", b"x" * 200, content_type="application/octet-stream")
            with patch("foyertech_cms.serializers.MAX_UPLOAD_BYTES", 100):
                resp = self.client.post(
                    f"{self.BASE}/media/",
                    {"file": oversized, "alt": "Too large"},
                    format="multipart",
                )
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

            # Valid upload -> 201
            valid_png = SimpleUploadedFile("hero-banner.png", _make_png_bytes(64, 32), content_type="image/png")
            resp = self.client.post(
                f"{self.BASE}/media/",
                {"file": valid_png, "alt": "Hero Banner"},
                format="multipart",
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
            media_id = resp.data["id"]
            self.assertEqual(resp.data["alt"], "Hero Banner")
            self.assertEqual(resp.data["mime_type"], "image/png")
            self.assertEqual(resp.data["width"], 64)
            self.assertEqual(resp.data["height"], 32)
            self.assertEqual(resp.data["created_by"], self.admin_user.id)
            self.assertEqual(resp.data["updated_by"], self.admin_user.id)

            uploaded_path = Path(tmp_dir) / resp.data["r2_key"]
            self.assertTrue(uploaded_path.is_file())

            # Second non-image file for filter tests
            pdf_file = SimpleUploadedFile("brochure.pdf", b"%PDF-1.4\n", content_type="application/pdf")
            resp_pdf = self.client.post(
                f"{self.BASE}/media/",
                {"file": pdf_file, "alt": "Company Brochure"},
                format="multipart",
            )
            self.assertEqual(resp_pdf.status_code, status.HTTP_201_CREATED)

            # List + search + mime_type filtering + pagination
            list_resp = self.client.get(f"{self.BASE}/media/")
            self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(list_resp.data["count"], 2)

            search_resp = self.client.get(f"{self.BASE}/media/?search=banner")
            self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(search_resp.data["count"], 1)
            self.assertEqual(search_resp.data["results"][0]["id"], media_id)

            mime_resp = self.client.get(f"{self.BASE}/media/?mime_type=image/")
            self.assertEqual(mime_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(mime_resp.data["count"], 1)
            self.assertEqual(mime_resp.data["results"][0]["id"], media_id)

            # Reference media from home-page
            FoyertechPage.objects.create(
                slug="home-page",
                title="Home Page",
                content={"hero": {"poster": media_id}},
            )

            # Detail includes referenced_by
            detail_resp = self.client.get(f"{self.BASE}/media/{media_id}/")
            self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(
                detail_resp.data["referenced_by"],
                [{"type": "page", "slug": "home-page", "tags": ["global:home-page"]}],
            )

            # PATCH alt triggers revalidation for ["global:home-page"]
            with patch(
                "foyertech_cms.views.trigger_revalidation",
                return_value={"triggered": True, "tags": ["global:home-page"], "error": None},
            ) as mock_reval:
                patch_resp = self.client.patch(
                    f"{self.BASE}/media/{media_id}/",
                    {"alt": "Updated Hero Poster"},
                    format="json",
                )
            self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(patch_resp.data["alt"], "Updated Hero Poster")
            self.assertEqual(patch_resp.data["revalidation"]["triggered"], True)
            mock_reval.assert_called_once_with(["global:home-page"])

            # DELETE without force -> 409 Conflict with referenced_by
            del_blocked = self.client.delete(f"{self.BASE}/media/{media_id}/")
            self.assertEqual(del_blocked.status_code, status.HTTP_409_CONFLICT)
            self.assertIn("referenced_by", del_blocked.data)
            self.assertEqual(del_blocked.data["referenced_by"][0]["slug"], "home-page")
            self.assertTrue(FoyertechMedia.objects.filter(pk=media_id).exists())
            self.assertTrue(uploaded_path.is_file())

            # DELETE with ?force=true -> 204 + delete_media_file + revalidation
            with patch("foyertech_cms.views.delete_media_file") as mock_del_file, patch(
                "foyertech_cms.views.trigger_revalidation",
                return_value={"triggered": True, "tags": ["global:home-page"], "error": None},
            ) as mock_reval_del:
                del_force = self.client.delete(f"{self.BASE}/media/{media_id}/?force=true")
            self.assertEqual(del_force.status_code, status.HTTP_204_NO_CONTENT)
            mock_del_file.assert_called_once_with(resp.data["r2_key"])
            mock_reval_del.assert_called_once_with(["global:home-page"])
            self.assertFalse(FoyertechMedia.objects.filter(pk=media_id).exists())

    def test_email_config_crud_hides_password_and_runs_test_endpoint(self):
        self._auth_admin()

        with patch.dict(os.environ, {"FOYERTECH_EMAIL_ENCRYPTION_KEY": "test-cms-key"}, clear=False):
            # Create -> hides password & sets has_password=True
            create_payload = {
                "name": "Transactional SMTP",
                "purpose": "notifications",
                "is_active": True,
                "is_default": True,
                "host": "smtp.example.com",
                "port": 587,
                "secure": False,
                "user": "mailer@example.com",
                "password": "super-secret-password",
                "from_name": "Foyertech",
                "from_email": "noreply@example.com",
                "reply_to": "support@example.com",
            }
            create_resp = self.client.post(
                f"{self.BASE}/email-configs/",
                create_payload,
                format="json",
            )
            self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
            cfg_id = create_resp.data["id"]
            self.assertTrue(create_resp.data["has_password"])
            self.assertNotIn("password", create_resp.data)
            self.assertNotIn("password_encrypted", create_resp.data)
            self.assertEqual(create_resp.data["created_by"], self.admin_user.id)

            cfg = FoyertechEmailConfig.objects.get(pk=cfg_id)
            self.assertTrue(is_encrypted_secret(cfg.password_encrypted))
            self.assertEqual(decrypt_secret(cfg.password_encrypted), "super-secret-password")
            original_ciphertext = cfg.password_encrypted

            # Create non-default config to verify ordering (-is_default, name)
            self.client.post(
                f"{self.BASE}/email-configs/",
                {
                    "name": "Alpha Secondary",
                    "purpose": "other",
                    "is_default": False,
                    "host": "smtp2.example.com",
                    "port": 465,
                    "secure": True,
                    "user": "alpha@example.com",
                    "from_email": "alpha@example.com",
                },
                format="json",
            )

            list_resp = self.client.get(f"{self.BASE}/email-configs/")
            self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
            self.assertEqual([item["name"] for item in list_resp.data], ["Transactional SMTP", "Alpha Secondary"])
            for item in list_resp.data:
                self.assertNotIn("password", item)
                self.assertNotIn("password_encrypted", item)

            # PATCH with empty password preserves password_encrypted
            patch_empty_resp = self.client.patch(
                f"{self.BASE}/email-configs/{cfg_id}/",
                {"from_name": "Foyertech Updated", "password": ""},
                format="json",
            )
            self.assertEqual(patch_empty_resp.status_code, status.HTTP_200_OK)
            self.assertTrue(patch_empty_resp.data["has_password"])
            self.assertNotIn("password", patch_empty_resp.data)
            self.assertNotIn("password_encrypted", patch_empty_resp.data)
            cfg.refresh_from_db()
            self.assertEqual(cfg.password_encrypted, original_ciphertext)
            self.assertEqual(cfg.from_name, "Foyertech Updated")

            # PUT without password preserves password_encrypted
            put_payload = {
                "name": "Transactional SMTP",
                "purpose": "notifications",
                "is_active": True,
                "is_default": True,
                "host": "smtp.example.com",
                "port": 587,
                "secure": False,
                "user": "mailer@example.com",
                "from_name": "Foyertech PUT",
                "from_email": "noreply@example.com",
                "reply_to": "support@example.com",
            }
            put_resp = self.client.put(
                f"{self.BASE}/email-configs/{cfg_id}/",
                put_payload,
                format="json",
            )
            self.assertEqual(put_resp.status_code, status.HTTP_200_OK)
            cfg.refresh_from_db()
            self.assertEqual(cfg.password_encrypted, original_ciphertext)

            # PATCH with new non-empty password re-encrypts
            patch_new_pw = self.client.patch(
                f"{self.BASE}/email-configs/{cfg_id}/",
                {"password": "rotated-password-999"},
                format="json",
            )
            self.assertEqual(patch_new_pw.status_code, status.HTTP_200_OK)
            cfg.refresh_from_db()
            self.assertNotEqual(cfg.password_encrypted, original_ciphertext)
            self.assertEqual(decrypt_secret(cfg.password_encrypted), "rotated-password-999")

            # Test email endpoint validation + success/failure
            bad_email_resp = self.client.post(
                f"{self.BASE}/email-configs/{cfg_id}/test/",
                {"to": "not-an-email"},
                format="json",
            )
            self.assertEqual(bad_email_resp.status_code, status.HTTP_400_BAD_REQUEST)

            with patch(
                "foyertech_cms.views.verify_and_send_test_email",
                return_value={"ok": True, "error": None},
            ) as mock_verify:
                ok_resp = self.client.post(
                    f"{self.BASE}/email-configs/{cfg_id}/test/",
                    {"to": "recipient@example.com"},
                    format="json",
                )
            self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(ok_resp.data, {"ok": True, "error": None})
            mock_verify.assert_called_once_with(cfg, "recipient@example.com")

            with patch(
                "foyertech_cms.views.verify_and_send_test_email",
                return_value={"ok": False, "error": "535 Authentication failed"},
            ):
                fail_resp = self.client.post(
                    f"{self.BASE}/email-configs/{cfg_id}/test/",
                    {"to": "recipient@example.com"},
                    format="json",
                )
            self.assertEqual(fail_resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(fail_resp.data, {"ok": False, "error": "535 Authentication failed"})
