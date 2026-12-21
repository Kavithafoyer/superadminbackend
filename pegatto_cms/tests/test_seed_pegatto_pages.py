"""Unit tests for the idempotent pegatto_cms seed_pegatto_pages management command."""

import io
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from django.core.management import call_command
from django.test import TestCase, override_settings
from PIL import Image

from pegatto_cms.constants import PAGE_TITLES, PRODUCT_PAGE_META
from pegatto_cms.models import PegattoMedia, PegattoPage, PegattoProductPage
from pegatto_cms.schemas import PRODUCT_PAGE_SCHEMA, get_page_schema, validate_content

_STUB_LOCAL_ASSETS = (
    "/videos/PEGATTO_2.mp4",
    "/videos/demo/education_demo_thumbnail.png",
    "/videos/215751_medium.mp4",
    "/videos/The_Pegatto_Core.mp4",
    "/videos/pegatto_ai_intelligence.mp4",
    "/images/pegatto-logo.png",
    "/images/guide-portrait.jpg",
    "/images/about/about_story.jpg",
    "/images/about/about_platform.jpg",
    "/images/education/overview-introduction-1.png",
    "/images/education/Institutional Accordion -1.png",
    "/images/education/Institutional Accordion -2.png",
    "/images/education/Institutional Accordion -3.png",
    "/images/education/Institutional Accordion -4.png",
    "/images/education/Institutional Accordion -5.png",
    "/images/education/1-enquiry-application.png",
    "/images/education/2. Fee Payment.png",
    "/images/education/3-exams-ai-analytics.png",
    "/images/education/Everything Students.png",
    "/images/education/Keep Parents Informed.png",
    "/images/education/Attendance and Academic.png",
    "/images/education/Timetable and Faculty.png",
    "/images/education/Fees Management.png",
    "/images/education/connect-management-faculty.png",
    "/images/education/See What Is Happening.png",
    "/images/education/Connected -1.png",
    "/images/education/Intelligent.png",
    "/images/education/Student-Focused.png",
    "/images/education/Parent-Connected.png",
    "/images/education/Flexible.png",
    "/images/education/Automate.png",
    "/images/education/Scalable.png",
    "/images/education/Secure.png",
    "/images/IT/Manage Sales-11.png",
    "/images/IT/Software development companies.png",
    "/images/IT/IT consulting organisations.png",
    "/images/IT/SaaS businesses.png",
    "/images/IT/Managed service providers.png",
    "/images/IT/Enterprise IT departments.png",
    "/images/IT/Lead, Opportunity.png",
    "/images/IT/Projects, Sprints.png",
    "/images/IT/Quality, Release.png",
    "/images/IT/Keep Project Conversations.png",
    "/images/IT/Continue the Relationship.png",
    "/images/IT/Resource and Capacity Management.png",
    "/images/IT/Software Testing and Quality.png",
    "/images/IT/Release and Delivery Management.png",
    "/images/IT/Connect Pegatto IT with Your Existing Technology Ecosystem.png",
    "/images/IT/Understand Project Health at a Glance.png",
    "/images/IT/Connected.png",
    "/images/IT/Intelligent.png",
    "/images/IT/Agile.png",
    "/images/IT/Transparent.png",
    "/images/IT/Automated.png",
    "/images/IT/Flexible.png",
    "/images/IT/Scalable.png",
    "/images/IT/Insightful.png",
    "/images/retail/One connected.png",
    "/images/retail/Fashion and apparel stores.png",
    "/images/retail/Footwear retailers.png",
    "/images/retail/Jewellery showrooms.png",
    "/images/retail/Electronics and appliance stores.png",
    "/images/retail/Supermarkets and grocery stores.png",
    "/images/retail/lead-customer-offers.png",
    "/images/retail/sale-billing-loyalty.png",
    "/images/retail/feedback-support-repeat-purchase.png",
    "/images/retail/Fast, Simple and Reliable Checkout.png",
    "/images/retail/Resolve Customer Issues Faster.png",
    "/images/retail/Billing Management.png",
    "/images/retail/Multi-Store Inventory Management.png",
    "/images/retail/Store Operations Management.png",
    "/images/retail/See the Performance of Every Store in Real Time.png",
    "/images/retail/Understand What Happened and What May Happen Next.png",
    "/images/retail/Connected.png",
    "/images/retail/Real-Time.png",
    "/images/retail/Intelligent.png",
    "/images/retail/Customer-Focused.png",
    "/images/retail/Multi-Store Ready.png",
    "/images/retail/Automated.png",
    "/images/retail/Flexible.png",
    "/images/retail/Scalable.png",
    "/images/realestate/overview-introduction.png",
    "/images/realestate/sector-flats-and-villas.png",
    "/images/realestate/sector-plots.png",
    "/images/realestate/sector-rentals.png",
    "/images/realestate/sector-coworking-spaces.png",
    "/images/realestate/1-leads-campaigns-inventory.png",
    "/images/realestate/2-site-visits-reservations-bookings.png",
    "/images/realestate/3-payments-registration-handover.png",
    "/images/realestate/customer-portal.png",
    "/images/realestate/channel-partner-portal.png",
    "/images/realestate/rental-management.png",
    "/images/realestate/coworking-management.png",
    "/images/realestate/registration-documents-handover.png",
    "/images/realestate/campaigns-sales-pipeline.png",
    "/images/realestate/ai-sales-insights.png",
    "/images/realestate/why-connected.png",
    "/images/realestate/why-real-time.png",
    "/images/realestate/why-automated.png",
    "/images/realestate/why-intelligent.png",
    "/images/realestate/why-flexible.png",
    "/images/realestate/why-scalable.png",
    "/images/people/people_intro_section.png",
    "/images/people/corporate-tech.png",
    "/images/people/retail-chains.png",
    "/images/people/education-campuses.png",
    "/images/people/healthcare-manufacturing.png",
    "/images/people/startups-growth.png",
    "/images/people/1-recruit-onboard-assign.png",
    "/images/people/2-track-pay-comply.png",
    "/images/people/3-appraise-retain-exit.png",
    "/images/people/ess_portal_mockup.png",
    "/images/people/mss_portal_mockup.png",
    "/images/people/attendance_ui.png",
    "/images/people/leave-management.png",
    "/images/people/payroll-management.png",
    "/images/people/payroll-elements.png",
    "/images/people/hr-dashboards-analytics.png",
    "/images/people/why-connected.png",
    "/images/people/why-automated.png",
    "/images/people/why-accurate.png",
    "/images/people/why-employee-friendly.png",
    "/images/people/why-compliant.png",
    "/images/people/why-flexible.png",
    "/images/people/why-scalable.png",
    "/images/qintra/overview-introduction.png",
)


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), color=(21, 139, 255)).save(buf, format="PNG")
    return buf.getvalue()


class _FakeHTTPResponse:
    def __init__(self, body: bytes, content_type: str = "image/png"):
        self._body = body
        self.headers = {"Content-Type": content_type}

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class SeedPegattoPagesCommandTests(TestCase):
    def setUp(self):
        self.tmp_source_dir = tempfile.TemporaryDirectory()
        self.tmp_media_root = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_source_dir.cleanup)
        self.addCleanup(self.tmp_media_root.cleanup)

        self.png_bytes = _make_png_bytes()
        self.mp4_bytes = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"

        public_dir = Path(self.tmp_source_dir.name) / "public"
        for rel in _STUB_LOCAL_ASSETS:
            target = public_dir / rel.lstrip("/")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.mp4_bytes if rel.endswith(".mp4") else self.png_bytes)

        self.settings_override = override_settings(
            MEDIA_ROOT=self.tmp_media_root.name,
            MEDIA_URL="/media/",
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        self.env_patcher = patch.dict(
            os.environ,
            {"PEGATTO_R2_BUCKET": "", "PEGATTO_R2_PUBLIC_URL": ""},
            clear=False,
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

    def _mock_urlopen_ok(self, request, timeout=20):
        return _FakeHTTPResponse(self.png_bytes, content_type="image/png")

    def test_seed_creates_all_11_documents_validates_schemas_and_is_idempotent(self):
        stdout_1 = io.StringIO()
        stderr_1 = io.StringIO()
        with patch(
            "urllib.request.urlopen",
            side_effect=self._mock_urlopen_ok,
        ) as mock_urlopen:
            call_command(
                "seed_pegatto_pages",
                source_dir=self.tmp_source_dir.name,
                stdout=stdout_1,
                stderr=stderr_1,
            )

        self.assertEqual(stderr_1.getvalue(), "")
        self.assertEqual(PegattoPage.objects.count(), 6)
        self.assertEqual(PegattoProductPage.objects.count(), 5)
        self.assertEqual(
            set(PegattoPage.objects.values_list("slug", flat=True)),
            set(PAGE_TITLES.keys()),
        )
        product_rows = list(
            PegattoProductPage.objects.order_by("display_order").values_list(
                "slug", "display_order"
            )
        )
        self.assertEqual(
            product_rows,
            [(item["slug"], item["order"]) for item in PRODUCT_PAGE_META],
        )

        # Every seeded document validates cleanly with partial=False
        for page in PegattoPage.objects.all():
            _, errors = validate_content(
                get_page_schema(page.slug), page.content, partial=False
            )
            self.assertEqual(errors, {}, f"Schema errors for page {page.slug}: {errors}")

        for product in PegattoProductPage.objects.all():
            _, errors = validate_content(
                PRODUCT_PAGE_SCHEMA, product.content, partial=False
            )
            self.assertEqual(
                errors, {}, f"Schema errors for product {product.slug}: {errors}"
            )

        # Verify site-settings omits headerCta, seeds seo tab, and product pages omit videoSrc/videoPoster
        site_page = PegattoPage.objects.get(slug="site-settings")
        self.assertNotIn("headerCta", site_page.content)
        self.assertIsNotNone(site_page.content["brand"]["logo"])
        self.assertEqual(
            site_page.content["seo"]["defaultTitle"],
            "Pegatto - The Modular Business Operating System",
        )
        self.assertEqual(site_page.content["seo"]["titleTemplate"], "%s | Pegatto")
        self.assertEqual(
            site_page.content["seo"]["ogImage"], site_page.content["brand"]["logo"]
        )
        self.assertEqual(len(site_page.content["seo"]["keywords"]), 9)

        home_page = PegattoPage.objects.get(slug="home-page")
        self.assertIsNotNone(home_page.content["hero"]["video"])
        self.assertIsNotNone(home_page.content["hero"]["poster"])

        edu_page = PegattoProductPage.objects.get(slug="education")
        self.assertNotIn("videoSrc", edu_page.content["hero"])
        self.assertNotIn("videoPoster", edu_page.content["hero"])
        self.assertEqual(edu_page.content["lifecycle"]["stages"][0]["bg"], "#09090b")
        self.assertEqual(edu_page.content["lifecycle"]["stages"][0]["accent"], "#CAFB01")
        self.assertEqual(edu_page.content["lifecycle"]["stages"][1]["bg"], "#18181b")
        self.assertEqual(edu_page.content["lifecycle"]["stages"][1]["accent"], "#10b981")
        self.assertEqual(edu_page.content["lifecycle"]["stages"][2]["accent"], "#f43f5e")

        media_count_after_first = PegattoMedia.objects.count()
        self.assertGreater(media_count_after_first, 100)
        self.assertGreater(mock_urlopen.call_count, 0)

        # Verify deterministic r2_key & seed-source notes on uploaded media
        logo_media = PegattoMedia.objects.get(id=site_page.content["brand"]["logo"])
        self.assertTrue(
            logo_media.r2_key.endswith("pegatto-static/local/images/pegatto-logo.png")
        )
        self.assertEqual(logo_media.notes, "seed-source:local:images/pegatto-logo.png")

        # Verify People analytics commImage uses local PNG and lifecycle fallbackIcon resolves remotely
        people_page = PegattoProductPage.objects.get(slug="people")
        self.assertIsNotNone(people_page.content["analytics"]["commImage"])
        comm_media = PegattoMedia.objects.get(
            id=people_page.content["analytics"]["commImage"]
        )
        self.assertTrue(
            comm_media.r2_key.endswith("pegatto-static/local/images/people/payroll-elements.png")
        )
        self.assertEqual(comm_media.notes, "seed-source:local:images/people/payroll-elements.png")

        fallback_id = people_page.content["lifecycle"]["stages"][0]["fallbackImage"]
        self.assertIsNotNone(fallback_id)
        remote_media = PegattoMedia.objects.get(id=fallback_id)
        self.assertIn("pegatto-static/remote/", remote_media.r2_key)
        self.assertTrue(remote_media.notes.startswith("seed-source:remote:https://"))

        # Verify all 5 product pages use valid 6-digit hex colors in theme and lifecycle
        for prod in PegattoProductPage.objects.all():
            for stage in prod.content["lifecycle"]["stages"]:
                self.assertRegex(stage["bg"], r"^#[0-9A-Fa-f]{6}$")
                self.assertRegex(stage["accent"], r"^#[0-9A-Fa-f]{6}$")

        # Second run: 100% idempotent -> 0 new pages, 0 new media, 0 network fetches
        stdout_2 = io.StringIO()
        stderr_2 = io.StringIO()
        with patch(
            "urllib.request.urlopen",
            side_effect=self._mock_urlopen_ok,
        ) as mock_urlopen_2:
            call_command(
                "seed_pegatto_pages",
                source_dir=self.tmp_source_dir.name,
                stdout=stdout_2,
                stderr=stderr_2,
            )

        self.assertEqual(mock_urlopen_2.call_count, 0)
        self.assertEqual(PegattoPage.objects.count(), 6)
        self.assertEqual(PegattoProductPage.objects.count(), 5)
        self.assertEqual(PegattoMedia.objects.count(), media_count_after_first)

        # Third run with --overwrite: reuses every existing local & remote PegattoMedia
        stdout_3 = io.StringIO()
        stderr_3 = io.StringIO()
        with patch(
            "urllib.request.urlopen",
            side_effect=self._mock_urlopen_ok,
        ) as mock_urlopen_3:
            call_command(
                "seed_pegatto_pages",
                source_dir=self.tmp_source_dir.name,
                overwrite=True,
                stdout=stdout_3,
                stderr=stderr_3,
            )

        self.assertEqual(stderr_3.getvalue(), "")
        self.assertEqual(mock_urlopen_3.call_count, 0)
        self.assertEqual(PegattoPage.objects.count(), 6)
        self.assertEqual(PegattoProductPage.objects.count(), 5)
        self.assertEqual(PegattoMedia.objects.count(), media_count_after_first)
        self.assertIn("media created=0 reused=", stdout_3.getvalue())

    def test_missing_source_dir_and_remote_failures_warn_gracefully_and_leave_none(self):
        missing_dir = Path(self.tmp_source_dir.name) / "does-not-exist"
        stdout = io.StringIO()
        stderr = io.StringIO()

        def _failing_urlopen(request, timeout=20):
            url = request.full_url if hasattr(request, "full_url") else str(request)
            if "iconscout.com" in url:
                raise HTTPError(url, 404, "Not Found", {}, None)
            raise URLError("network offline")

        with patch(
            "urllib.request.urlopen",
            side_effect=_failing_urlopen,
        ):
            call_command(
                "seed_pegatto_pages",
                source_dir=str(missing_dir),
                stdout=stdout,
                stderr=stderr,
            )

        self.assertEqual(PegattoPage.objects.count(), 6)
        self.assertEqual(PegattoProductPage.objects.count(), 5)
        self.assertEqual(PegattoMedia.objects.count(), 0)
        self.assertTrue(stderr.getvalue().strip())

        home_page = PegattoPage.objects.get(slug="home-page")
        self.assertIsNone(home_page.content["hero"]["video"])
        self.assertIsNone(home_page.content["hero"]["poster"])

        edu_page = PegattoProductPage.objects.get(slug="education")
        self.assertIsNone(edu_page.content["lifecycle"]["stages"][0]["fallbackImage"])

        products_page = PegattoPage.objects.get(slug="products-page")
        people_item = next(
            item for item in products_page.content["catalog"] if item["id"] == "people"
        )
        self.assertIsNone(people_item["image"])

    def test_preserves_manual_edits_without_overwrite_and_populates_empty_dict(self):
        # Create one manually edited page and one empty {} page beforehand
        PegattoPage.objects.create(
            slug="home-page",
            title="Custom Home Title",
            content={
                "hero": {"headlinePrefix": "Custom Headline."},
                "extensions": {"items": [{"name": "Custom", "group": "G", "description": "D"}]},
            },
        )
        PegattoPage.objects.create(
            slug="about-page",
            title="About Us Page",
            content={},
        )

        with patch(
            "urllib.request.urlopen",
            side_effect=self._mock_urlopen_ok,
        ):
            call_command(
                "seed_pegatto_pages",
                source_dir=self.tmp_source_dir.name,
                skip_remote_media=True,
                stdout=io.StringIO(),
                stderr=io.StringIO(),
            )

        # Manual non-empty home-page is preserved; empty {} about-page is populated
        home = PegattoPage.objects.get(slug="home-page")
        self.assertEqual(home.title, "Custom Home Title")
        self.assertEqual(home.content["hero"]["headlinePrefix"], "Custom Headline.")

        about = PegattoPage.objects.get(slug="about-page")
        self.assertEqual(about.content["hero"]["title"], "About Pegatto")
        self.assertGreater(len(about.content["capabilities"]["items"]), 5)

        # Now run with --overwrite: manual home-page is replaced with canonical content
        with patch(
            "urllib.request.urlopen",
            side_effect=self._mock_urlopen_ok,
        ):
            call_command(
                "seed_pegatto_pages",
                source_dir=self.tmp_source_dir.name,
                overwrite=True,
                skip_remote_media=True,
                stdout=io.StringIO(),
                stderr=io.StringIO(),
            )

        home.refresh_from_db()
        self.assertEqual(home.title, "Home Page")
        self.assertEqual(home.content["hero"]["headlinePrefix"], "One Platform.")

    def test_dry_run_writes_zero_db_rows_and_zero_media_files(self):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with patch(
            "urllib.request.urlopen",
            side_effect=self._mock_urlopen_ok,
        ) as mock_urlopen:
            call_command(
                "seed_pegatto_pages",
                source_dir=self.tmp_source_dir.name,
                dry_run=True,
                stdout=stdout,
                stderr=stderr,
            )

        mock_urlopen.assert_not_called()
        self.assertEqual(PegattoPage.objects.count(), 0)
        self.assertEqual(PegattoProductPage.objects.count(), 0)
        self.assertEqual(PegattoMedia.objects.count(), 0)
        self.assertEqual(list(Path(self.tmp_media_root.name).rglob("*")), [])
        self.assertIn("DRY RUN", stdout.getvalue())

    def test_skip_remote_media_skips_urlopen_while_uploading_local_assets(self):
        with patch(
            "urllib.request.urlopen",
            side_effect=self._mock_urlopen_ok,
        ) as mock_urlopen:
            call_command(
                "seed_pegatto_pages",
                source_dir=self.tmp_source_dir.name,
                skip_remote_media=True,
                stdout=io.StringIO(),
                stderr=io.StringIO(),
            )

        mock_urlopen.assert_not_called()
        self.assertEqual(PegattoPage.objects.count(), 6)
        self.assertEqual(PegattoProductPage.objects.count(), 5)
        self.assertGreater(PegattoMedia.objects.count(), 90)
        products_page = PegattoPage.objects.get(slug="products-page")
        edu_item = next(
            item for item in products_page.content["catalog"] if item["id"] == "education"
        )
        people_item = next(
            item for item in products_page.content["catalog"] if item["id"] == "people"
        )
        self.assertIsNotNone(edu_item["image"])
        self.assertIsNotNone(people_item["image"])
        people_page = PegattoProductPage.objects.get(slug="people")
        self.assertIsNone(people_page.content["lifecycle"]["stages"][0]["fallbackImage"])

    def test_enforce_size_limit_false_fallback_poster_and_invalid_remote_mime_warning(self):
        # Remove /videos/demo/education_demo_thumbnail.png and place /media/education_demo_thumbnail.png
        public_dir = Path(self.tmp_source_dir.name) / "public"
        (public_dir / "videos" / "demo" / "education_demo_thumbnail.png").unlink()
        fallback_poster = public_dir / "media" / "education_demo_thumbnail.png"
        fallback_poster.parent.mkdir(parents=True, exist_ok=True)
        fallback_poster.write_bytes(self.png_bytes)

        from pegatto_cms.services.r2_storage import upload_bytes_to_r2 as real_upload

        recorded_kwargs = []

        def _spy_upload(*args, **kwargs):
            recorded_kwargs.append(kwargs)
            return real_upload(*args, **kwargs)

        def _html_remote(request, timeout=20):
            return _FakeHTTPResponse(b"<html>not an image</html>", content_type="text/html")

        stderr = io.StringIO()
        with (
            patch("urllib.request.urlopen", side_effect=_html_remote),
            patch(
                "pegatto_cms.management.commands.seed_pegatto_pages.upload_bytes_to_r2",
                side_effect=_spy_upload,
            ),
        ):
            call_command(
                "seed_pegatto_pages",
                source_dir=self.tmp_source_dir.name,
                stdout=io.StringIO(),
                stderr=stderr,
            )

        self.assertGreater(len(recorded_kwargs), 90)
        self.assertTrue(
            all(kw.get("enforce_size_limit") is False for kw in recorded_kwargs)
        )
        self.assertIn("Unsupported media type", stderr.getvalue())

        home_page = PegattoPage.objects.get(slug="home-page")
        poster_media = PegattoMedia.objects.get(id=home_page.content["hero"]["poster"])
        self.assertEqual(
            poster_media.notes, "seed-source:local:media/education_demo_thumbnail.png"
        )
        products_page = PegattoPage.objects.get(slug="products-page")
        qintra = next(
            item for item in products_page.content["catalog"] if item["id"] == "qintra"
        )
        self.assertIsNotNone(qintra["image"])
        people_page = PegattoProductPage.objects.get(slug="people")
        self.assertIsNone(people_page.content["lifecycle"]["stages"][0]["fallbackImage"])

    def test_remote_soft_404_html_on_png_url_is_skipped_with_warning_and_zero_media(self):
        from django.core.management.color import no_style

        from pegatto_cms.management.commands.seed_pegatto_pages import (
            _SeedAssetResolver,
        )

        stderr = io.StringIO()
        resolver = _SeedAssetResolver(
            source_dir=Path(self.tmp_source_dir.name),
            dry_run=False,
            skip_remote_media=False,
            stderr=stderr,
            style=no_style(),
        )

        def _soft_404_response(request, timeout=20):
            url = request.full_url if hasattr(request, "full_url") else str(request)
            if url.endswith(".png"):
                return _FakeHTTPResponse(
                    b"<!doctype html><html><body>Not found</body></html>",
                    content_type="text/html; charset=utf-8",
                )
            return _FakeHTTPResponse(
                b'{"error": "not found"}',
                content_type="application/json",
            )

        with (
            patch("urllib.request.urlopen", side_effect=_soft_404_response),
            patch(
                "pegatto_cms.management.commands.seed_pegatto_pages.upload_bytes_to_r2"
            ) as mock_upload,
        ):
            png_result = resolver.resolve(
                "https://cdn.example.com/assets/soft-404-page.png",
                alt="Soft 404 PNG",
            )
            json_result = resolver.resolve(
                "https://cdn.example.com/assets/error-payload.jpg",
                alt="Error JSON JPG",
            )

        self.assertIsNone(png_result)
        self.assertIsNone(json_result)
        mock_upload.assert_not_called()
        self.assertEqual(PegattoMedia.objects.count(), 0)
        self.assertEqual(resolver.stats["warnings"], 2)
        self.assertIn("text/html", stderr.getvalue())
        self.assertIn("application/json", stderr.getvalue())

