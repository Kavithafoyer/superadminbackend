import json
import os
import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from foyertech_cms.constants import (
    INDUSTRY_SLUGS,
    INDUSTRY_TITLES,
    PAGE_SLUGS,
    PAGE_TITLES,
    SERVICE_SLUGS,
    SERVICE_TITLES,
)
from foyertech_cms.models import (
    FoyertechEmailConfig,
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)
from foyertech_cms.services.crypto import decrypt_secret, encrypt_secret


class SeedCommandTests(TestCase):
    def test_seed_command_is_idempotent_and_preserves_existing_content(self):
        call_command("seed_foyertech_cms")

        self.assertEqual(FoyertechPage.objects.count(), 9)
        self.assertEqual(FoyertechService.objects.count(), 6)
        self.assertEqual(FoyertechIndustry.objects.count(), 6)

        for slug in PAGE_SLUGS:
            page = FoyertechPage.objects.get(slug=slug)
            self.assertEqual(page.title, PAGE_TITLES[slug])
            self.assertEqual(page.content, {})

        for idx, slug in enumerate(SERVICE_SLUGS, start=1):
            service = FoyertechService.objects.get(slug=slug)
            self.assertEqual(service.title, SERVICE_TITLES[slug])
            self.assertEqual(service.display_order, idx)
            self.assertEqual(service.content, {})

        for idx, slug in enumerate(INDUSTRY_SLUGS, start=1):
            industry = FoyertechIndustry.objects.get(slug=slug)
            self.assertEqual(industry.title, INDUSTRY_TITLES[slug])
            self.assertEqual(industry.display_order, idx)
            self.assertEqual(industry.content, {})

        # Edit existing content and title/order; re-running without --reset preserves them
        home_page = FoyertechPage.objects.get(slug="home-page")
        home_page.title = "Custom Home Title"
        home_page.content = {"hero": {"headline": "Preserved Headline"}}
        home_page.save()

        ai_service = FoyertechService.objects.get(slug="ai-automation")
        ai_service.display_order = 99
        ai_service.content = {"hero": {"headline": "Preserved Service"}}
        ai_service.save()

        call_command("seed_foyertech_cms")

        self.assertEqual(FoyertechPage.objects.count(), 9)
        self.assertEqual(FoyertechService.objects.count(), 6)
        self.assertEqual(FoyertechIndustry.objects.count(), 6)

        home_page.refresh_from_db()
        self.assertEqual(home_page.title, "Custom Home Title")
        self.assertEqual(home_page.content, {"hero": {"headline": "Preserved Headline"}})

        ai_service.refresh_from_db()
        self.assertEqual(ai_service.display_order, 99)
        self.assertEqual(ai_service.content, {"hero": {"headline": "Preserved Service"}})

        # Running with --reset restores empty content and canonical titles/display_order
        call_command("seed_foyertech_cms", reset=True)

        home_page.refresh_from_db()
        self.assertEqual(home_page.title, PAGE_TITLES["home-page"])
        self.assertEqual(home_page.content, {})

        ai_service.refresh_from_db()
        self.assertEqual(ai_service.title, SERVICE_TITLES["ai-automation"])
        self.assertEqual(ai_service.display_order, 1)
        self.assertEqual(ai_service.content, {})


class ImportPayloadCommandTests(TestCase):
    def test_import_command_remaps_media_ids_and_reencrypts_email_passwords(self):
        old_encrypted = encrypt_secret("super-secret-smtp-pass", key_material="payload-old-key")
        payload = {
            "media": [
                {
                    "id": 77,
                    "r2_key": "foyertech/hero-poster.png",
                    "url": "https://cdn.example.com/hero-poster.png",
                    "filename": "hero-poster.png",
                    "alt": "Hero poster",
                    "mimeType": "image/png",
                    "filesize": 12345,
                    "width": 1920,
                    "height": 1080,
                }
            ],
            "pages": {
                "home-page": {
                    "title": "Home Page",
                    "content": {
                        "hero": {
                            "headline": "Build Future Software",
                            "poster": 77,
                            "video": 9999,
                        },
                        "industries": {
                            "industries": [
                                {"title": "Education", "image": 77},
                                {"title": "Retail", "image": {"id": 8888}},
                            ]
                        },
                    },
                },
                "unknown-page-slug": {
                    "title": "Should Be Ignored",
                    "content": {},
                },
            },
            "services": [
                {
                    "slug": "ai-automation",
                    "title": "AI & Intelligent Automation",
                    "display_order": 1,
                    "content": {
                        "hero": {
                            "headline": "AI Systems",
                            "heroImage": {"id": 77, "url": "https://old.example/77.png"},
                        }
                    },
                }
            ],
            "industries": [
                {
                    "slug": "education",
                    "title": "Education",
                    "displayOrder": 1,
                    "content": {
                        "hero": {
                            "headline": "EdTech Platforms",
                            "heroImage": 77,
                        }
                    },
                }
            ],
            "email_configs": [
                {
                    "name": "Primary SMTP",
                    "purpose": "default",
                    "isActive": True,
                    "isDefault": True,
                    "host": "smtp.example.com",
                    "port": 587,
                    "secure": False,
                    "user": "mailer@example.com",
                    "passwordEncrypted": old_encrypted,
                    "fromName": "Foyertech",
                    "fromEmail": "noreply@example.com",
                    "replyTo": "support@example.com",
                },
                {
                    "name": "Plaintext SMTP",
                    "purpose": "notifications",
                    "host": "smtp2.example.com",
                    "port": 465,
                    "secure": True,
                    "user": "notify@example.com",
                    "password": "plain-smtp-password",
                    "fromEmail": "notify@example.com",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "payload-export.json"
            json_path.write_text(json.dumps(payload), encoding="utf-8")

            stderr = StringIO()
            with patch.dict(
                os.environ,
                {"FOYERTECH_EMAIL_ENCRYPTION_KEY": "new-foyertech-django-key"},
                clear=False,
            ):
                call_command(
                    "import_foyertech_payload",
                    source_json=str(json_path),
                    payload_encryption_key="payload-old-key",
                    stderr=stderr,
                )

                new_media = FoyertechMedia.objects.get(legacy_payload_id=77)
                self.assertEqual(new_media.r2_key, "foyertech/hero-poster.png")
                self.assertEqual(new_media.mime_type, "image/png")
                self.assertEqual(new_media.filesize, 12345)
                self.assertEqual(new_media.width, 1920)
                self.assertEqual(new_media.height, 1080)

                home_page = FoyertechPage.objects.get(slug="home-page")
                self.assertEqual(home_page.content["hero"]["poster"], new_media.id)
                self.assertIsNone(home_page.content["hero"]["video"])
                self.assertEqual(
                    home_page.content["industries"]["industries"][0]["image"],
                    new_media.id,
                )
                self.assertIsNone(home_page.content["industries"]["industries"][1]["image"])
                self.assertFalse(FoyertechPage.objects.filter(slug="unknown-page-slug").exists())
                self.assertIn("unknown-page-slug", stderr.getvalue())

                service = FoyertechService.objects.get(slug="ai-automation")
                self.assertEqual(service.content["hero"]["heroImage"], new_media.id)

                industry = FoyertechIndustry.objects.get(slug="education")
                self.assertEqual(industry.content["hero"]["heroImage"], new_media.id)

                email_cfg = FoyertechEmailConfig.objects.get(name="Primary SMTP")
                self.assertEqual(
                    decrypt_secret(email_cfg.password_encrypted),
                    "super-secret-smtp-pass",
                )
                with self.assertRaises(ValueError):
                    decrypt_secret(email_cfg.password_encrypted, key_material="payload-old-key")

                plain_cfg = FoyertechEmailConfig.objects.get(name="Plaintext SMTP")
                self.assertEqual(
                    decrypt_secret(plain_cfg.password_encrypted),
                    "plain-smtp-password",
                )

    def test_import_command_missing_file_raises_command_error(self):
        with self.assertRaises(CommandError) as ctx:
            call_command("import_foyertech_payload", source_json="/nonexistent/payload.json")
        self.assertIn("does not exist", str(ctx.exception))

    def test_import_command_list_pages_and_media_upsert_idempotency(self):
        existing_media = FoyertechMedia.objects.create(
            legacy_payload_id=55,
            r2_key="foyertech/logo.svg",
            url="https://cdn.example.com/old-logo.svg",
            filename="logo.svg",
            alt="Old Alt",
            mime_type="image/svg+xml",
            filesize=512,
        )
        payload = {
            "media": [
                {
                    "id": 55,
                    "r2_key": "foyertech/logo.svg",
                    "url": "https://cdn.example.com/new-logo.svg",
                    "filename": "logo.svg",
                    "alt": "Updated Alt",
                    "mime_type": "image/svg+xml",
                    "filesize": 1024,
                }
            ],
            "pages": [
                {
                    "slug": "site-settings",
                    "title": "Site Settings",
                    "content": {
                        "brand": {"logo": 55},
                    },
                }
            ],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "list-pages.json"
            json_path.write_text(json.dumps(payload), encoding="utf-8")

            call_command("import_foyertech_payload", source_json=str(json_path))

        self.assertEqual(FoyertechMedia.objects.filter(legacy_payload_id=55).count(), 1)
        existing_media.refresh_from_db()
        self.assertEqual(existing_media.url, "https://cdn.example.com/new-logo.svg")
        self.assertEqual(existing_media.alt, "Updated Alt")
        self.assertEqual(existing_media.filesize, 1024)

        site_settings = FoyertechPage.objects.get(slug="site-settings")
        self.assertEqual(site_settings.content["brand"]["logo"], existing_media.id)
