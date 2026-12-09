import os
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIRequestFactory

from pegatto_cms.constants import (
    ASSESSMENT_BAND_CHOICES,
    ASSESSMENT_PRODUCT_CHOICES,
    AUTHOR_ROLE_CHOICES,
    COMMENT_STATUS_CHOICES,
    CRM_SYNC_STATUS_CHOICES,
    CTA_VARIANT_CHOICES,
    EMAIL_PURPOSE_CHOICES,
    LANDING_INDUSTRY_CHOICES,
    MAX_IMAGE_UPLOAD_BYTES,
    MAX_VIDEO_UPLOAD_BYTES,
    MEDIA_RESOURCE_TYPE_CHOICES,
    NEWSLETTER_SOURCE_CHOICES,
    NEWSLETTER_STATUS_CHOICES,
    PRODUCT_DEMO_CHOICES,
    PUBLISH_STATUS_CHOICES,
    format_slug,
    normalize_tag_name,
)
from pegatto_cms.models import (
    PegattoAssessmentSubmission,
    PegattoAssessmentTemplate,
    PegattoAuthor,
    PegattoCategory,
    PegattoComment,
    PegattoEmailConfig,
    PegattoEmailSettings,
    PegattoLandingPage,
    PegattoMedia,
    PegattoNewsletterSubscriber,
    PegattoPost,
    PegattoProductDemo,
    PegattoTag,
)
from pegatto_cms.permissions import (
    PegattoCmsAdminPermission,
    PegattoCmsPublicApiKeyPermission,
)


class PegattoConstantsTest(SimpleTestCase):
    def test_upload_limits_and_choices_match_spec(self):
        self.assertEqual(MAX_IMAGE_UPLOAD_BYTES, 2 * 1024 * 1024)
        self.assertEqual(MAX_VIDEO_UPLOAD_BYTES, 80 * 1024 * 1024)
        self.assertEqual(
            [c[0] for c in AUTHOR_ROLE_CHOICES],
            ["super_admin", "admin", "content_manager", "author", "reviewer"],
        )
        self.assertEqual(
            [c[0] for c in MEDIA_RESOURCE_TYPE_CHOICES],
            ["image", "video"],
        )
        self.assertEqual(
            [c[0] for c in PUBLISH_STATUS_CHOICES],
            ["draft", "published"],
        )
        self.assertEqual(
            [c[0] for c in CTA_VARIANT_CHOICES],
            ["primary", "secondary", "accent"],
        )
        self.assertEqual(
            [c[0] for c in LANDING_INDUSTRY_CHOICES],
            [
                "pegatto-education",
                "pegatto-it",
                "pegatto-people",
                "pegatto-retail",
                "pegatto-real-estate",
            ],
        )
        self.assertEqual(
            [c[0] for c in PRODUCT_DEMO_CHOICES],
            ["education", "it", "retail", "real-estate", "people", "qintra"],
        )
        self.assertEqual(
            [c[0] for c in ASSESSMENT_PRODUCT_CHOICES],
            ["education", "it", "retail", "real-estate", "people"],
        )
        self.assertEqual(
            [c[0] for c in COMMENT_STATUS_CHOICES],
            ["published", "pending", "spam"],
        )
        self.assertEqual(
            [c[0] for c in CRM_SYNC_STATUS_CHOICES],
            ["pending", "synced", "failed"],
        )
        self.assertEqual(
            [c[0] for c in NEWSLETTER_STATUS_CHOICES],
            ["active", "unsubscribed"],
        )
        self.assertEqual(
            [c[0] for c in NEWSLETTER_SOURCE_CHOICES],
            ["blog_cta", "contact_form", "product_enquiry", "footer", "other"],
        )
        self.assertEqual(
            [c[0] for c in ASSESSMENT_BAND_CHOICES],
            ["WELL CONNECTED", "PARTLY CONNECTED", "MOSTLY MANUAL"],
        )
        self.assertEqual(
            [c[0] for c in EMAIL_PURPOSE_CHOICES],
            ["default", "notifications", "newsletters", "partners", "other"],
        )

    def test_format_slug_normalizes_text(self):
        self.assertEqual(format_slug("  Hello, World! 2026  "), "hello-world-2026")
        self.assertEqual(format_slug("--School_ERP__Guide--"), "school-erp-guide")
        self.assertEqual(format_slug(""), "")
        self.assertEqual(format_slug(None), "")

    def test_normalize_tag_name_formats_hashtags(self):
        self.assertEqual(normalize_tag_name("School ERP"), "#schoolerp")
        self.assertEqual(normalize_tag_name("  #Ed Tech  "), "#edtech")
        self.assertEqual(normalize_tag_name("##HR_Ops"), "#hr_ops")
        self.assertEqual(normalize_tag_name(""), "")
        self.assertEqual(normalize_tag_name("   #   "), "")


class PegattoModelsTest(TestCase):
    def test_all_13_table_names_are_prefixed(self):
        expected_tables = {
            PegattoCategory: "pegatto_cms_category",
            PegattoTag: "pegatto_cms_tag",
            PegattoMedia: "pegatto_cms_media",
            PegattoAuthor: "pegatto_cms_author",
            PegattoPost: "pegatto_cms_post",
            PegattoLandingPage: "pegatto_cms_landing_page",
            PegattoProductDemo: "pegatto_cms_product_demo",
            PegattoComment: "pegatto_cms_comment",
            PegattoNewsletterSubscriber: "pegatto_cms_newsletter_subscriber",
            PegattoAssessmentTemplate: "pegatto_cms_assessment_template",
            PegattoAssessmentSubmission: "pegatto_cms_assessment_submission",
            PegattoEmailConfig: "pegatto_cms_email_config",
            PegattoEmailSettings: "pegatto_cms_email_settings",
        }
        self.assertEqual(len(expected_tables), 13)
        for model_cls, table_name in expected_tables.items():
            self.assertEqual(model_cls._meta.db_table, table_name)

    def test_category_and_tag_auto_normalize_on_save(self):
        category = PegattoCategory.objects.create(name="Education Tech & AI")
        self.assertEqual(category.slug, "education-tech-ai")

        tag = PegattoTag.objects.create(name="School ERP")
        self.assertEqual(tag.name, "#schoolerp")
        self.assertEqual(tag.slug, "schoolerp")

    def test_post_draft_allows_missing_optional_fields(self):
        post = PegattoPost.objects.create(title="My Draft Blog Post")
        self.assertEqual(post.slug, "my-draft-blog-post")
        self.assertEqual(post.status, "draft")
        self.assertIsNone(post.category)
        self.assertIsNone(post.author)
        self.assertIsNone(post.featured_image)
        self.assertEqual(post.content_html, "")
        self.assertEqual(post.read_time, "5 min read")

    def test_landing_page_draft_allows_blank_tab_copy_and_defaults(self):
        page = PegattoLandingPage.objects.create(
            title="School Admissions CRM",
            industry="pegatto-education",
        )
        self.assertEqual(page.slug, "school-admissions-crm")
        self.assertEqual(page.status, "draft")
        self.assertEqual(page.hero_h1, "")
        self.assertEqual(page.hero_tagline, "Connect. Automate. Grow.")
        self.assertEqual(page.primary_cta_text, "Book a demo")
        self.assertEqual(page.faq_h2, "Frequently Asked Questions")
        self.assertEqual(page.problem_paragraphs, [])
        self.assertEqual(page.modules, [])
        self.assertEqual(page.roles, [])
        self.assertEqual(page.faq_items, [])

    def test_product_demo_syncs_and_clears_thumbnail_url(self):
        thumb = PegattoMedia.objects.create(
            alt="Thumb",
            filename="thumb.png",
            r2_key="media/thumb.png",
            url="https://cdn.example.com/media/thumb.png",
            mime_type="image/png",
            filesize=1024,
        )
        demo = PegattoProductDemo.objects.create(
            title="Education Walkthrough",
            product="education",
            custom_thumbnail=thumb,
        )
        self.assertEqual(demo.slug, "education-walkthrough")
        self.assertEqual(demo.thumbnail_url, thumb.url)

        demo.custom_thumbnail = None
        demo.save()
        demo.refresh_from_db()
        self.assertEqual(demo.thumbnail_url, "")

    def test_assessment_submission_stores_flat_snapshot_fields(self):
        sub = PegattoAssessmentSubmission.objects.create(
            submitter_name="Asha Rao",
            submitter_email="asha@school.edu",
            submitter_company="Greenwood High",
            submitter_phone="9876543210",
            country_code="+91",
            page_url="https://pegatto.in/assessment/education",
            product="education",
            score=7,
            max_score=10,
            band="PARTLY CONNECTED",
            answers=[{"questionId": "q1", "score": 1}],
            gap_findings=["Manual fee follow-up"],
            strengths=["Centralized attendance"],
        )
        self.assertEqual(sub.crm_sync_status, "pending")
        self.assertFalse(sub.requested_demo)
        self.assertEqual(sub.crm_lead_id, "")
        self.assertEqual(sub.band, "PARTLY CONNECTED")

    def test_single_default_email_config_enforced_atomically(self):
        first = PegattoEmailConfig.objects.create(
            name="Primary SMTP",
            host="smtp.a.com",
            port=587,
            from_email="a@pegatto.in",
            is_default=True,
        )
        second = PegattoEmailConfig.objects.create(
            name="Secondary SMTP",
            host="smtp.b.com",
            port=587,
            from_email="b@pegatto.in",
            is_default=True,
        )
        third = PegattoEmailConfig.objects.create(
            name="Non Default SMTP",
            host="smtp.c.com",
            port=587,
            from_email="c@pegatto.in",
            is_default=False,
        )
        first.refresh_from_db()
        second.refresh_from_db()
        third.refresh_from_db()
        self.assertFalse(first.is_default)
        self.assertTrue(second.is_default)
        self.assertFalse(third.is_default)

        first.is_default = True
        first.save()
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertTrue(first.is_default)
        self.assertFalse(second.is_default)

    def test_email_settings_get_solo_returns_singleton_pk_1(self):
        solo_first = PegattoEmailSettings.get_solo()
        solo_second = PegattoEmailSettings.get_solo()
        self.assertEqual(solo_first.pk, 1)
        self.assertEqual(solo_second.pk, 1)
        self.assertEqual(PegattoEmailSettings.objects.count(), 1)
        self.assertTrue(solo_first.enabled)
        self.assertEqual(solo_first.recipient_emails, ["admin@pegatto.in"])
        self.assertFalse(solo_first.notify_newsletter)
        self.assertTrue(solo_first.notify_comments)


class PegattoPermissionsTest(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.admin_permission = PegattoCmsAdminPermission()
        self.public_permission = PegattoCmsPublicApiKeyPermission()

    def test_admin_permission_allows_authenticated_non_partner(self):
        request = self.factory.get("/")
        request.user = SimpleNamespace(is_authenticated=True, Partner_Id=None)
        self.assertTrue(self.admin_permission.has_permission(request, None))

        request_no_partner = self.factory.get("/")
        request_no_partner.user = SimpleNamespace(is_authenticated=True)
        self.assertTrue(self.admin_permission.has_permission(request_no_partner, None))

    def test_admin_permission_rejects_anonymous_and_partner(self):
        anon_request = self.factory.get("/")
        anon_request.user = AnonymousUser()
        self.assertFalse(self.admin_permission.has_permission(anon_request, None))

        none_request = self.factory.get("/")
        none_request.user = None
        self.assertFalse(self.admin_permission.has_permission(none_request, None))

        partner_request = self.factory.get("/")
        partner_request.user = SimpleNamespace(is_authenticated=True, Partner_Id=object())
        self.assertFalse(self.admin_permission.has_permission(partner_request, None))

    def test_public_key_matches_or_rejects(self):
        with patch.dict(os.environ, {"PEGATTO_CMS_API_KEY": "  secret-pegatto-key  "}, clear=False):
            valid_request = self.factory.get("/", HTTP_X_PEGATTO_CMS_KEY="secret-pegatto-key")
            self.assertTrue(self.public_permission.has_permission(valid_request, None))

            wrong_request = self.factory.get("/", HTTP_X_PEGATTO_CMS_KEY="wrong-key")
            self.assertFalse(self.public_permission.has_permission(wrong_request, None))

            missing_request = self.factory.get("/")
            self.assertFalse(self.public_permission.has_permission(missing_request, None))

    @override_settings(DEBUG=False)
    def test_public_key_fails_closed_in_production_when_unset(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PEGATTO_CMS_API_KEY", None)
            request = self.factory.get("/")
            self.assertFalse(self.public_permission.has_permission(request, None))

        with patch.dict(os.environ, {"PEGATTO_CMS_API_KEY": "   "}, clear=False):
            request = self.factory.get("/", HTTP_X_PEGATTO_CMS_KEY="anything")
            self.assertFalse(self.public_permission.has_permission(request, None))

    @override_settings(DEBUG=True)
    def test_public_key_allows_local_debug_when_unset(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PEGATTO_CMS_API_KEY", None)
            request = self.factory.get("/")
            with self.assertLogs("pegatto_cms.permissions", level="WARNING") as logs:
                self.assertTrue(self.public_permission.has_permission(request, None))
            self.assertTrue(any("PEGATTO_CMS_API_KEY" in msg for msg in logs.output))
