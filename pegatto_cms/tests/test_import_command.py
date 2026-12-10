"""Tests for the pegatto_cms import_pegatto_payload management command."""

import os
from datetime import datetime, timezone as dt_timezone
from io import StringIO
from unittest.mock import MagicMock, patch

from botocore.exceptions import ClientError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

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
from pegatto_cms.services.crypto import decrypt_secret, is_encrypted_secret


class _FakeCursor:
    """In-memory psycopg2 RealDictCursor mock dispatching on SQL table name."""

    def __init__(self, tables: dict[str, list[dict]], query_log: list[str]):
        self._tables = tables
        self._query_log = query_log
        self._results: list[dict] = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql: str, params=None):
        self._query_log.append(sql)
        normalized = " ".join(sql.lower().split())
        for table_name in sorted(self._tables.keys(), key=len, reverse=True):
            if f"from {table_name}" in normalized:
                self._results = list(self._tables[table_name])
                return
        self._results = []

    def fetchall(self):
        return list(self._results)


class _FakeConnection:
    """In-memory psycopg2 connection mock tracking readonly mode and close."""

    def __init__(self, tables: dict[str, list[dict]]):
        self.tables = tables
        self.query_log: list[str] = []
        self.readonly_calls: list[bool] = []
        self.closed = False

    def set_session(self, readonly=False, **kwargs):
        self.readonly_calls.append(bool(readonly))

    def cursor(self, *args, **kwargs):
        return _FakeCursor(self.tables, self.query_log)

    def close(self):
        self.closed = True


def _build_full_source_tables() -> dict[str, list[dict]]:
    now = datetime(2026, 5, 1, 10, 30, 0, tzinfo=dt_timezone.utc)
    older = datetime(2026, 4, 15, 8, 0, 0, tzinfo=dt_timezone.utc)

    lexical_post_1 = {
        "root": {
            "type": "root",
            "children": [
                {
                    "type": "heading",
                    "tag": "h2",
                    "children": [{"type": "text", "text": "Connected Campus", "format": 0}],
                },
                {
                    "type": "paragraph",
                    "children": [
                        {"type": "text", "text": "Read ", "format": 0},
                        {"type": "text", "text": "carefully", "format": 1},
                    ],
                },
                {
                    "type": "upload",
                    "value": {
                        "id": 102,
                        "url": "https://res.cloudinary.com/demo/image/upload/v1/inline-chart.png",
                        "alt": "Old inline chart alt",
                    },
                    "fields": {"alt": "Inline chart updated alt"},
                },
            ],
        }
    }

    # Second post simulates JSONB returned as serialized JSON string by Postgres
    import json

    lexical_post_2_str = json.dumps(
        {
            "root": {
                "type": "root",
                "children": [
                    {
                        "type": "paragraph",
                        "children": [{"type": "text", "text": "Stringified JSONB body", "format": 2}],
                    },
                    {"type": "upload", "value": 102},
                ],
            }
        }
    )

    return {
        "categories": [
            {
                "id": 1,
                "name": "EdTech",
                "slug": "edtech",
                "description": "Education technology",
                "created_at": older,
                "updated_at": now,
            },
        ],
        "tags": [
            {
                "id": 10,
                "name": "School ERP",
                "slug": "school-erp",
                "created_at": older,
                "updated_at": now,
            },
            {
                "id": 11,
                "name": "#Automation",
                "slug": "automation",
                "created_at": older,
                "updated_at": now,
            },
        ],
        "media": [
            {
                "id": 101,
                "alt": "Hero banner",
                "caption": "Campus hero",
                "notes": "Main blog hero",
                "category_id": 1,
                "url": "https://res.cloudinary.com/demo/image/upload/v1/hero.jpg",
                "filename": "hero.jpg",
                "mime_type": "image/jpeg",
                "filesize": 12000,
                "width": 1200,
                "height": 630,
                "cloudinary_url": "https://res.cloudinary.com/demo/image/upload/v1/hero.jpg",
                "cloudinary_public_id": "pegatto/hero",
                "resource_type": "image",
                "created_at": older,
                "updated_at": now,
            },
            {
                "id": 102,
                "alt": None,  # Test media alt fallback!
                "caption": None,
                "notes": None,
                "category_id": None,
                "url": "/api/media/file/inline-chart.png",
                "filename": "inline-chart.png",
                "mime_type": "image/png",
                "filesize": 8000,
                "width": 800,
                "height": 400,
                "cloudinary_url": "https://res.cloudinary.com/demo/image/upload/v1/inline-chart.png",
                "cloudinary_public_id": "pegatto/inline-chart",
                "resource_type": "image",
                "created_at": older,
                "updated_at": now,
            },
            {
                "id": 103,
                "alt": "Demo walkthrough video",
                "caption": "",
                "notes": "",
                "category_id": 1,
                "url": "https://res.cloudinary.com/demo/video/upload/v1/demo.mp4",
                "filename": "demo.mp4",
                "mime_type": "video/mp4",
                "filesize": 520000,
                "width": None,
                "height": None,
                "cloudinary_url": "https://res.cloudinary.com/demo/video/upload/v1/demo.mp4",
                "cloudinary_public_id": "pegatto/demo",
                "resource_type": "video",
                "created_at": older,
                "updated_at": now,
            },
            {
                "id": 104,
                "alt": "Demo custom thumb",
                "caption": "",
                "notes": "",
                "category_id": 1,
                "url": "https://res.cloudinary.com/demo/image/upload/v1/thumb.webp",
                "filename": "thumb.webp",
                "mime_type": "image/webp",
                "filesize": 6400,
                "width": 640,
                "height": 360,
                "cloudinary_url": "https://res.cloudinary.com/demo/image/upload/v1/thumb.webp",
                "cloudinary_public_id": "pegatto/thumb",
                "resource_type": "image",
                "created_at": older,
                "updated_at": now,
            },
        ],
        "users": [
            {
                "id": 5,
                "name": "Aarav Mehta",
                "role": "author",
                "job_title": "Product Lead",
                "avatar_id": 101,
                "bio": "Builds school automation systems.",
                "email": "Aarav@Pegatto.in",
                "linkedin": "https://linkedin.com/in/aarav",
                "created_at": older,
                "updated_at": now,
            },
        ],
        "posts": [
            {
                "id": 21,
                "title": "Why Connected Schools Win",
                "subtitle": "Subheading",
                "slug": "why-connected-schools-win",
                "featured_image_id": 101,
                "excerpt": "Unify admissions and fees.",
                "category_id": 1,
                "author_id": 5,
                "read_time": "6 min read",
                "content": lexical_post_1,
                "cta_badge": "Guide",
                "cta_title": "See Pegatto Live",
                "cta_description": "Book a personalized walkthrough.",
                "cta_label": "Book Demo",
                "cta_href": "/contact?intent=demo",
                "cta_variant": "accent",
                "published_at": now,
                "scheduled_at": None,
                "featured": True,
                "must_read": False,
                "trending": True,
                "views": 42,
                "meta_title": "Connected Schools",
                "meta_description": "Meta description",
                "meta_image_id": 101,
                "_status": "published",
                "primary_keyword": "school erp",
                "secondary_keywords": "admissions, fees",
                "canonical_url": "https://pegatto.in/blog/why-connected-schools-win",
                "created_at": older,
                "updated_at": now,
            },
            {
                "id": 22,
                "title": "Draft Post With String JSONB",
                "subtitle": None,
                "slug": "draft-post-string-jsonb",
                "featured_image_id": None,
                "excerpt": None,
                "category_id": None,
                "author_id": 5,
                "read_time": None,
                "content": lexical_post_2_str,
                "cta_badge": None,
                "cta_title": None,
                "cta_description": None,
                "cta_label": None,
                "cta_href": None,
                "cta_variant": "primary",  # Payload default when CTA unused
                "published_at": None,
                "scheduled_at": None,
                "featured": False,
                "must_read": False,
                "trending": False,
                "views": 0,
                "meta_title": None,
                "meta_description": None,
                "meta_image_id": None,
                "_status": "draft",
                "primary_keyword": None,
                "secondary_keywords": None,
                "canonical_url": None,
                "created_at": older,
                "updated_at": now,
            },
        ],
        "posts_rels": [
            {"id": 1, "order": 2, "parent_id": 21, "path": "tags", "tags_id": 11},
            {"id": 2, "order": 1, "parent_id": 21, "path": "tags", "tags_id": 10},
            {"id": 3, "order": 1, "parent_id": 21, "path": "other", "tags_id": None},
        ],
        "landing_pages": [
            {
                "id": 31,
                "title": "K-12 Schools",
                "slug": "k12-schools",
                "industry": "pegatto-education",
                "primary_keyword": "k12 erp",
                "secondary_keywords": "school software",
                "hero_h1": "Run your K-12 school on one record",
                "hero_tagline": "Connect. Automate. Grow.",
                "hero_description": "Admissions, fees, attendance.",
                "hero_image_id": 101,
                "primary_cta_text": "Book a demo",
                "primary_cta_href": "/contact?intent=demo",
                "secondary_cta_text": "Talk to us",
                "secondary_cta_href": "/contact?intent=consult",
                "problem_h2": "Disconnected spreadsheets slow down teams",
                "problem_pull_out": "Every handoff loses data.",
                "inside_h2": "What is inside Pegatto Education",
                "inside_intro": "Everything writes once.",
                "inside_image_id": 102,
                "roles_h2": "Built for every role",
                "roles_image_id": 101,
                "faq_h2": "FAQ",
                "cta_h2": "Ready to simplify?",
                "cta_description": "See a custom demo.",
                "cta_button_text": "Book Demo",
                "cta_button_href": "/contact",
                "cta_reassurance": "No obligation.",
                "meta_title": "K12 ERP | Pegatto",
                "meta_description": "School software",
                "meta_image_id": 101,
                "_status": "published",
                "canonical_url": "https://pegatto.in/industries/pegatto-education/k12-schools",
                "created_at": older,
                "updated_at": now,
            },
        ],
        "landing_pages_problem_paragraphs": [
            {"_order": 2, "_parent_id": 31, "id": "pp2", "text": "Second paragraph."},
            {"_order": 1, "_parent_id": 31, "id": "pp1", "text": "First paragraph."},
        ],
        "landing_pages_modules": [
            {"_order": 1, "_parent_id": 31, "id": "m1", "name": "Admissions", "description": "Lead to enrollment"},
            {"_order": 2, "_parent_id": 31, "id": "m2", "name": "Fees", "description": "Automated billing"},
        ],
        "landing_pages_roles": [
            {"_order": 1, "_parent_id": 31, "id": "r1", "role": "Principal", "description": "Live dashboard"},
        ],
        "landing_pages_faq_items": [
            {"_order": 1, "_parent_id": 31, "id": "f1", "question": "How fast?", "answer": "2 weeks."},
        ],
        "landing_pages_rels": [
            {"id": 10, "order": 1, "parent_id": 31, "path": "tags", "tags_id": 10},
        ],
        "product_demos": [
            {
                "id": 41,
                "title": "Education Walkthrough",
                "slug": "education-walkthrough",
                "product": "education",
                "video_id": 103,
                "custom_thumbnail_id": 104,
                "thumbnail_url": "https://res.cloudinary.com/demo/image/upload/v1/stale-thumb.webp",
                "created_at": older,
                "updated_at": now,
            },
        ],
        "assessment_templates": [
            {
                "id": 51,
                "product": "education",
                "intro_heading": "School Readiness Check",
                "intro_lead": "Assess your school workflows in 2 minutes.",
                "created_at": older,
                "updated_at": now,
            },
        ],
        "assessment_templates_questions": [
            {
                "_order": 1,
                "_parent_id": 51,
                "id": "q_row_1",
                "question": "How do you track enquiries?",
                "gap": "Enquiries fall through spreadsheets.",
            },
        ],
        "assessment_templates_questions_options": [
            {"_order": 2, "_parent_id": "q_row_1", "id": "o2", "text": "Unified CRM", "score": 2},
            {"_order": 1, "_parent_id": "q_row_1", "id": "o1", "text": "Spreadsheets", "score": 0},
        ],
        "newsletter_subscribers": [
            {
                "id": 61,
                "email": "Subscriber@Example.com",
                "name": "Riya Sharma",
                "status": "active",
                "source": "blog_cta",
                "unsubscribed_at": None,
                "created_at": older,
                "updated_at": now,
            },
        ],
        "leads": [
            {
                "id": 71,
                "name": "Priya Nair",
                "email": "Priya@School.edu",
                "phone": "9876543210",
                "country_code": "+91",
                "company": "Greenwood High",
                "page_url": "https://pegatto.in/assessment/education",
                "requested_demo": True,
                "demo_requested_at": now,
                "crm_sync_status": "synced",
                "crm_lead_id": "CRM-LEAD-991",
                "crm_error": None,
            },
        ],
        "assessment_submissions": [
            {
                "id": 81,
                "lead_ref_id": 71,
                "product": "education",
                "score": 6,
                "max_score": 10,
                "band": "PARTLY CONNECTED",
                "answers": json.dumps([{"questionId": "q_row_1", "selectedOptionText": "Unified CRM", "score": 2}]),
                "gap_findings": ["Fee reconciliation is manual"],
                "strengths": json.dumps(["CRM enquiry capture"]),
                "crm_sync_status": "synced",
                "crm_lead_id": "CRM-LEAD-991",
                "crm_error": None,
                "created_at": older,
                "updated_at": now,
            },
            {
                "id": 82,
                "lead_ref_id": None,
                "product": "it",
                "score": 2,
                "max_score": 10,
                "band": None,
                "answers": [],
                "gap_findings": [],
                "strengths": [],
                "crm_sync_status": "pending",
                "crm_lead_id": None,
                "crm_error": "Lead ref missing",
                "created_at": older,
                "updated_at": now,
            },
        ],
        "comments": [
            # Put reply BEFORE parent to test two-pass import!
            {
                "id": 92,
                "post_id": 21,
                "parent_id": 91,
                "commenter_name": "Aarav Mehta",
                "commenter_email": "aarav@pegatto.in",
                "content": "Thanks for reading!",
                "status": "published",
                "is_author": True,
                "likes_count": 1,
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": 91,
                "post_id": 21,
                "parent_id": None,
                "commenter_name": "Visitor",
                "commenter_email": "visitor@example.com",
                "content": "Great breakdown.",
                "status": "published",
                "is_author": False,
                "likes_count": 3,
                "created_at": older,
                "updated_at": older,
            },
        ],
        "email_settings": [
            {
                "id": 1,
                "enabled": True,
                "channels_notify_contact": True,
                "channels_notify_product_enquiry": False,
                "channels_notify_assessment_submission": True,
                "channels_notify_assessment_demo": True,
                "channels_notify_newsletter": True,
                "channels_notify_comments": False,
            },
        ],
        "email_settings_recipient_emails": [
            {"_order": 2, "_parent_id": 1, "id": "re2", "email": "ops@pegatto.in"},
            {"_order": 1, "_parent_id": 1, "id": "re1", "email": "founders@pegatto.in"},
        ],
    }


def _mock_requests_get(url, timeout=120, **kwargs):
    resp = MagicMock()
    resp.status_code = 200
    resp.content = f"binary-for-{url}".encode("utf-8")
    return resp


def _mock_upload_bytes_to_r2(raw_bytes, filename, content_type, key_hint=None, **kwargs):
    key = f"media/{key_hint or filename}"
    resource_type = (
        kwargs.get("fallback_resource_type")
        if str(content_type or "") in {"", "application/octet-stream"}
        and kwargs.get("fallback_resource_type") in {"image", "video"}
        else ("video" if str(content_type).startswith("video/") else "image")
    )
    return {
        "filename": filename,
        "r2_key": key,
        "url": f"https://pub.pegatto.in/{key}",
        "mime_type": content_type,
        "resource_type": resource_type,
        "filesize": len(raw_bytes),
        "width": 1200 if resource_type == "image" else None,
        "height": 630 if resource_type == "image" else None,
    }


class ImportPegattoPayloadCommandTests(TestCase):
    """Comprehensive mocked tests for `manage.py import_pegatto_payload`."""

    def test_missing_source_db_url_raises_command_error(self):
        with patch.dict(os.environ, {"PEGATTO_SOURCE_DB_URL": ""}, clear=False):
            with self.assertRaises(CommandError):
                call_command("import_pegatto_payload")

    def test_full_import_and_idempotent_rerun(self):
        tables = _build_full_source_tables()
        fake_conn = _FakeConnection(tables)

        env_vars = {
            "PEGATTO_EMAIL_ENCRYPTION_KEY": "test-pegatto-encryption-key-secret",
            "PEGATTO_INITIAL_SMTP_HOST": "smtp.pegatto.in",
            "PEGATTO_INITIAL_SMTP_PORT": "465",
            "PEGATTO_INITIAL_SMTP_SECURE": "true",
            "PEGATTO_INITIAL_SMTP_USER": "alerts@pegatto.in",
            "PEGATTO_INITIAL_SMTP_PASS": "smtp-secret-pass-123",
            "PEGATTO_INITIAL_SMTP_FROM_NAME": "Pegatto Alerts",
            "PEGATTO_INITIAL_SMTP_FROM_EMAIL": "alerts@pegatto.in",
            "PEGATTO_INITIAL_SMTP_REPLY_TO": "support@pegatto.in",
        }

        stdout = StringIO()
        with (
            patch.dict(os.environ, env_vars, clear=False),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect",
                return_value=fake_conn,
            ) as mock_connect,
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.requests.get",
                side_effect=_mock_requests_get,
            ) as mock_get,
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.upload_bytes_to_r2",
                side_effect=_mock_upload_bytes_to_r2,
            ) as mock_r2,
        ):
            call_command(
                "import_pegatto_payload",
                source_db_url="postgresql://readonly:pw@69.30.247.77:5432/test",
                stdout=stdout,
            )

            mock_connect.assert_called_once_with(
                "postgresql://readonly:pw@69.30.247.77:5432/test"
            )
            self.assertEqual(fake_conn.readonly_calls, [True])
            self.assertTrue(fake_conn.closed)
            self.assertEqual(mock_get.call_count, 4)
            self.assertEqual(mock_r2.call_count, 4)

            # 1-2. Categories & Tags
            self.assertEqual(PegattoCategory.objects.count(), 1)
            self.assertEqual(PegattoTag.objects.count(), 2)
            self.assertTrue(PegattoTag.objects.filter(name="#schoolerp").exists())
            self.assertTrue(PegattoTag.objects.filter(name="#automation").exists())

            # 3. Media (R2 URLs, alt fallback, legacy_cloudinary_url preserved)
            self.assertEqual(PegattoMedia.objects.count(), 4)
            media_102 = PegattoMedia.objects.get(legacy_payload_id=102)
            self.assertEqual(media_102.alt, "inline-chart.png")
            self.assertEqual(
                media_102.url, "https://pub.pegatto.in/media/102-inline-chart.png"
            )
            self.assertEqual(
                media_102.legacy_cloudinary_url,
                "https://res.cloudinary.com/demo/image/upload/v1/inline-chart.png",
            )
            media_103 = PegattoMedia.objects.get(legacy_payload_id=103)
            self.assertEqual(media_103.resource_type, "video")

            # 4. Authors
            self.assertEqual(PegattoAuthor.objects.count(), 1)
            author = PegattoAuthor.objects.get(legacy_payload_id=5)
            self.assertEqual(author.email, "aarav@pegatto.in")
            self.assertEqual(author.avatar_id, PegattoMedia.objects.get(legacy_payload_id=101).id)
            self.assertEqual(author.bio, "Builds school automation systems.")
            self.assertEqual(author.linkedin, "https://linkedin.com/in/aarav")

            # 5. Posts (Lexical AST + stringified JSONB + inline upload node rewrite + CTA)
            self.assertEqual(PegattoPost.objects.count(), 2)
            post_21 = PegattoPost.objects.get(legacy_payload_id=21)
            self.assertEqual(post_21.status, "published")
            self.assertIn(
                'src="https://pub.pegatto.in/media/102-inline-chart.png"',
                post_21.content_html,
            )
            self.assertIn('alt="Inline chart updated alt"', post_21.content_html)
            self.assertNotIn("res.cloudinary.com", post_21.content_html)
            self.assertEqual(
                post_21.cta,
                {
                    "badge": "Guide",
                    "title": "See Pegatto Live",
                    "description": "Book a personalized walkthrough.",
                    "label": "Book Demo",
                    "href": "/contact?intent=demo",
                    "variant": "accent",
                },
            )
            self.assertEqual(set(post_21.tags.values_list("name", flat=True)), {"#schoolerp", "#automation"})

            post_22 = PegattoPost.objects.get(legacy_payload_id=22)
            self.assertEqual(post_22.status, "draft")
            self.assertEqual(post_22.cta, {})
            self.assertIn("<em>Stringified JSONB body</em>", post_22.content_html)
            self.assertIn(
                'src="https://pub.pegatto.in/media/102-inline-chart.png"',
                post_22.content_html,
            )

            # 6. Landing Pages (ordered child arrays + M2M tags + media FKs)
            self.assertEqual(PegattoLandingPage.objects.count(), 1)
            lp = PegattoLandingPage.objects.get(legacy_payload_id=31)
            self.assertEqual(lp.status, "published")
            self.assertEqual(
                lp.problem_paragraphs,
                [{"text": "First paragraph."}, {"text": "Second paragraph."}],
            )
            self.assertEqual(len(lp.modules), 2)
            self.assertEqual(lp.modules[0]["name"], "Admissions")
            self.assertEqual(lp.roles, [{"role": "Principal", "description": "Live dashboard"}])
            self.assertEqual(lp.faq_items, [{"question": "How fast?", "answer": "2 weeks."}])
            self.assertEqual(lp.tags.count(), 1)
            self.assertEqual(lp.inside_image_id, media_102.id)

            # 7. Product Demos (thumbnail_url rewritten to R2 custom_thumbnail.url!)
            self.assertEqual(PegattoProductDemo.objects.count(), 1)
            demo = PegattoProductDemo.objects.get(legacy_payload_id=41)
            self.assertEqual(demo.video_id, media_103.id)
            self.assertEqual(
                demo.thumbnail_url,
                "https://pub.pegatto.in/media/104-thumb.webp",
            )
            self.assertNotIn("res.cloudinary.com", demo.thumbnail_url)

            # 8. Assessment Templates
            self.assertEqual(PegattoAssessmentTemplate.objects.count(), 1)
            tmpl = PegattoAssessmentTemplate.objects.get(legacy_payload_id=51)
            self.assertEqual(tmpl.product, "education")
            self.assertEqual(len(tmpl.questions), 1)
            self.assertEqual(
                tmpl.questions[0]["options"],
                [
                    {"text": "Spreadsheets", "score": 0},
                    {"text": "Unified CRM", "score": 2},
                ],
            )

            # 9. Newsletter Subscribers
            self.assertEqual(PegattoNewsletterSubscriber.objects.count(), 1)
            sub = PegattoNewsletterSubscriber.objects.get(legacy_payload_id=61)
            self.assertEqual(sub.email, "subscriber@example.com")

            # 10. Assessment Submissions joined with leads (+ null lead_ref_id fallback)
            self.assertEqual(PegattoAssessmentSubmission.objects.count(), 2)
            sub_81 = PegattoAssessmentSubmission.objects.get(legacy_payload_id=81)
            self.assertEqual(sub_81.submitter_name, "Priya Nair")
            self.assertEqual(sub_81.submitter_email, "priya@school.edu")
            self.assertEqual(sub_81.submitter_company, "Greenwood High")
            self.assertEqual(sub_81.submitter_phone, "9876543210")
            self.assertEqual(sub_81.country_code, "+91")
            self.assertTrue(sub_81.requested_demo)
            self.assertEqual(sub_81.crm_lead_id, "CRM-LEAD-991")
            self.assertEqual(sub_81.strengths, ["CRM enquiry capture"])

            sub_82 = PegattoAssessmentSubmission.objects.get(legacy_payload_id=82)
            self.assertEqual(sub_82.submitter_email, "")
            self.assertEqual(sub_82.band, "MOSTLY MANUAL")

            # 11. Comments (two-pass parent -> reply link)
            self.assertEqual(PegattoComment.objects.count(), 2)
            c_parent = PegattoComment.objects.get(legacy_payload_id=91)
            c_reply = PegattoComment.objects.get(legacy_payload_id=92)
            self.assertIsNone(c_parent.parent)
            self.assertEqual(c_reply.parent_id, c_parent.id)
            self.assertTrue(c_reply.is_author)

            # 12. Email Settings singleton
            es = PegattoEmailSettings.objects.get(pk=1)
            self.assertTrue(es.enabled)
            self.assertTrue(es.notify_contact)
            self.assertFalse(es.notify_product_enquiry)
            self.assertTrue(es.notify_assessment_submission)
            self.assertTrue(es.notify_assessment_demo)
            self.assertTrue(es.notify_newsletter)
            self.assertFalse(es.notify_comments)
            self.assertEqual(es.recipient_emails, ["founders@pegatto.in", "ops@pegatto.in"])

            # 13. Initial SMTP config encrypted via crypto.encrypt_secret
            self.assertEqual(PegattoEmailConfig.objects.count(), 1)
            ec = PegattoEmailConfig.objects.first()
            self.assertEqual(ec.host, "smtp.pegatto.in")
            self.assertEqual(ec.port, 465)
            self.assertTrue(ec.secure)
            self.assertTrue(is_encrypted_secret(ec.password_encrypted))
            self.assertEqual(decrypt_secret(ec.password_encrypted), "smtp-secret-pass-123")

            # --- Second run: 100% idempotent, 0 duplicates, 0 redundant R2 uploads ---
            mock_get.reset_mock()
            mock_r2.reset_mock()
            fake_conn_2 = _FakeConnection(tables)
            mock_connect.return_value = fake_conn_2

            call_command(
                "import_pegatto_payload",
                source_db_url="postgresql://readonly:pw@69.30.247.77:5432/test",
                stdout=StringIO(),
            )

            self.assertEqual(mock_get.call_count, 0)
            self.assertEqual(mock_r2.call_count, 0)
            self.assertEqual(PegattoCategory.objects.count(), 1)
            self.assertEqual(PegattoTag.objects.count(), 2)
            self.assertEqual(PegattoMedia.objects.count(), 4)
            self.assertEqual(PegattoAuthor.objects.count(), 1)
            self.assertEqual(PegattoPost.objects.count(), 2)
            self.assertEqual(PegattoLandingPage.objects.count(), 1)
            self.assertEqual(PegattoProductDemo.objects.count(), 1)
            self.assertEqual(PegattoAssessmentTemplate.objects.count(), 1)
            self.assertEqual(PegattoNewsletterSubscriber.objects.count(), 1)
            self.assertEqual(PegattoAssessmentSubmission.objects.count(), 2)
            self.assertEqual(PegattoComment.objects.count(), 2)
            self.assertEqual(PegattoEmailConfig.objects.count(), 1)

    def test_dry_run_performs_zero_db_writes_and_zero_r2_uploads(self):
        tables = _build_full_source_tables()
        fake_conn = _FakeConnection(tables)
        stdout = StringIO()

        with (
            patch.dict(
                os.environ,
                {
                    "PEGATTO_SOURCE_DB_URL": "postgresql://readonly:pw@host:5432/test",
                    "PEGATTO_INITIAL_SMTP_HOST": "smtp.pegatto.in",
                },
                clear=False,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect",
                return_value=fake_conn,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.requests.get",
            ) as mock_get,
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.upload_bytes_to_r2",
            ) as mock_r2,
        ):
            call_command("import_pegatto_payload", dry_run=True, stdout=stdout)

        self.assertEqual(fake_conn.readonly_calls, [True])
        self.assertTrue(fake_conn.closed)
        mock_get.assert_not_called()
        mock_r2.assert_not_called()

        self.assertEqual(PegattoCategory.objects.count(), 0)
        self.assertEqual(PegattoTag.objects.count(), 0)
        self.assertEqual(PegattoMedia.objects.count(), 0)
        self.assertEqual(PegattoAuthor.objects.count(), 0)
        self.assertEqual(PegattoPost.objects.count(), 0)
        self.assertEqual(PegattoLandingPage.objects.count(), 0)
        self.assertEqual(PegattoProductDemo.objects.count(), 0)
        self.assertEqual(PegattoAssessmentTemplate.objects.count(), 0)
        self.assertEqual(PegattoNewsletterSubscriber.objects.count(), 0)
        self.assertEqual(PegattoAssessmentSubmission.objects.count(), 0)
        self.assertEqual(PegattoComment.objects.count(), 0)
        self.assertEqual(PegattoEmailSettings.objects.count(), 0)
        self.assertEqual(PegattoEmailConfig.objects.count(), 0)
        self.assertIn("DRY RUN", stdout.getvalue())

    def test_skip_media_upload_skips_downloads_and_cloudinary_check(self):
        tables = _build_full_source_tables()
        fake_conn = _FakeConnection(tables)

        with (
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect",
                return_value=fake_conn,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.requests.get",
            ) as mock_get,
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.upload_bytes_to_r2",
            ) as mock_r2,
        ):
            call_command(
                "import_pegatto_payload",
                source_db_url="postgresql://readonly:pw@host:5432/test",
                skip_media_upload=True,
                stdout=StringIO(),
            )

        mock_get.assert_not_called()
        mock_r2.assert_not_called()
        self.assertEqual(PegattoMedia.objects.count(), 4)
        self.assertEqual(PegattoPost.objects.count(), 2)

    def test_post_import_cloudinary_check_raises_command_error(self):
        tables = _build_full_source_tables()
        # Inject an unresolved Cloudinary URL directly inside raw HTML post content
        tables["posts"][0]["content"] = '<p><img src="https://res.cloudinary.com/demo/image/upload/v1/leak.png" /></p>'
        fake_conn = _FakeConnection(tables)

        with (
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect",
                return_value=fake_conn,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.requests.get",
                side_effect=_mock_requests_get,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.upload_bytes_to_r2",
                side_effect=_mock_upload_bytes_to_r2,
            ),
        ):
            with self.assertRaises(CommandError) as ctx:
                call_command(
                    "import_pegatto_payload",
                    source_db_url="postgresql://readonly:pw@host:5432/test",
                    stdout=StringIO(),
                )

        self.assertIn("res.cloudinary.com", str(ctx.exception))
        self.assertTrue(fake_conn.closed)

    def test_failed_media_download_raises_command_error_and_closes_connection(self):
        tables = _build_full_source_tables()
        fake_conn = _FakeConnection(tables)
        bad_resp = MagicMock()
        bad_resp.status_code = 404
        bad_resp.content = b""

        with (
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect",
                return_value=fake_conn,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.requests.get",
                return_value=bad_resp,
            ),
        ):
            with self.assertRaises(CommandError):
                call_command(
                    "import_pegatto_payload",
                    source_db_url="postgresql://readonly:pw@host:5432/test",
                    stdout=StringIO(),
                )

        self.assertTrue(fake_conn.closed)

    def test_r2_bucket_without_public_url_raises_command_error_before_db_connect(self):
        with (
            patch.dict(
                os.environ,
                {
                    "PEGATTO_SOURCE_DB_URL": "postgresql://readonly:pw@host:5432/test",
                    "PEGATTO_R2_BUCKET": "pegatto-bucket",
                    "PEGATTO_R2_PUBLIC_URL": "   ",
                },
                clear=False,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect"
            ) as mock_connect,
        ):
            with self.assertRaises(CommandError) as ctx:
                call_command("import_pegatto_payload", stdout=StringIO())

        self.assertIn("PEGATTO_R2_PUBLIC_URL", str(ctx.exception))
        mock_connect.assert_not_called()

    def test_import_media_wraps_upload_value_and_client_errors_into_command_error(self):
        for exc in (
            ValueError("Unsupported media type."),
            ClientError(
                {"Error": {"Code": "InternalError", "Message": "R2 error"}},
                "PutObject",
            ),
        ):
            tables = _build_full_source_tables()
            fake_conn = _FakeConnection(tables)
            with (
                patch(
                    "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect",
                    return_value=fake_conn,
                ),
                patch(
                    "pegatto_cms.management.commands.import_pegatto_payload.requests.get",
                    side_effect=_mock_requests_get,
                ),
                patch(
                    "pegatto_cms.management.commands.import_pegatto_payload.upload_bytes_to_r2",
                    side_effect=exc,
                ) as mock_r2,
            ):
                with self.assertRaises(CommandError):
                    call_command(
                        "import_pegatto_payload",
                        source_db_url="postgresql://readonly:pw@host:5432/test",
                        stdout=StringIO(),
                    )
                self.assertEqual(mock_r2.call_args.kwargs["enforce_size_limit"], False)
                self.assertEqual(mock_r2.call_args.kwargs["fallback_resource_type"], "image")
            self.assertTrue(fake_conn.closed)

    def test_post_import_cloudinary_check_covers_media_and_product_demo_urls(self):
        # 1. Media.url with res.cloudinary.com
        tables = _build_full_source_tables()
        fake_conn = _FakeConnection(tables)

        def _leaky_r2_upload(raw_bytes, filename, content_type, key_hint=None, **kwargs):
            res = _mock_upload_bytes_to_r2(raw_bytes, filename, content_type, key_hint=key_hint, **kwargs)
            res["url"] = f"https://res.cloudinary.com/demo/image/upload/v1/{filename}"
            return res

        with (
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect",
                return_value=fake_conn,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.requests.get",
                side_effect=_mock_requests_get,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.upload_bytes_to_r2",
                side_effect=_leaky_r2_upload,
            ),
        ):
            with self.assertRaises(CommandError) as ctx:
                call_command(
                    "import_pegatto_payload",
                    source_db_url="postgresql://readonly:pw@host:5432/test",
                    stdout=StringIO(),
                )
        self.assertIn("media=4", str(ctx.exception))

        # 2. ProductDemo.thumbnail_url with res.cloudinary.com
        PegattoMedia.objects.all().delete()
        PegattoPost.objects.all().delete()
        PegattoProductDemo.objects.all().delete()
        stale_vid = PegattoMedia.objects.create(
            alt="Vid",
            filename="v.mp4",
            r2_key="media/v.mp4",
            url="https://pub.pegatto.in/media/v.mp4",
            mime_type="video/mp4",
            resource_type="video",
            filesize=10,
        )
        stale_demo = PegattoProductDemo.objects.create(
            title="Stale Demo",
            slug="stale-demo",
            product="education",
            video=stale_vid,
        )
        PegattoProductDemo.objects.filter(pk=stale_demo.pk).update(
            thumbnail_url="https://res.cloudinary.com/demo/image/upload/v1/stale.png"
        )
        fake_conn_2 = _FakeConnection(tables)
        with (
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect",
                return_value=fake_conn_2,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.requests.get",
                side_effect=_mock_requests_get,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.upload_bytes_to_r2",
                side_effect=_mock_upload_bytes_to_r2,
            ),
        ):
            with self.assertRaises(CommandError) as ctx_demo:
                call_command(
                    "import_pegatto_payload",
                    source_db_url="postgresql://readonly:pw@host:5432/test",
                    stdout=StringIO(),
                )
        self.assertIn("product_demos=1", str(ctx_demo.exception))

    def test_import_slug_whitespace_and_tag_slug_fallback_hygiene(self):
        tables = _build_full_source_tables()
        tables["tags"].append(
            {
                "id": 12,
                "name": "---",
                "slug": "###",
                "created_at": tables["tags"][0]["created_at"],
                "updated_at": tables["tags"][0]["updated_at"],
            }
        )
        tables["landing_pages"][0]["slug"] = "   "
        tables["product_demos"][0]["slug"] = "   "
        fake_conn = _FakeConnection(tables)

        with (
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect",
                return_value=fake_conn,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.requests.get",
                side_effect=_mock_requests_get,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.upload_bytes_to_r2",
                side_effect=_mock_upload_bytes_to_r2,
            ),
        ):
            call_command(
                "import_pegatto_payload",
                source_db_url="postgresql://readonly:pw@host:5432/test",
                stdout=StringIO(),
            )

        tag_12 = PegattoTag.objects.get(legacy_payload_id=12)
        self.assertEqual(tag_12.slug, "tag-12")
        lp = PegattoLandingPage.objects.get(legacy_payload_id=31)
        self.assertEqual(lp.slug, "k-12-schools")
        demo = PegattoProductDemo.objects.get(legacy_payload_id=41)
        self.assertEqual(demo.slug, "education-walkthrough")

    def test_skips_unfetchable_relative_media_url_without_crashing(self):
        tables = _build_full_source_tables()
        tables["media"].append(
            {
                "id": 999,
                "alt": "Dead local image",
                "caption": "",
                "notes": "",
                "category_id": None,
                "url": "/api/media/file/dead-local-file.jpg",
                "filename": "dead-local-file.jpg",
                "mime_type": "image/jpeg",
                "filesize": 1234,
                "width": 800,
                "height": 600,
                "cloudinary_url": None,
                "cloudinary_public_id": None,
                "resource_type": "image",
                "created_at": tables["media"][0]["created_at"],
                "updated_at": tables["media"][0]["updated_at"],
            }
        )
        tables["posts"][0]["meta_image_id"] = 999
        fake_conn = _FakeConnection(tables)
        stdout = StringIO()
        stderr = StringIO()

        with (
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.psycopg2.connect",
                return_value=fake_conn,
            ),
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.requests.get",
                side_effect=_mock_requests_get,
            ) as mock_get,
            patch(
                "pegatto_cms.management.commands.import_pegatto_payload.upload_bytes_to_r2",
                side_effect=_mock_upload_bytes_to_r2,
            ),
        ):
            call_command(
                "import_pegatto_payload",
                source_db_url="postgresql://readonly:pw@host:5432/test",
                stdout=stdout,
                stderr=stderr,
            )

        self.assertFalse(PegattoMedia.objects.filter(legacy_payload_id=999).exists())
        self.assertEqual(PegattoMedia.objects.count(), 4)
        post = PegattoPost.objects.get(legacy_payload_id=21)
        self.assertIsNone(post.meta_image)
        called_urls = [c.args[0] for c in mock_get.call_args_list]
        self.assertNotIn("/api/media/file/dead-local-file.jpg", called_urls)
        self.assertIn("media: created=4, updated=0, skipped=1", stdout.getvalue())
        self.assertIn("Skipping media 999", stderr.getvalue())
