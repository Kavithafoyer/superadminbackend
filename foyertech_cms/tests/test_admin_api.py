import os
import tempfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import requests

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from foyertech_cms.constants import MAX_UPLOAD_BYTES, PAGE_SLUGS
from foyertech_cms.models import (
    FoyertechEmailConfig,
    FoyertechEmailSettings,
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)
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


class FoyertechAdminContentApiTest(APITestCase):
    BASE = "/foyertech/foyertech-cms/admin"

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="cms_content_admin",
            email="content-admin@foyertech.com",
            password="StrongPassword123!",
            UserType="SuperAdmin",
        )
        self.partner = Partner.objects.create(
            Partner_Code="PARTNER_CONTENT_001",
            Legal_Name="Content Test Partner LLC",
            Primary_Email="content-partner@example.com",
        )
        self.partner_user = User.objects.create_user(
            username="content_partner_user",
            email="content-partneruser@example.com",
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

    def _create_media(self, suffix: str = "1") -> FoyertechMedia:
        return FoyertechMedia.objects.create(
            alt=f"Media {suffix}",
            filename=f"media-{suffix}.png",
            r2_key=f"foyertech/media-{suffix}.png",
            url=f"https://cdn.example.com/foyertech/media-{suffix}.png",
            mime_type="image/png",
            filesize=1024,
            width=640,
            height=480,
            created_by=self.admin_user,
            updated_by=self.admin_user,
        )

    def test_schemas_endpoint_returns_all_11_definitions(self):
        url = f"{self.BASE}/schemas/"

        self.client.credentials()
        self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)

        self._auth_partner()
        self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)

        self._auth_admin()
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(set(resp.data.keys()), {"pages", "service", "industry"})
        self.assertEqual(set(resp.data["pages"].keys()), set(PAGE_SLUGS))
        self.assertEqual(len(resp.data["pages"]), 11)
        self.assertEqual(resp.data["service"]["slug"], "service")
        self.assertEqual(resp.data["industry"]["slug"], "industry")

    def test_page_patch_merges_tabs_and_preserves_untouched_sections(self):
        poster = self._create_media("poster")
        page = FoyertechPage.objects.create(
            slug="home-page",
            title="Home Page",
            content={
                "hero": {
                    "headline": "Old Headline",
                    "subtitle": "Old subtitle",
                },
                "companyIntro": {
                    "headline": "Preserved Intro",
                    "closingLine": "Keep this untouched",
                },
            },
        )

        self._auth_admin()

        # List view omits heavy content and returns expected summary fields
        list_resp = self.client.get(f"{self.BASE}/pages/")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_resp.data), 1)
        self.assertEqual(
            set(list_resp.data[0].keys()),
            {"id", "slug", "title", "updated_at", "updated_by"},
        )

        # POST on list and DELETE on detail return 405
        self.assertEqual(
            self.client.post(f"{self.BASE}/pages/", {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(f"{self.BASE}/pages/home-page/").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        # Detail GET returns content + resolved_media
        detail_resp = self.client.get(f"{self.BASE}/pages/home-page/")
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data["resolved_media"], {})

        # PUT with incomplete content runs full validation (partial=False) and returns 400
        put_invalid = self.client.put(
            f"{self.BASE}/pages/home-page/",
            {"content": {"hero": {"headline": "Only Hero"}}},
            format="json",
        )
        self.assertEqual(put_invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("content", put_invalid.data)

        # PATCH with invalid field in submitted tab returns 400 with {"content": errors}
        patch_invalid = self.client.patch(
            f"{self.BASE}/pages/home-page/",
            {"content": {"hero": {"headline": "X" * 66}}},
            format="json",
        )
        self.assertEqual(patch_invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("content", patch_invalid.data)
        self.assertIn("hero.headline", patch_invalid.data["content"])

        # Valid PATCH merges top-level tabs, preserves companyIntro, resolves media, triggers revalidation
        with patch(
            "foyertech_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": ["global:home-page"], "error": None},
        ) as mock_reval:
            patch_resp = self.client.patch(
                f"{self.BASE}/pages/home-page/",
                {
                    "slug": "about-page",
                    "content": {
                        "hero": {
                            "headline": "New Hero Headline",
                            "poster": poster.id,
                        }
                    },
                },
                format="json",
            )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["slug"], "home-page")
        self.assertEqual(patch_resp.data["content"]["hero"]["headline"], "New Hero Headline")
        self.assertEqual(
            patch_resp.data["content"]["companyIntro"],
            {"headline": "Preserved Intro", "closingLine": "Keep this untouched"},
        )
        self.assertIn(str(poster.id), patch_resp.data["resolved_media"])
        self.assertEqual(patch_resp.data["updated_by"], self.admin_user.id)
        self.assertEqual(patch_resp.data["revalidation"]["triggered"], True)
        mock_reval.assert_called_once_with(["global:home-page"])

        page.refresh_from_db()
        self.assertEqual(page.content["companyIntro"]["headline"], "Preserved Intro")
        self.assertEqual(page.updated_by, self.admin_user)

        # Valid PUT replaces content wholesale and keeps existing title when omitted
        settings_page = FoyertechPage.objects.create(
            slug="site-settings",
            title="Site Settings",
            content={"brand": {"companyName": "Old Name"}, "social": {"linkedin": "https://old.example.com"}},
        )
        with patch(
            "foyertech_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": ["global:site-settings"], "error": None},
        ) as mock_put_reval:
            put_ok = self.client.put(
                f"{self.BASE}/pages/site-settings/",
                {"content": {"brand": {"companyName": "FoyerTech", "logo": poster.id}}},
                format="json",
            )
        self.assertEqual(put_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(put_ok.data["title"], "Site Settings")
        self.assertEqual(put_ok.data["content"], {"brand": {"companyName": "FoyerTech", "logo": poster.id}})
        self.assertNotIn("social", put_ok.data["content"])
        self.assertIn(str(poster.id), put_ok.data["resolved_media"])
        mock_put_reval.assert_called_once_with(["global:site-settings"])
        settings_page.refresh_from_db()
        self.assertEqual(settings_page.content, {"brand": {"companyName": "FoyerTech", "logo": poster.id}})

    def test_about_page_save_revalidates_both_about_and_careers_tags(self):
        about = FoyertechPage.objects.create(
            slug="about-page",
            title="About Us",
            content={"hero": {"headline": "Original"}},
        )
        self._auth_admin()

        with patch(
            "foyertech_cms.views.trigger_revalidation",
            return_value={
                "triggered": True,
                "tags": ["global:about-page", "global:careers-page"],
                "error": None,
            },
        ) as mock_reval:
            resp = self.client.patch(
                f"{self.BASE}/pages/about-page/",
                {"title": "About FoyerTech", "content": {"hero": {"headline": "Updated"}}},
                format="json",
            )

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["title"], "About FoyerTech")
        mock_reval.assert_called_once_with(["global:about-page", "global:careers-page"])
        about.refresh_from_db()
        self.assertEqual(about.title, "About FoyerTech")

    def test_revalidation_failure_does_not_rollback_save(self):
        contact = FoyertechPage.objects.create(
            slug="contact-page",
            title="Contact Us",
            content={"hero": {"headline": "Get in Touch"}},
        )
        self._auth_admin()

        with patch.dict(
            os.environ,
            {
                "FOYERTECH_REVALIDATE_URL": "https://foyertech.example.com/api/revalidate",
                "FOYERTECH_REVALIDATE_SECRET": "test-secret",
            },
            clear=False,
        ), patch(
            "foyertech_cms.services.revalidation.requests.post",
            side_effect=requests.Timeout("Timed out"),
        ):
            resp = self.client.patch(
                f"{self.BASE}/pages/contact-page/",
                {"content": {"hero": {"headline": "Talk To Our Team"}}},
                format="json",
            )

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["revalidation"]["triggered"], False)
        self.assertIn("Timed out", resp.data["revalidation"]["error"])
        contact.refresh_from_db()
        self.assertEqual(contact.content["hero"]["headline"], "Talk To Our Team")
        self.assertEqual(contact.updated_by, self.admin_user)

    def test_services_and_industries_are_update_only(self):
        hero_img = self._create_media("service-hero")
        svc_two = FoyertechService.objects.create(
            slug="custom-software-development",
            title="Custom Software Development",
            display_order=2,
            content={"hero": {"headline": "Custom"}},
        )
        svc_one = FoyertechService.objects.create(
            slug="ai-automation",
            title="AI & Intelligent Automation",
            display_order=1,
            content={"hero": {"headline": "AI", "heroImage": hero_img.id}},
        )
        ind_two = FoyertechIndustry.objects.create(
            slug="manufacturing",
            title="Manufacturing & Industrial",
            display_order=2,
            content={"hero": {"headline": "Mfg"}},
        )
        ind_one = FoyertechIndustry.objects.create(
            slug="education",
            title="Education",
            display_order=1,
            content={"hero": {"headline": "Edu"}},
        )

        protected_urls = [
            ("get", f"{self.BASE}/services/"),
            ("get", f"{self.BASE}/services/{svc_one.slug}/"),
            ("patch", f"{self.BASE}/services/{svc_one.slug}/"),
            ("get", f"{self.BASE}/industries/"),
            ("get", f"{self.BASE}/industries/{ind_one.slug}/"),
            ("patch", f"{self.BASE}/industries/{ind_one.slug}/"),
        ]
        self.client.credentials()
        for method, url in protected_urls:
            self.assertEqual(
                getattr(self.client, method)(url).status_code,
                status.HTTP_401_UNAUTHORIZED,
            )
        self._auth_partner()
        for method, url in protected_urls:
            self.assertEqual(
                getattr(self.client, method)(url).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        self._auth_admin()

        # Lists ordered by display_order and reject POST
        svc_list = self.client.get(f"{self.BASE}/services/")
        self.assertEqual(svc_list.status_code, status.HTTP_200_OK)
        self.assertEqual([s["slug"] for s in svc_list.data], [svc_one.slug, svc_two.slug])
        self.assertEqual(
            self.client.post(f"{self.BASE}/services/", {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        ind_list = self.client.get(f"{self.BASE}/industries/")
        self.assertEqual(ind_list.status_code, status.HTTP_200_OK)
        self.assertEqual([i["slug"] for i in ind_list.data], [ind_one.slug, ind_two.slug])
        self.assertEqual(
            self.client.post(f"{self.BASE}/industries/", {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        # Detail DELETE -> 405
        self.assertEqual(
            self.client.delete(f"{self.BASE}/services/{svc_one.slug}/").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.delete(f"{self.BASE}/industries/{ind_one.slug}/").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

        # Detail GET includes resolved_media
        svc_detail = self.client.get(f"{self.BASE}/services/{svc_one.slug}/")
        self.assertEqual(svc_detail.status_code, status.HTTP_200_OK)
        self.assertIn(str(hero_img.id), svc_detail.data["resolved_media"])

        # PUT invalid fails full validation with 400 {"content": ...}
        svc_put_bad = self.client.put(
            f"{self.BASE}/services/{svc_one.slug}/",
            {"content": {"theme": {"accent": "bad"}}},
            format="json",
        )
        self.assertEqual(svc_put_bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("content", svc_put_bad.data)

        # PATCH service updates title & merges content, keeps slug & display_order read-only, revalidates tags
        with patch(
            "foyertech_cms.views.trigger_revalidation",
            return_value={
                "triggered": True,
                "tags": ["collection:services", f"collection:services:{svc_one.slug}"],
                "error": None,
            },
        ) as mock_svc_reval:
            svc_patch = self.client.patch(
                f"{self.BASE}/services/{svc_one.slug}/",
                {
                    "title": "AI Automation Studio",
                    "slug": "hacked-slug",
                    "display_order": 99,
                    "content": {"theme": {"accent": "#2A9DF4"}},
                },
                format="json",
            )
        self.assertEqual(svc_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(svc_patch.data["title"], "AI Automation Studio")
        self.assertEqual(svc_patch.data["slug"], svc_one.slug)
        self.assertEqual(svc_patch.data["display_order"], 1)
        self.assertEqual(svc_patch.data["content"]["hero"]["headline"], "AI")
        self.assertEqual(svc_patch.data["content"]["theme"]["accent"], "#2A9DF4")
        mock_svc_reval.assert_called_once_with(
            ["collection:services", f"collection:services:{svc_one.slug}"]
        )

        # PATCH industry updates title & merges content, keeps slug & display_order read-only, revalidates tags
        with patch(
            "foyertech_cms.views.trigger_revalidation",
            return_value={
                "triggered": True,
                "tags": ["collection:industries", f"collection:industries:{ind_one.slug}"],
                "error": None,
            },
        ) as mock_ind_reval:
            ind_patch = self.client.patch(
                f"{self.BASE}/industries/{ind_one.slug}/",
                {
                    "title": "Education & EdTech",
                    "slug": "hacked-ind",
                    "display_order": 50,
                    "content": {"theme": {"accentColor": "#10B981"}},
                },
                format="json",
            )
        self.assertEqual(ind_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(ind_patch.data["title"], "Education & EdTech")
        self.assertEqual(ind_patch.data["slug"], ind_one.slug)
        self.assertEqual(ind_patch.data["display_order"], 1)
        self.assertEqual(ind_patch.data["content"]["hero"]["headline"], "Edu")
        self.assertEqual(ind_patch.data["content"]["theme"]["accentColor"], "#10B981")
        mock_ind_reval.assert_called_once_with(
            ["collection:industries", f"collection:industries:{ind_one.slug}"]
        )


class EmailSettingsAdminApiTests(APITestCase):
    URL = "/foyertech/foyertech-cms/admin/email-settings/"

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="email_settings_superadmin",
            email="settings-admin@foyertech.com",
            password="StrongPassword123!",
            UserType="SuperAdmin",
        )
        self.partner = Partner.objects.create(
            Partner_Code="PARTNER_SETTINGS_001",
            Legal_Name="Settings Test Partner LLC",
            Primary_Email="settings-partner@example.com",
        )
        self.partner_user = User.objects.create_user(
            username="settings_partner_user",
            email="settings-partneruser@example.com",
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

    def test_requires_superadmin_auth(self):
        self.client.credentials()
        for method in ("get", "put", "patch"):
            resp = getattr(self.client, method)(self.URL, {}, format="json")
            self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

        self._auth_partner()
        for method in ("get", "put", "patch"):
            resp = getattr(self.client, method)(self.URL, {}, format="json")
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_get_put_patch_and_recipient_validation(self):
        self._auth_admin()

        # GET creates solo with defaults
        get_resp = self.client.get(self.URL)
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(get_resp.data["id"], 1)
        self.assertTrue(get_resp.data["enabled"])
        self.assertTrue(get_resp.data["notify_contact"])
        self.assertTrue(get_resp.data["send_visitor_confirmation"])
        self.assertEqual(
            get_resp.data["recipient_emails"],
            ["info@foyertech.com", "karthik@foyertech.com"],
        )

        # PATCH normalizes & deduplicates recipient_emails in order
        patch_resp = self.client.patch(
            self.URL,
            {
                "recipient_emails": ["Sales@Foyertech.com ", "sales@foyertech.com"],
                "send_visitor_confirmation": False,
            },
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["recipient_emails"], ["sales@foyertech.com"])
        self.assertFalse(patch_resp.data["send_visitor_confirmation"])
        self.assertTrue(patch_resp.data["enabled"])
        self.assertEqual(patch_resp.data["updated_by"], self.admin_user.id)

        # PUT allows empty list [] and updates all flags
        put_resp = self.client.put(
            self.URL,
            {
                "enabled": False,
                "recipient_emails": [],
                "notify_contact": False,
                "send_visitor_confirmation": True,
            },
            format="json",
        )
        self.assertEqual(put_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(put_resp.data["enabled"])
        self.assertEqual(put_resp.data["recipient_emails"], [])
        self.assertFalse(put_resp.data["notify_contact"])
        self.assertTrue(put_resp.data["send_visitor_confirmation"])
        self.assertEqual(FoyertechEmailSettings.objects.count(), 1)

        # Invalid recipient_emails -> 400
        for bad_payload in (
            {"recipient_emails": ["not-an-email"]},
            {"recipient_emails": "sales@foyertech.com"},
            {"recipient_emails": [123]},
        ):
            bad_resp = self.client.patch(self.URL, bad_payload, format="json")
            self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("recipient_emails", bad_resp.data)
