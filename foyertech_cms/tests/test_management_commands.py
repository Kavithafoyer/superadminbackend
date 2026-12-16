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
from foyertech_cms.schemas import (
    INDUSTRY_SCHEMA,
    SERVICE_SCHEMA,
    get_page_schema,
    validate_content,
)
from foyertech_cms.services.crypto import decrypt_secret, encrypt_secret


class SeedCommandTests(TestCase):
    def test_seed_command_is_idempotent_and_preserves_existing_content(self):
        call_command("seed_foyertech_cms")

        self.assertEqual(FoyertechPage.objects.count(), 11)
        self.assertEqual(FoyertechService.objects.count(), 6)
        self.assertEqual(FoyertechIndustry.objects.count(), 6)

        from foyertech_cms.legal_defaults import LEGAL_PAGE_DEFAULTS

        for slug in PAGE_SLUGS:
            page = FoyertechPage.objects.get(slug=slug)
            self.assertEqual(page.title, PAGE_TITLES[slug])
            if slug in LEGAL_PAGE_DEFAULTS:
                self.assertEqual(page.content, LEGAL_PAGE_DEFAULTS[slug])
                self.assertEqual(validate_content(get_page_schema(slug), page.content), {})
            else:
                self.assertEqual(page.content, {})

        privacy_json = json.dumps(LEGAL_PAGE_DEFAULTS["privacy-policy-page"])
        self.assertNotIn("G-Z34RBEZWMM", privacy_json)
        self.assertNotIn("generate_lead", privacy_json)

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

        self.assertEqual(FoyertechPage.objects.count(), 11)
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


class UpdateFoyertechSeoBatch1CommandTests(TestCase):
    CONTENT_PAGE_SLUGS = tuple(
        slug
        for slug in PAGE_SLUGS
        if slug not in {"site-settings", "privacy-policy-page", "terms-of-service-page"}
    )

    def _seed_custom_content(self) -> None:
        call_command("seed_foyertech_cms")

        home_page = FoyertechPage.objects.get(slug="home-page")
        home_page.content = {
            "hero": {"headline": "Preserved Headline"},
            "seo": {
                "metaTitle": "Old Home Title",
                "metaDescription": "Old Home Description",
            },
        }
        home_page.save()

        about_page = FoyertechPage.objects.get(slug="about-page")
        about_page.content = {
            "hero": {"headline": "About Hero"},
            "seo": {
                "title": "Old About Title",
                "description": "Old About Description",
                "keywords": [{"keyword": "foyertech"}],
            },
        }
        about_page.save()

        industries_page = FoyertechPage.objects.get(slug="industries-page")
        industries_page.content = {
            "hero": {"headline": "Industries Hero"},
            "seo": {
                "title": "Old Industries Title",
                "description": "Explore industry-specific software for finance and IT.",
                "primaryKeyword": "industry software",
            },
        }
        industries_page.save()

        pegatto_page = FoyertechPage.objects.get(slug="pegatto-page")
        pegatto_page.content = {
            "hero": {"headline": "Pegatto Hero"},
            "seo": {
                "title": "Old Pegatto Title",
                "description": "Old Pegatto Description",
            },
        }
        pegatto_page.save()

        site_settings = FoyertechPage.objects.get(slug="site-settings")
        site_settings.content = {"brand": {"companyName": "Foyer Technology"}}
        site_settings.save()

        ai_service = FoyertechService.objects.get(slug="ai-automation")
        ai_service.content = {
            "hero": {"headline": "AI Hero"},
            "seo": {
                "title": "Old AI Title",
                "description": "Old AI Description",
                "primaryKeyword": "ai automation",
            },
        }
        ai_service.save()

        education = FoyertechIndustry.objects.get(slug="education")
        education.content = {
            "hero": {
                "headline": "Edu Hero",
                "secondaryCta": {"label": "Call Us", "href": "tel:+919962054567"},
            },
            "ctaBanner": {
                "description": "Reach us at +91 99620 54567 for a live demo.",
            },
            "faq": {
                "items": [
                    {
                        "question": "How do we reach support?",
                        "answer": "Call +91 99620 54567 or tel:+919962054567.",
                    }
                ]
            },
            "seo": {
                "title": "Old Education Title",
                "description": "Old Education Description",
                "primaryKeyword": "education erp",
            },
        }
        education.save()

    def test_update_foyertech_seo_batch1_updates_all_20_docs_and_preserves_content(self):
        self._seed_custom_content()

        stdout = StringIO()
        call_command("update_foyertech_seo_batch1", stdout=stdout)

        home_page = FoyertechPage.objects.get(slug="home-page")
        self.assertEqual(home_page.content["hero"]["headline"], "Preserved Headline")
        self.assertEqual(
            home_page.content["seo"],
            {
                "metaTitle": "Foyer Technology | AI Automation & Custom Software",
                "metaDescription": (
                    "Established in 2011 in Chennai, Foyer Technology builds AI automation, "
                    "custom software, QA testing, and SaaS platforms including Pegatto and Qintra."
                ),
            },
        )

        about_page = FoyertechPage.objects.get(slug="about-page")
        self.assertEqual(about_page.content["hero"]["headline"], "About Hero")
        self.assertEqual(about_page.content["seo"]["keywords"], [{"keyword": "foyertech"}])

        industries_page = FoyertechPage.objects.get(slug="industries-page")
        self.assertEqual(industries_page.content["hero"]["headline"], "Industries Hero")
        self.assertIn("HR and workforce", industries_page.content["seo"]["description"])
        self.assertNotIn("finance", industries_page.content["seo"]["description"].lower())
        self.assertEqual(
            industries_page.content["seo"]["primaryKeyword"], "industry software"
        )

        pegatto_page = FoyertechPage.objects.get(slug="pegatto-page")
        self.assertEqual(pegatto_page.content["hero"]["headline"], "Pegatto Hero")
        self.assertEqual(
            pegatto_page.content["seo"]["title"],
            "Pegatto Business Automation Suite | Foyer Technology",
        )
        self.assertEqual(len(pegatto_page.content["seo"]["description"]), 153)
        self.assertNotIn("pageUrl", pegatto_page.content["seo"])
        self.assertNotIn("canonicalUrl", pegatto_page.content["seo"])

        site_settings = FoyertechPage.objects.get(slug="site-settings")
        self.assertEqual(
            site_settings.content, {"brand": {"companyName": "Foyer Technology"}}
        )

        ai_service = FoyertechService.objects.get(slug="ai-automation")
        self.assertEqual(ai_service.content["hero"]["headline"], "AI Hero")
        self.assertEqual(ai_service.content["seo"]["primaryKeyword"], "ai automation")

        education = FoyertechIndustry.objects.get(slug="education")
        self.assertEqual(education.content["hero"]["headline"], "Edu Hero")
        self.assertEqual(
            education.content["hero"]["secondaryCta"]["href"], "tel:+919840954469"
        )
        self.assertEqual(
            education.content["ctaBanner"]["description"],
            "Reach us at +91 98409 54469 for a live demo.",
        )
        self.assertEqual(
            education.content["faq"]["items"][0]["answer"],
            "Call +91 98409 54469 or tel:+919840954469.",
        )
        self.assertEqual(education.content["seo"]["primaryKeyword"], "education erp")
        education_serialized = json.dumps(education.content)
        self.assertNotIn("+91 99620 54567", education_serialized)
        self.assertNotIn("tel:+919962054567", education_serialized)

        for slug in self.CONTENT_PAGE_SLUGS:
            page = FoyertechPage.objects.get(slug=slug)
            seo = page.content.get("seo", {})
            if slug == "home-page":
                title_val = seo.get("metaTitle", "")
                desc_val = seo.get("metaDescription", "")
            else:
                title_val = seo.get("title", "")
                desc_val = seo.get("description", "")
            self.assertLessEqual(len(title_val), 60, f"{slug} title too long")
            self.assertGreaterEqual(len(desc_val), 140, f"{slug} desc too short")
            self.assertLessEqual(len(desc_val), 158, f"{slug} desc too long")
            self.assertEqual(
                validate_content(get_page_schema(slug), page.content, partial=True),
                {},
                f"{slug} failed schema validation",
            )

        for slug in SERVICE_SLUGS:
            service = FoyertechService.objects.get(slug=slug)
            seo = service.content.get("seo", {})
            self.assertLessEqual(len(seo.get("title", "")), 60, f"{slug} title too long")
            self.assertGreaterEqual(len(seo.get("description", "")), 140)
            self.assertLessEqual(len(seo.get("description", "")), 158)
            self.assertEqual(
                validate_content(SERVICE_SCHEMA, service.content, partial=True),
                {},
                f"{slug} failed schema validation",
            )

        for slug in INDUSTRY_SLUGS:
            industry = FoyertechIndustry.objects.get(slug=slug)
            seo = industry.content.get("seo", {})
            self.assertLessEqual(len(seo.get("title", "")), 60, f"{slug} title too long")
            self.assertGreaterEqual(len(seo.get("description", "")), 140)
            self.assertLessEqual(len(seo.get("description", "")), 158)
            self.assertEqual(
                validate_content(INDUSTRY_SCHEMA, industry.content, partial=True),
                {},
                f"{slug} failed schema validation",
            )

        # Snapshot all 20 content docs and verify re-running is idempotent
        snapshot_before = {
            **{
                f"page:{p.slug}": p.content
                for p in FoyertechPage.objects.filter(slug__in=self.CONTENT_PAGE_SLUGS)
            },
            **{f"service:{s.slug}": s.content for s in FoyertechService.objects.all()},
            **{f"industry:{i.slug}": i.content for i in FoyertechIndustry.objects.all()},
        }
        stdout_second = StringIO()
        call_command("update_foyertech_seo_batch1", stdout=stdout_second)
        snapshot_after = {
            **{
                f"page:{p.slug}": p.content
                for p in FoyertechPage.objects.filter(slug__in=self.CONTENT_PAGE_SLUGS)
            },
            **{f"service:{s.slug}": s.content for s in FoyertechService.objects.all()},
            **{f"industry:{i.slug}": i.content for i in FoyertechIndustry.objects.all()},
        }
        self.assertEqual(snapshot_before, snapshot_after)

    def test_update_foyertech_seo_batch1_dry_run_makes_no_db_writes(self):
        self._seed_custom_content()

        before_pages = {
            p.slug: (p.content, p.updated_at) for p in FoyertechPage.objects.all()
        }
        before_services = {
            s.slug: (s.content, s.updated_at) for s in FoyertechService.objects.all()
        }
        before_industries = {
            i.slug: (i.content, i.updated_at) for i in FoyertechIndustry.objects.all()
        }

        stdout = StringIO()
        call_command("update_foyertech_seo_batch1", dry_run=True, stdout=stdout)

        for page in FoyertechPage.objects.all():
            self.assertEqual(page.content, before_pages[page.slug][0])
            self.assertEqual(page.updated_at, before_pages[page.slug][1])

        for service in FoyertechService.objects.all():
            self.assertEqual(service.content, before_services[service.slug][0])
            self.assertEqual(service.updated_at, before_services[service.slug][1])

        for industry in FoyertechIndustry.objects.all():
            self.assertEqual(industry.content, before_industries[industry.slug][0])
            self.assertEqual(industry.updated_at, before_industries[industry.slug][1])

        self.assertIn("dry-run", stdout.getvalue().lower())

    def test_update_foyertech_seo_batch1_rolls_back_on_validation_error(self):
        self._seed_custom_content()

        # Corrupt an industry document so validate_content(..., partial=True) fails late
        # in the batch (hero.headline maxLength is 60).
        it_industry = FoyertechIndustry.objects.get(slug="it-technology")
        it_industry.content = {"hero": {"headline": "X" * 61}}
        it_industry.save()

        with self.assertRaises(CommandError) as ctx:
            call_command("update_foyertech_seo_batch1", stdout=StringIO())
        self.assertIn("Schema validation failed", str(ctx.exception))

        # Earlier document (home-page) must remain untouched due to transaction.atomic().
        home_page = FoyertechPage.objects.get(slug="home-page")
        self.assertEqual(home_page.content["seo"]["metaTitle"], "Old Home Title")


class OptimizeFoyertechMediaBatch2CommandTests(TestCase):
    def _make_jpeg_bytes(self, width=600, height=400, orientation: int | None = None) -> bytes:
        from io import BytesIO
        from PIL import Image

        img = Image.new("RGB", (width, height), color=(24, 27, 34))
        exif = img.getexif()
        if orientation is not None:
            exif[274] = orientation  # Orientation tag (6 = rotate 270 CW / 90 CCW -> portrait)
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=90, exif=exif)
        return buf.getvalue()

    def test_convert_image_to_webp_applies_exif_transpose_and_caps_dimensions(self):
        from io import BytesIO
        from PIL import Image
        from foyertech_cms.management.commands.optimize_foyertech_media_batch2 import (
            convert_image_to_webp,
        )

        # Raw 600x400 with EXIF Orientation=6 represents a 400x600 portrait photo
        raw_jpeg = self._make_jpeg_bytes(width=600, height=400, orientation=6)
        webp_bytes, out_w, out_h = convert_image_to_webp(raw_jpeg, max_width=200, max_height=300, quality=82)

        with Image.open(BytesIO(webp_bytes)) as out_img:
            self.assertEqual(out_img.format, "WEBP")
            self.assertEqual(out_img.size, (out_w, out_h))
        self.assertLessEqual(out_w, 200)
        self.assertEqual(out_h, 300)
        self.assertLess(out_w, out_h)  # Portrait preserved, not sideways

    def test_dry_run_makes_zero_db_r2_or_revalidation_calls(self):
        from unittest.mock import MagicMock

        call_command("seed_foyertech_cms")
        founder = FoyertechMedia.objects.create(
            filename="founder.png",
            alt="Founder portrait",
            r2_key="media/founder.png",
            url="https://cdn.example.test/media/founder.png",
            mime_type="image/jpeg",
            filesize=14_805_744,
            width=4000,
            height=6000,
        )
        home = FoyertechPage.objects.get(slug="home-page")
        home.content = {"hero": {"video": None, "headline": "Test"}}
        home.save()

        mock_client = MagicMock()
        with tempfile.TemporaryDirectory() as tmpdir:
            pub = Path(tmpdir)
            (pub / "assets" / "about").mkdir(parents=True)
            (pub / "assets" / "about" / "founder.png").write_bytes(self._make_jpeg_bytes())
            (pub / "assets" / "videos").mkdir(parents=True)
            (pub / "assets" / "videos" / "foyerintro.mp4").write_bytes(b"0" * 3_000_000)

            with patch(
                "foyertech_cms.management.commands.optimize_foyertech_media_batch2._get_r2_client_and_bucket",
                return_value=(mock_client, "foyertech-bucket"),
            ), patch(
                "foyertech_cms.management.commands.optimize_foyertech_media_batch2.trigger_revalidation"
            ) as mock_reval:
                out = StringIO()
                call_command(
                    "optimize_foyertech_media_batch2",
                    dry_run=True,
                    foyertech_public_dir=str(pub),
                    stdout=out,
                )

        founder.refresh_from_db()
        self.assertEqual(founder.filename, "founder.png")
        self.assertEqual(founder.mime_type, "image/jpeg")
        home.refresh_from_db()
        self.assertIsNone(home.content["hero"]["video"])
        mock_client.put_object.assert_not_called()
        mock_client.copy_object.assert_not_called()
        mock_client.delete_object.assert_not_called()
        mock_reval.assert_not_called()
        self.assertIn("dry-run", out.getvalue().lower())

    def test_updates_in_place_retains_old_r2_keys_revalidates_and_is_idempotent(self):
        from unittest.mock import MagicMock

        call_command("seed_foyertech_cms")
        # Clear legal pages so command proves it seeds empty legal pages too
        FoyertechPage.objects.filter(slug__in=["privacy-policy-page", "terms-of-service-page"]).update(content={})

        founder = FoyertechMedia.objects.create(
            filename="founder.png",
            alt="Founder portrait",
            r2_key="media/founder.png",
            url="https://cdn.example.test/media/founder.png",
            mime_type="image/jpeg",
            filesize=14_805_744,
            width=4000,
            height=6000,
        )
        unchanged_logo = FoyertechMedia.objects.create(
            filename="logo.png",
            alt="Logo",
            r2_key="media/logo.png",
            url="https://cdn.example.test/media/logo.png",
            mime_type="image/png",
            filesize=10_788,
            width=680,
            height=214,
        )
        about = FoyertechPage.objects.get(slug="about-page")
        about.content = {"leadership": {"founder": {"image": founder.id}}}
        about.save()
        home = FoyertechPage.objects.get(slug="home-page")
        home.content = {"hero": {"video": None, "headline": "Hero"}}
        home.save()

        mock_client = MagicMock()
        with tempfile.TemporaryDirectory() as tmpdir:
            pub = Path(tmpdir)
            (pub / "assets" / "about").mkdir(parents=True)
            (pub / "assets" / "about" / "founder.png").write_bytes(self._make_jpeg_bytes(600, 900))
            (pub / "assets" / "videos").mkdir(parents=True)
            (pub / "assets" / "videos" / "foyerintro.mp4").write_bytes(b"mp4-optimized-bytes" * 100)

            with patch.dict(
                os.environ,
                {"FOYERTECH_R2_PUBLIC_URL": "https://cdn.example.test", "FOYERTECH_R2_PREFIX": "media"},
                clear=False,
            ), patch(
                "foyertech_cms.management.commands.optimize_foyertech_media_batch2._get_r2_client_and_bucket",
                return_value=(mock_client, "foyertech-bucket"),
            ), patch(
                "foyertech_cms.management.commands.optimize_foyertech_media_batch2.trigger_revalidation",
                return_value={"triggered": True, "tags": [], "error": None},
            ) as mock_reval:
                call_command(
                    "optimize_foyertech_media_batch2",
                    foyertech_public_dir=str(pub),
                    stdout=StringIO(),
                )

                founder.refresh_from_db()
                self.assertEqual(founder.id, about.content["leadership"]["founder"]["image"])
                self.assertEqual(founder.mime_type, "image/webp")
                self.assertTrue(founder.filename.endswith("founder.webp"))
                self.assertNotEqual(founder.r2_key, "media/founder.png")

                home.refresh_from_db()
                video_id = home.content["hero"]["video"]
                self.assertIsInstance(video_id, int)
                video_row = FoyertechMedia.objects.get(pk=video_id)
                self.assertEqual(video_row.mime_type, "video/mp4")

                # Old R2 keys MUST be retained by default (no delete_object call)
                mock_client.delete_object.assert_not_called()
                # Every put_object call must set immutable CacheControl
                for call in mock_client.put_object.call_args_list:
                    self.assertEqual(call.kwargs["CacheControl"], "public, max-age=31536000, immutable")
                # Unchanged R2 objects get CacheControl backfilled via copy_object
                copy_keys = [c.kwargs["Key"] for c in mock_client.copy_object.call_args_list]
                self.assertIn(unchanged_logo.r2_key, copy_keys)

                # Revalidation triggered with home, about, and legal page tags
                mock_reval.assert_called_once()
                reval_tags = set(mock_reval.call_args[0][0])
                self.assertTrue(
                    {"global:home-page", "global:about-page", "global:privacy-policy-page", "global:terms-of-service-page"}.issubset(reval_tags)
                )

                # Second run is idempotent (0 new put_object calls)
                mock_client.put_object.reset_mock()
                call_command(
                    "optimize_foyertech_media_batch2",
                    foyertech_public_dir=str(pub),
                    stdout=StringIO(),
                )
                mock_client.put_object.assert_not_called()

    def test_isolates_revalidation_failure_without_rolling_back_db(self):
        from unittest.mock import MagicMock

        call_command("seed_foyertech_cms")
        home = FoyertechPage.objects.get(slug="home-page")
        home.content = {"hero": {"video": None}}
        home.save()

        mock_client = MagicMock()
        with tempfile.TemporaryDirectory() as tmpdir:
            pub = Path(tmpdir)
            (pub / "assets" / "videos").mkdir(parents=True)
            (pub / "assets" / "videos" / "foyerintro.mp4").write_bytes(b"small-mp4" * 50)

            with patch.dict(
                os.environ,
                {"FOYERTECH_R2_PUBLIC_URL": "https://cdn.example.test", "FOYERTECH_R2_PREFIX": "media"},
                clear=False,
            ), patch(
                "foyertech_cms.management.commands.optimize_foyertech_media_batch2._get_r2_client_and_bucket",
                return_value=(mock_client, "foyertech-bucket"),
            ), patch(
                "foyertech_cms.management.commands.optimize_foyertech_media_batch2.trigger_revalidation",
                return_value={"triggered": False, "tags": ["global:home-page"], "error": "HTTP 502"},
            ):
                stderr = StringIO()
                call_command(
                    "optimize_foyertech_media_batch2",
                    foyertech_public_dir=str(pub),
                    stdout=StringIO(),
                    stderr=stderr,
                )

        home.refresh_from_db()
        self.assertIsInstance(home.content["hero"]["video"], int)
        self.assertIn("502", stderr.getvalue())

    def test_preflight_missing_video_fails_before_mutating_images_or_r2(self):
        from unittest.mock import MagicMock

        call_command("seed_foyertech_cms")
        founder = FoyertechMedia.objects.create(
            filename="founder.png",
            alt="Founder portrait",
            r2_key="media/founder.png",
            url="https://cdn.example.test/media/founder.png",
            mime_type="image/jpeg",
            filesize=14_805_744,
            width=4000,
            height=6000,
        )
        home = FoyertechPage.objects.get(slug="home-page")
        home.content = {"hero": {"video": None}}
        home.save()

        mock_client = MagicMock()
        with tempfile.TemporaryDirectory() as tmpdir:
            pub = Path(tmpdir)
            (pub / "assets" / "about").mkdir(parents=True)
            (pub / "assets" / "about" / "founder.png").write_bytes(self._make_jpeg_bytes(400, 600))
            # Deliberately omit assets/videos/foyerintro.mp4

            with patch(
                "foyertech_cms.management.commands.optimize_foyertech_media_batch2._get_r2_client_and_bucket",
                return_value=(mock_client, "foyertech-bucket"),
            ):
                with self.assertRaises(CommandError):
                    call_command(
                        "optimize_foyertech_media_batch2",
                        foyertech_public_dir=str(pub),
                        stdout=StringIO(),
                    )

        founder.refresh_from_db()
        self.assertEqual(founder.filename, "founder.png")
        mock_client.put_object.assert_not_called()

    def test_copy_object_error_does_not_abort_legal_seeding_or_revalidation(self):
        from unittest.mock import MagicMock
        from botocore.exceptions import ClientError

        call_command("seed_foyertech_cms")
        FoyertechPage.objects.filter(slug__in=["privacy-policy-page", "terms-of-service-page"]).update(content={})
        missing_obj = FoyertechMedia.objects.create(
            filename="missing.png",
            alt="Missing",
            r2_key="media/missing.png",
            url="https://cdn.example.test/media/missing.png",
            mime_type="image/png",
            filesize=1000,
        )
        healthy_obj = FoyertechMedia.objects.create(
            filename="healthy.png",
            alt="Healthy",
            r2_key="media/healthy.png",
            url="https://cdn.example.test/media/healthy.png",
            mime_type="image/png",
            filesize=1000,
        )
        home = FoyertechPage.objects.get(slug="home-page")
        home.content = {"hero": {"video": None}}
        home.save()

        mock_client = MagicMock()

        def _copy_side_effect(**kwargs):
            if kwargs["Key"] == missing_obj.r2_key:
                raise ClientError({"Error": {"Code": "NoSuchKey", "Message": "Missing"}}, "CopyObject")
            return {}

        mock_client.copy_object.side_effect = _copy_side_effect

        with tempfile.TemporaryDirectory() as tmpdir:
            pub = Path(tmpdir)
            (pub / "assets" / "videos").mkdir(parents=True)
            (pub / "assets" / "videos" / "foyerintro.mp4").write_bytes(b"small-mp4" * 50)

            with patch.dict(
                os.environ,
                {"FOYERTECH_R2_PUBLIC_URL": "https://cdn.example.test", "FOYERTECH_R2_PREFIX": "media"},
                clear=False,
            ), patch(
                "foyertech_cms.management.commands.optimize_foyertech_media_batch2._get_r2_client_and_bucket",
                return_value=(mock_client, "foyertech-bucket"),
            ), patch(
                "foyertech_cms.management.commands.optimize_foyertech_media_batch2.trigger_revalidation",
                return_value={"triggered": True, "tags": [], "error": None},
            ) as mock_reval:
                stderr = StringIO()
                call_command(
                    "optimize_foyertech_media_batch2",
                    foyertech_public_dir=str(pub),
                    stdout=StringIO(),
                    stderr=stderr,
                )

        # Missing object logged warning, healthy object copied, legal pages seeded, revalidation triggered
        self.assertIn("media/missing.png", stderr.getvalue())
        copied_keys = [c.kwargs["Key"] for c in mock_client.copy_object.call_args_list]
        self.assertIn(healthy_obj.r2_key, copied_keys)
        self.assertTrue(bool(FoyertechPage.objects.get(slug="privacy-policy-page").content))
        self.assertTrue(bool(FoyertechPage.objects.get(slug="terms-of-service-page").content))
        mock_reval.assert_called_once()

    def test_deferred_prune_old_r2_removes_unreferenced_superseded_keys_on_second_run(self):
        from unittest.mock import MagicMock

        call_command("seed_foyertech_cms")
        # Simulate post-Run-1 state: founder is already optimized to WebP and hero video is already optimized
        active_founder = FoyertechMedia.objects.create(
            filename="abc123-founder.webp",
            alt="Founder",
            r2_key="media/abc123-founder.webp",
            url="https://cdn.example.test/media/abc123-founder.webp",
            mime_type="image/webp",
            filesize=150_000,
        )
        active_video = FoyertechMedia.objects.create(
            filename="vid123-foyerintro-720p.mp4",
            alt="Hero video",
            r2_key="media/vid123-foyerintro-720p.mp4",
            url="https://cdn.example.test/media/vid123-foyerintro-720p.mp4",
            mime_type="video/mp4",
            filesize=1_400_000,
        )
        home = FoyertechPage.objects.get(slug="home-page")
        home.content = {"hero": {"video": active_video.id}}
        home.save()

        mock_client = MagicMock()
        mock_client.list_objects_v2.return_value = {
            "Contents": [
                {"Key": active_founder.r2_key},
                {"Key": active_video.r2_key},
                {"Key": "media/founder.png"},
                {"Key": "media/old-uuid-pegatto-suite.png"},
                {"Key": "media/unrelated-photo.png"},
            ],
            "IsTruncated": False,
        }

        with patch.dict(
            os.environ,
            {"FOYERTECH_R2_PUBLIC_URL": "https://cdn.example.test", "FOYERTECH_R2_PREFIX": "media"},
            clear=False,
        ), patch(
            "foyertech_cms.management.commands.optimize_foyertech_media_batch2._get_r2_client_and_bucket",
            return_value=(mock_client, "foyertech-bucket"),
        ), patch(
            "foyertech_cms.management.commands.optimize_foyertech_media_batch2.delete_media_file"
        ) as mock_delete:
            call_command(
                "optimize_foyertech_media_batch2",
                prune_old_r2=True,
                no_revalidate=True,
                stdout=StringIO(),
            )

        deleted_keys = {c.args[0] for c in mock_delete.call_args_list}
        self.assertEqual(deleted_keys, {"media/founder.png", "media/old-uuid-pegatto-suite.png"})
