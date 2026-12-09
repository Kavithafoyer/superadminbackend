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

from partner.models import Partner
from pegatto_cms.models import (
    PegattoAssessmentTemplate,
    PegattoAuthor,
    PegattoCategory,
    PegattoEmailConfig,
    PegattoEmailSettings,
    PegattoLandingPage,
    PegattoMedia,
    PegattoPost,
    PegattoProductDemo,
    PegattoTag,
)
from pegatto_cms.services.crypto import decrypt_secret, is_encrypted_secret

User = get_user_model()


def _make_png_bytes(width: int = 32, height: int = 16) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (width, height), color=(15, 95, 200)).save(buf, format="PNG")
    return buf.getvalue()


def _valid_landing_page_payload(**overrides) -> dict:
    payload = {
        "title": "School ERP Platform",
        "industry": "pegatto-education",
        "status": "published",
        "hero_h1": "Run every campus workflow in one place.",
        "hero_tagline": "Connect. Automate. Grow.",
        "hero_description": "Unified admissions, fees, attendance, and parent communication.",
        "problem_h2": "Disconnected spreadsheets slow schools down.",
        "problem_paragraphs": [
            {"text": "Admissions data sits in one tool while fees live in another."}
        ],
        "problem_pull_out": "Every duplicate entry costs administrative hours.",
        "inside_h2": "What Is Inside Pegatto Education",
        "inside_intro": "Everything below writes to that record. Nothing is entered twice.",
        "modules": [
            {"name": "Admissions", "description": "Track inquiries to enrollment."},
            {"name": "Fee Billing", "description": "Automated fee reminders and receipts."},
            {"name": "Attendance", "description": "Real-time daily register and alerts."},
            {"name": "Parent Portal", "description": "Instant circulars and fee status."},
        ],
        "roles_h2": "Built for Every User",
        "roles": [
            {"role": "Principal", "description": "Live campus KPIs across grades."},
            {"role": "Accountant", "description": "Zero-error daily reconciliation."},
            {"role": "Teacher", "description": "Attendance in under sixty seconds."},
        ],
        "faq_h2": "Frequently Asked Questions",
        "faq_items": [
            {"question": "How long does onboarding take?", "answer": "Typically 2 weeks."},
            {"question": "Can we import Excel sheets?", "answer": "Yes, CSV and XLSX."},
            {"question": "Is training included?", "answer": "Yes, live role-based sessions."},
        ],
        "cta_h2": "See Pegatto Education in action",
        "cta_description": "Book a personalized walkthrough with our implementation team.",
    }
    payload.update(overrides)
    return payload


def _valid_assessment_questions(count: int = 2) -> list[dict]:
    questions = []
    for i in range(count):
        questions.append(
            {
                "question": f"How integrated is workflow #{i + 1}?",
                "gap": f"Manual handoffs exist in workflow #{i + 1}.",
                "options": [
                    {"text": "Manual spreadsheets", "score": 0},
                    {"text": "Partially automated", "score": 1},
                    {"text": "Fully unified", "score": 2},
                ],
            }
        )
    return questions


class PegattoAdminContentApiTests(APITestCase):
    BASE = "/pegatto/pegatto-cms/admin"

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="pegatto_superadmin",
            email="admin@pegatto.in",
            password="StrongPassword123!",
            UserType="SuperAdmin",
        )
        self.partner = Partner.objects.create(
            Partner_Code="PEGPART01",
            Legal_Name="Pegatto Partner LLC",
            Primary_Email="partner@pegatto.in",
        )
        self.partner_user = User.objects.create_user(
            username="pegatto_partner_user",
            email="partneruser@pegatto.in",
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

    def test_all_admin_endpoints_reject_unauthenticated_and_partner_users(self):
        media = PegattoMedia.objects.create(
            alt="Seed media",
            filename="seed.png",
            r2_key="media/seed.png",
            url="/media/pegatto/seed.png",
            mime_type="image/png",
            filesize=128,
        )
        author = PegattoAuthor.objects.create(name="Seed Author", email="seed@pegatto.in")
        category = PegattoCategory.objects.create(name="Seed Category")
        tag = PegattoTag.objects.create(name="#seedtag")
        post = PegattoPost.objects.create(title="Seed Post")
        lp = PegattoLandingPage.objects.create(title="Seed LP", industry="pegatto-education")
        demo = PegattoProductDemo.objects.create(
            title="Seed Demo", product="education", video=media
        )
        tpl = PegattoAssessmentTemplate.objects.create(
            product="education",
            intro_heading="Readiness Check",
            intro_lead="Measure operational maturity.",
            questions=_valid_assessment_questions(1),
        )
        email_cfg = PegattoEmailConfig.objects.create(
            name="Primary SMTP",
            host="smtp.example.com",
            port=587,
            user="mailer@pegatto.in",
            from_email="noreply@pegatto.in",
        )

        endpoints = [
            ("get", f"{self.BASE}/media/"),
            ("post", f"{self.BASE}/media/"),
            ("get", f"{self.BASE}/media/{media.pk}/"),
            ("patch", f"{self.BASE}/media/{media.pk}/"),
            ("delete", f"{self.BASE}/media/{media.pk}/"),
            ("get", f"{self.BASE}/authors/"),
            ("post", f"{self.BASE}/authors/"),
            ("get", f"{self.BASE}/authors/{author.pk}/"),
            ("patch", f"{self.BASE}/authors/{author.pk}/"),
            ("delete", f"{self.BASE}/authors/{author.pk}/"),
            ("get", f"{self.BASE}/categories/"),
            ("post", f"{self.BASE}/categories/"),
            ("get", f"{self.BASE}/categories/{category.pk}/"),
            ("patch", f"{self.BASE}/categories/{category.pk}/"),
            ("delete", f"{self.BASE}/categories/{category.pk}/"),
            ("get", f"{self.BASE}/tags/"),
            ("post", f"{self.BASE}/tags/"),
            ("get", f"{self.BASE}/tags/{tag.pk}/"),
            ("patch", f"{self.BASE}/tags/{tag.pk}/"),
            ("delete", f"{self.BASE}/tags/{tag.pk}/"),
            ("get", f"{self.BASE}/posts/"),
            ("post", f"{self.BASE}/posts/"),
            ("get", f"{self.BASE}/posts/{post.pk}/"),
            ("patch", f"{self.BASE}/posts/{post.pk}/"),
            ("delete", f"{self.BASE}/posts/{post.pk}/"),
            ("get", f"{self.BASE}/landing-pages/"),
            ("post", f"{self.BASE}/landing-pages/"),
            ("get", f"{self.BASE}/landing-pages/{lp.pk}/"),
            ("patch", f"{self.BASE}/landing-pages/{lp.pk}/"),
            ("delete", f"{self.BASE}/landing-pages/{lp.pk}/"),
            ("get", f"{self.BASE}/product-demos/"),
            ("post", f"{self.BASE}/product-demos/"),
            ("get", f"{self.BASE}/product-demos/{demo.pk}/"),
            ("patch", f"{self.BASE}/product-demos/{demo.pk}/"),
            ("delete", f"{self.BASE}/product-demos/{demo.pk}/"),
            ("get", f"{self.BASE}/assessment-templates/"),
            ("post", f"{self.BASE}/assessment-templates/"),
            ("get", f"{self.BASE}/assessment-templates/{tpl.pk}/"),
            ("patch", f"{self.BASE}/assessment-templates/{tpl.pk}/"),
            ("delete", f"{self.BASE}/assessment-templates/{tpl.pk}/"),
            ("get", f"{self.BASE}/email-configs/"),
            ("post", f"{self.BASE}/email-configs/"),
            ("get", f"{self.BASE}/email-configs/{email_cfg.pk}/"),
            ("patch", f"{self.BASE}/email-configs/{email_cfg.pk}/"),
            ("delete", f"{self.BASE}/email-configs/{email_cfg.pk}/"),
            ("post", f"{self.BASE}/email-configs/{email_cfg.pk}/test/"),
            ("get", f"{self.BASE}/email-settings/"),
            ("patch", f"{self.BASE}/email-settings/"),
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

        # SuperAdmin -> 200 on list/settings reads
        self._auth_admin()
        for url in [
            f"{self.BASE}/media/",
            f"{self.BASE}/authors/",
            f"{self.BASE}/categories/",
            f"{self.BASE}/tags/",
            f"{self.BASE}/posts/",
            f"{self.BASE}/landing-pages/",
            f"{self.BASE}/product-demos/",
            f"{self.BASE}/assessment-templates/",
            f"{self.BASE}/email-configs/",
            f"{self.BASE}/email-settings/",
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, status.HTTP_200_OK, f"Expected 200 for {url}")

    def test_media_upload_filters_rollback_409_and_force_delete_clears_demo_thumbnail(self):
        self._auth_admin()
        cat = PegattoCategory.objects.create(name="Campus Assets")

        with tempfile.TemporaryDirectory() as tmp_dir, override_settings(
            MEDIA_ROOT=tmp_dir
        ), patch.dict(os.environ, {"PEGATTO_R2_BUCKET": ""}, clear=False):
            # Missing file or alt -> 400
            self.assertEqual(
                self.client.post(f"{self.BASE}/media/", {"alt": "No file"}, format="multipart").status_code,
                status.HTTP_400_BAD_REQUEST,
            )
            self.assertEqual(
                self.client.post(
                    f"{self.BASE}/media/",
                    {"file": SimpleUploadedFile("x.png", _make_png_bytes(), content_type="image/png")},
                    format="multipart",
                ).status_code,
                status.HTTP_400_BAD_REQUEST,
            )

            # Unsupported file type -> 400
            pdf_file = SimpleUploadedFile("brochure.pdf", b"%PDF-1.4\n", content_type="application/pdf")
            self.assertEqual(
                self.client.post(
                    f"{self.BASE}/media/",
                    {"file": pdf_file, "alt": "Brochure"},
                    format="multipart",
                ).status_code,
                status.HTTP_400_BAD_REQUEST,
            )

            # Oversized image (>2MB) -> 400
            oversized_img = SimpleUploadedFile("huge.png", _make_png_bytes(), content_type="image/png")
            with patch("pegatto_cms.services.r2_storage.MAX_IMAGE_UPLOAD_BYTES", 10):
                self.assertEqual(
                    self.client.post(
                        f"{self.BASE}/media/",
                        {"file": oversized_img, "alt": "Too large"},
                        format="multipart",
                    ).status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

            # Rollback R2 file if DB create fails, and ensure cleanup failure never masks DB exception
            rollback_png = SimpleUploadedFile("rollback.png", _make_png_bytes(), content_type="image/png")
            with patch("pegatto_cms.views.PegattoMedia.objects.create", side_effect=RuntimeError("DB down")), patch(
                "pegatto_cms.views.delete_media_file"
            ) as mock_rollback_del:
                with self.assertRaises(RuntimeError):
                    self.client.post(
                        f"{self.BASE}/media/",
                        {"file": rollback_png, "alt": "Rollback"},
                        format="multipart",
                    )
                mock_rollback_del.assert_called_once()

            rollback_png_2 = SimpleUploadedFile("rollback2.png", _make_png_bytes(), content_type="image/png")
            with patch("pegatto_cms.views.PegattoMedia.objects.create", side_effect=RuntimeError("DB down")), patch(
                "pegatto_cms.views.delete_media_file",
                side_effect=OSError("R2 cleanup failed"),
            ):
                with self.assertRaisesMessage(RuntimeError, "DB down"):
                    self.client.post(
                        f"{self.BASE}/media/",
                        {"file": rollback_png_2, "alt": "Rollback 2"},
                        format="multipart",
                    )

            # Valid image upload
            valid_png = SimpleUploadedFile("hero-banner.png", _make_png_bytes(64, 32), content_type="image/png")
            resp = self.client.post(
                f"{self.BASE}/media/",
                {
                    "file": valid_png,
                    "alt": "Hero Banner",
                    "caption": "Main banner",
                    "notes": "For blog",
                    "category": cat.pk,
                },
                format="multipart",
            )
            self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
            img_id = resp.data["id"]
            self.assertEqual(resp.data["resource_type"], "image")
            self.assertEqual(resp.data["width"], 64)
            self.assertEqual(resp.data["height"], 32)
            self.assertEqual(resp.data["category"], cat.pk)
            self.assertEqual(resp.data["created_by"], self.admin_user.pk)
            self.assertTrue((Path(tmp_dir) / resp.data["r2_key"]).is_file())

            # Valid video upload
            valid_vid = SimpleUploadedFile("walkthrough.mp4", b"\x00\x00\x00\x18ftypmp42", content_type="video/mp4")
            vid_resp = self.client.post(
                f"{self.BASE}/media/",
                {"file": valid_vid, "alt": "Walkthrough Video"},
                format="multipart",
            )
            self.assertEqual(vid_resp.status_code, status.HTTP_201_CREATED)
            vid_id = vid_resp.data["id"]
            self.assertEqual(vid_resp.data["resource_type"], "video")
            self.assertIsNone(vid_resp.data["width"])

            # Paginated list + search + resource_type + category filters
            list_resp = self.client.get(f"{self.BASE}/media/")
            self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(list_resp.data["count"], 2)

            self.assertEqual(self.client.get(f"{self.BASE}/media/?search=banner").data["count"], 1)
            self.assertEqual(self.client.get(f"{self.BASE}/media/?resource_type=video").data["count"], 1)
            self.assertEqual(self.client.get(f"{self.BASE}/media/?category={cat.pk}").data["count"], 1)

            # Reference image in inline post HTML AND ProductDemo.custom_thumbnail
            img_obj = PegattoMedia.objects.get(pk=img_id)
            vid_obj = PegattoMedia.objects.get(pk=vid_id)
            inline_post = PegattoPost.objects.create(
                title="Inline Media Post",
                slug="inline-media-post",
                content_html=f'<p>Look:</p><img src="{img_obj.url}" alt="Hero" />',
            )
            demo = PegattoProductDemo.objects.create(
                title="Campus Tour",
                product="education",
                video=vid_obj,
                custom_thumbnail=img_obj,
            )
            self.assertEqual(demo.thumbnail_url, img_obj.url)

            # Detail includes referenced_by (inline post + product demo)
            detail_resp = self.client.get(f"{self.BASE}/media/{img_id}/")
            self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
            ref_types = {(r["type"], r["id"]) for r in detail_resp.data["referenced_by"]}
            self.assertIn(("post_inline", inline_post.pk), ref_types)
            self.assertIn(("product_demo", demo.pk), ref_types)

            # PATCH caption without changing alt -> no revalidation
            with patch("pegatto_cms.views.trigger_revalidation") as mock_reval_noalt:
                patch_cap = self.client.patch(
                    f"{self.BASE}/media/{img_id}/",
                    {"caption": "Updated caption"},
                    format="json",
                )
            self.assertEqual(patch_cap.status_code, status.HTTP_200_OK)
            self.assertEqual(patch_cap.data["caption"], "Updated caption")
            self.assertFalse(patch_cap.data["revalidation"]["triggered"])
            mock_reval_noalt.assert_not_called()

            # PATCH alt -> triggers revalidation for referencing documents
            with patch(
                "pegatto_cms.views.trigger_revalidation",
                return_value={
                    "triggered": True,
                    "tags": ["pegatto:posts", "pegatto:post:inline-media-post", "pegatto:product-demos"],
                    "error": None,
                },
            ) as mock_reval_alt:
                patch_alt = self.client.patch(
                    f"{self.BASE}/media/{img_id}/",
                    {"alt": "Updated Hero Alt"},
                    format="json",
                )
            self.assertEqual(patch_alt.status_code, status.HTTP_200_OK)
            self.assertTrue(patch_alt.data["revalidation"]["triggered"])
            called_tags = mock_reval_alt.call_args[0][0]
            self.assertIn("pegatto:posts", called_tags)
            self.assertIn("pegatto:post:inline-media-post", called_tags)
            self.assertIn("pegatto:product-demos", called_tags)

            # DELETE without ?force=true -> 409 Conflict
            blocked = self.client.delete(f"{self.BASE}/media/{img_id}/")
            self.assertEqual(blocked.status_code, status.HTTP_409_CONFLICT)
            self.assertEqual(blocked.data["detail"], "Media is referenced by CMS documents.")
            self.assertTrue(PegattoMedia.objects.filter(pk=img_id).exists())

            # DELETE with ?force=true -> clears demo.thumbnail_url, deletes R2 + DB, triggers revalidation
            with patch("pegatto_cms.views.delete_media_file") as mock_del_r2, patch(
                "pegatto_cms.views.trigger_revalidation",
                return_value={"triggered": True, "tags": [], "error": None},
            ) as mock_reval_del:
                forced = self.client.delete(f"{self.BASE}/media/{img_id}/?force=true")
            self.assertEqual(forced.status_code, status.HTTP_204_NO_CONTENT)
            mock_del_r2.assert_called_once_with(img_obj.r2_key)
            mock_reval_del.assert_called_once()
            self.assertFalse(PegattoMedia.objects.filter(pk=img_id).exists())

            demo.refresh_from_db()
            self.assertIsNone(demo.custom_thumbnail)
            self.assertEqual(demo.thumbnail_url, "")

    def test_authors_categories_and_tags_crud_and_normalization(self):
        self._auth_admin()

        avatar = PegattoMedia.objects.create(
            alt="Author Avatar",
            filename="avatar.png",
            r2_key="media/avatar.png",
            url="https://cdn.pegatto.in/media/avatar.png",
            mime_type="image/png",
            resource_type="image",
            filesize=500,
        )

        # Authors CRUD + resolved_media
        a_resp = self.client.post(
            f"{self.BASE}/authors/",
            {
                "name": "Asha Rao",
                "email": "ASHA@Pegatto.in",
                "role": "author",
                "job_title": "Product Lead",
                "avatar": avatar.pk,
                "bio": "Writes on ERP automation.",
            },
            format="json",
        )
        self.assertEqual(a_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(a_resp.data["email"], "asha@pegatto.in")
        self.assertIn(str(avatar.pk), a_resp.data["resolved_media"])
        self.assertEqual(a_resp.data["resolved_media"][str(avatar.pk)]["url"], avatar.url)
        author_id = a_resp.data["id"]

        authors_list = self.client.get(f"{self.BASE}/authors/")
        self.assertEqual(authors_list.status_code, status.HTTP_200_OK)
        self.assertIsInstance(authors_list.data, list)  # unpaginated

        # Categories CRUD + pegatto:categories revalidation
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": ["pegatto:categories"], "error": None},
        ) as mock_cat_reval:
            c_resp = self.client.post(
                f"{self.BASE}/categories/",
                {"name": "Education ERP", "description": "School & university workflows"},
                format="json",
            )
        self.assertEqual(c_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(c_resp.data["slug"], "education-erp")
        self.assertTrue(c_resp.data["revalidation"]["triggered"])
        mock_cat_reval.assert_called_once_with(["pegatto:categories"])
        cat_id = c_resp.data["id"]

        # Duplicate slug category -> 400 (no 500 IntegrityError)
        dup_cat = self.client.post(
            f"{self.BASE}/categories/",
            {"name": "Education-ERP"},
            format="json",
        )
        self.assertEqual(dup_cat.status_code, status.HTTP_400_BAD_REQUEST)

        # Tags CRUD + #lowercase normalization + search + pegatto:tags revalidation
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": ["pegatto:tags"], "error": None},
        ) as mock_tag_reval:
            t_resp = self.client.post(
                f"{self.BASE}/tags/",
                {"name": "School ERP"},
                format="json",
            )
        self.assertEqual(t_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(t_resp.data["name"], "#schoolerp")
        self.assertEqual(t_resp.data["slug"], "schoolerp")
        mock_tag_reval.assert_called_once_with(["pegatto:tags"])
        tag_id = t_resp.data["id"]

        # Duplicate normalized tag -> 400
        self.assertEqual(
            self.client.post(f"{self.BASE}/tags/", {"name": "#schoolerp"}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        # Empty / hash-only tag -> 400 (and skips slug resolution when name failed)
        bad_tag = self.client.post(f"{self.BASE}/tags/", {"name": "###"}, format="json")
        self.assertEqual(bad_tag.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", bad_tag.data)
        self.assertNotIn("slug", bad_tag.data)

        self.client.post(f"{self.BASE}/tags/", {"name": "Campus Automation"}, format="json")
        tag_search = self.client.get(f"{self.BASE}/tags/?search=school")
        self.assertEqual(tag_search.status_code, status.HTTP_200_OK)
        self.assertIsInstance(tag_search.data, list)
        self.assertEqual(len(tag_search.data), 1)
        self.assertEqual(tag_search.data[0]["id"], tag_id)

        with patch("pegatto_cms.views.trigger_revalidation") as mock_del_tag_reval:
            self.assertEqual(
                self.client.delete(f"{self.BASE}/tags/{tag_id}/").status_code,
                status.HTTP_204_NO_CONTENT,
            )
        mock_del_tag_reval.assert_called_once_with(["pegatto:tags"])
        self.assertEqual(
            self.client.delete(f"{self.BASE}/categories/{cat_id}/").status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertEqual(
            self.client.delete(f"{self.BASE}/authors/{author_id}/").status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_posts_draft_vs_publish_sanitization_hydration_revalidation_and_indexnow(self):
        self._auth_admin()
        cat = PegattoCategory.objects.create(name="Product Guides")
        author = PegattoAuthor.objects.create(name="Riya Sen", email="riya@pegatto.in")
        tag = PegattoTag.objects.create(name="#edtech")
        feat_img = PegattoMedia.objects.create(
            alt="Featured Cover",
            filename="cover.png",
            r2_key="media/cover.png",
            url="https://cdn.pegatto.in/media/cover.png",
            mime_type="image/png",
            filesize=1024,
        )
        meta_img = PegattoMedia.objects.create(
            alt="OG Cover",
            filename="og.png",
            r2_key="media/og.png",
            url="https://cdn.pegatto.in/media/og.png",
            mime_type="image/png",
            filesize=1024,
        )

        # 1. Draft save with ONLY title succeeds + XSS sanitized + IndexNow NOT pinged
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": ["pegatto:posts", "pegatto:post:school-erp-checklist"], "error": None},
        ) as mock_reval, patch("pegatto_cms.views.ping_indexnow") as mock_indexnow:
            draft_resp = self.client.post(
                f"{self.BASE}/posts/",
                {
                    "title": "School ERP Checklist",
                    "status": "draft",
                    "content_html": '<p>Clean</p><script>alert(1)</script><a href="javascript:xss()" onclick="evil()">Read</a>',
                },
                format="json",
            )
        self.assertEqual(draft_resp.status_code, status.HTTP_201_CREATED)
        post_id = draft_resp.data["id"]
        self.assertEqual(draft_resp.data["slug"], "school-erp-checklist")
        self.assertEqual(draft_resp.data["status"], "draft")
        self.assertEqual(draft_resp.data["content_html"], "<p>Clean</p><a>Read</a>")
        self.assertIsNone(draft_resp.data["published_at"])
        self.assertFalse(draft_resp.data["indexnow"]["pinged"])
        mock_reval.assert_called_once_with(["pegatto:posts", "pegatto:post:school-erp-checklist"])
        mock_indexnow.assert_not_called()

        # 2. Attempting to publish incomplete draft -> 400
        incomplete_pub = self.client.patch(
            f"{self.BASE}/posts/{post_id}/",
            {"status": "published"},
            format="json",
        )
        self.assertEqual(incomplete_pub.status_code, status.HTTP_400_BAD_REQUEST)
        for req_field in ["excerpt", "featured_image", "category", "author"]:
            self.assertIn(req_field, incomplete_pub.data)

        # 3. Attempting to publish with script-only content_html (empty after sanitize) -> 400
        xss_only_pub = self.client.patch(
            f"{self.BASE}/posts/{post_id}/",
            {
                "status": "published",
                "excerpt": "Summary here",
                "content_html": "<script>alert(1)</script>",
                "featured_image": feat_img.pk,
                "category": cat.pk,
                "author": author.pk,
            },
            format="json",
        )
        self.assertEqual(xss_only_pub.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("content_html", xss_only_pub.data)

        # 4. Valid draft -> published transition sets published_at, hydrates summaries, pings IndexNow
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": [], "error": None},
        ) as mock_pub_reval, patch(
            "pegatto_cms.views.ping_indexnow",
            return_value={"pinged": True, "url": "https://pegatto.in/blog/school-erp-checklist", "error": None},
        ) as mock_pub_indexnow:
            pub_resp = self.client.patch(
                f"{self.BASE}/posts/{post_id}/",
                {
                    "status": "published",
                    "excerpt": "Complete checklist for schools.",
                    "content_html": "<h2>Checklist</h2><p>Step 1</p>",
                    "featured_image": feat_img.pk,
                    "meta_image": meta_img.pk,
                    "category": cat.pk,
                    "author": author.pk,
                    "tags": [tag.pk],
                    "featured": True,
                },
                format="json",
            )
        self.assertEqual(pub_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pub_resp.data["status"], "published")
        self.assertIsNotNone(pub_resp.data["published_at"])
        self.assertEqual(pub_resp.data["category_summary"], {"id": cat.pk, "name": cat.name, "slug": cat.slug})
        self.assertEqual(pub_resp.data["author_summary"], {"id": author.pk, "name": author.name, "email": author.email})
        self.assertEqual(pub_resp.data["tag_summaries"], [{"id": tag.pk, "name": tag.name, "slug": tag.slug}])
        self.assertIn(str(feat_img.pk), pub_resp.data["resolved_media"])
        self.assertIn(str(meta_img.pk), pub_resp.data["resolved_media"])
        self.assertTrue(pub_resp.data["indexnow"]["pinged"])
        mock_pub_reval.assert_called_once_with(["pegatto:posts", "pegatto:post:school-erp-checklist"])
        mock_pub_indexnow.assert_called_once_with("https://pegatto.in/blog/school-erp-checklist")

        # 5. Updating an ALREADY published post + changing slug revalidates BOTH old & new slugs, does NOT ping IndexNow
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": [], "error": None},
        ) as mock_upd_reval, patch("pegatto_cms.views.ping_indexnow") as mock_upd_indexnow:
            upd_resp = self.client.patch(
                f"{self.BASE}/posts/{post_id}/",
                {"slug": "school-erp-guide-2026"},
                format="json",
            )
        self.assertEqual(upd_resp.status_code, status.HTTP_200_OK)
        mock_upd_indexnow.assert_not_called()
        upd_tags = mock_upd_reval.call_args[0][0]
        self.assertIn("pegatto:posts", upd_tags)
        self.assertIn("pegatto:post:school-erp-guide-2026", upd_tags)
        self.assertIn("pegatto:post:school-erp-checklist", upd_tags)

        # 6. Non-blocking revalidation failure never aborts save
        with patch("pegatto_cms.views.trigger_revalidation", side_effect=RuntimeError("Webhook timeout")):
            safe_resp = self.client.patch(
                f"{self.BASE}/posts/{post_id}/",
                {"subtitle": "Updated safely"},
                format="json",
            )
        self.assertEqual(safe_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(safe_resp.data["subtitle"], "Updated safely")
        self.assertFalse(safe_resp.data["revalidation"]["triggered"])

        # 7. Filters on list
        PegattoPost.objects.create(title="Draft Only", status="draft")
        self.assertEqual(self.client.get(f"{self.BASE}/posts/?status=published").data["count"], 1)
        self.assertEqual(self.client.get(f"{self.BASE}/posts/?featured=true").data["count"], 1)
        self.assertEqual(self.client.get(f"{self.BASE}/posts/?category={cat.pk}").data["count"], 1)
        self.assertEqual(self.client.get(f"{self.BASE}/posts/?search=checklist").data["count"], 1)

        # 8. Delete triggers revalidation
        with patch("pegatto_cms.views.trigger_revalidation") as mock_del_reval:
            self.assertEqual(
                self.client.delete(f"{self.BASE}/posts/{post_id}/").status_code,
                status.HTTP_204_NO_CONTENT,
            )
        mock_del_reval.assert_called_once_with(["pegatto:posts", "pegatto:post:school-erp-guide-2026"])

    def test_landing_pages_draft_vs_publish_7_tab_validation_and_indexnow(self):
        self._auth_admin()
        tag = PegattoTag.objects.create(name="#hrms")

        # Missing industry on create -> 400
        self.assertEqual(
            self.client.post(f"{self.BASE}/landing-pages/", {"title": "No Industry"}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Draft save with only title + industry succeeds
        draft_resp = self.client.post(
            f"{self.BASE}/landing-pages/",
            {"title": "HRMS Payroll Hub", "industry": "pegatto-people", "status": "draft", "tags": [tag.pk]},
            format="json",
        )
        self.assertEqual(draft_resp.status_code, status.HTTP_201_CREATED)
        lp_id = draft_resp.data["id"]
        self.assertEqual(draft_resp.data["slug"], "hrms-payroll-hub")
        self.assertEqual(draft_resp.data["tag_summaries"], [{"id": tag.pk, "name": "#hrms", "slug": "hrms"}])

        # Attempt publish with missing copy & invalid array bounds -> 400
        bad_pub = self.client.patch(
            f"{self.BASE}/landing-pages/{lp_id}/",
            {
                "status": "published",
                "modules": [{"name": "Only one", "description": "Too few"}],
                "roles": [{"role": "HR", "description": "Too few"}],
                "faq_items": [{"question": "Q1", "answer": "A1"}],
            },
            format="json",
        )
        self.assertEqual(bad_pub.status_code, status.HTTP_400_BAD_REQUEST)
        for field in ["hero_h1", "hero_description", "problem_paragraphs", "modules", "roles", "faq_items", "cta_h2"]:
            self.assertIn(field, bad_pub.data)

        # Valid publish without images (images remain optional!) -> 200 + IndexNow /products/pegatto-people/...
        pub_payload = _valid_landing_page_payload(
            title="HRMS Payroll Hub",
            industry="pegatto-people",
            status="published",
        )
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": [], "error": None},
        ) as mock_lp_reval, patch(
            "pegatto_cms.views.ping_indexnow",
            return_value={"pinged": True, "url": "https://pegatto.in/products/pegatto-people/hrms-payroll-hub", "error": None},
        ) as mock_lp_indexnow:
            pub_resp = self.client.patch(
                f"{self.BASE}/landing-pages/{lp_id}/",
                pub_payload,
                format="json",
            )
        self.assertEqual(pub_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pub_resp.data["resolved_media"], {})
        mock_lp_reval.assert_called_once_with(
            ["pegatto:landing-pages:pegatto-people", "pegatto:landing-page:pegatto-people:hrms-payroll-hub"]
        )
        mock_lp_indexnow.assert_called_once_with("https://pegatto.in/products/pegatto-people/hrms-payroll-hub")

        # Filters on list
        self.assertEqual(
            self.client.get(f"{self.BASE}/landing-pages/?industry=pegatto-people&status=published").data["count"],
            1,
        )

    def test_product_demos_assessment_templates_email_configs_and_settings(self):
        self._auth_admin()

        vid = PegattoMedia.objects.create(
            alt="Demo Video",
            filename="demo.mp4",
            r2_key="media/demo.mp4",
            url="https://cdn.pegatto.in/media/demo.mp4",
            mime_type="video/mp4",
            resource_type="video",
            filesize=500000,
        )
        thumb = PegattoMedia.objects.create(
            alt="Demo Thumb",
            filename="thumb.png",
            r2_key="media/thumb.png",
            url="https://cdn.pegatto.in/media/thumb.png",
            mime_type="image/png",
            resource_type="image",
            filesize=1024,
        )

        # Product Demo requires video
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/product-demos/",
                {"title": "Missing Video", "product": "education"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": ["pegatto:product-demos"], "error": None},
        ) as mock_demo_reval:
            demo_resp = self.client.post(
                f"{self.BASE}/product-demos/",
                {
                    "title": "Education Walkthrough",
                    "product": "education",
                    "video": vid.pk,
                    "custom_thumbnail": thumb.pk,
                },
                format="json",
            )
        self.assertEqual(demo_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(demo_resp.data["thumbnail_url"], thumb.url)
        self.assertIn(str(vid.pk), demo_resp.data["resolved_media"])
        self.assertIn(str(thumb.pk), demo_resp.data["resolved_media"])
        mock_demo_reval.assert_called_once_with(["pegatto:product-demos"])
        demo_id = demo_resp.data["id"]

        # Clearing custom_thumbnail clears thumbnail_url
        patch_demo = self.client.patch(
            f"{self.BASE}/product-demos/{demo_id}/",
            {"custom_thumbnail": None},
            format="json",
        )
        self.assertEqual(patch_demo.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_demo.data["thumbnail_url"], "")

        # Assessment Template validation + question ID assignment/preservation
        bad_tpl = self.client.post(
            f"{self.BASE}/assessment-templates/",
            {
                "product": "education",
                "intro_heading": "Quiz",
                "intro_lead": "Lead",
                "questions": [
                    {
                        "question": "Too few options?",
                        "gap": "Gap",
                        "options": [{"text": "Only one", "score": 3}],
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(bad_tpl.status_code, status.HTTP_400_BAD_REQUEST)

        questions_input = _valid_assessment_questions(2)
        questions_input[0]["id"] = "custom-edu-q1"
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": ["pegatto:assessment:education"], "error": None},
        ) as mock_tpl_reval:
            tpl_resp = self.client.post(
                f"{self.BASE}/assessment-templates/",
                {
                    "product": "education",
                    "intro_heading": "Campus Readiness",
                    "intro_lead": "Assess your school processes in 2 minutes.",
                    "questions": questions_input,
                },
                format="json",
            )
        self.assertEqual(tpl_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(tpl_resp.data["questions"][0]["id"], "custom-edu-q1")
        self.assertEqual(tpl_resp.data["questions"][1]["id"], "education-q2")
        mock_tpl_reval.assert_called_once_with(["pegatto:assessment:education"])

        # EmailConfig encryption, password preservation, and test endpoint
        with patch.dict(os.environ, {"PEGATTO_EMAIL_ENCRYPTION_KEY": "pegatto-test-key"}, clear=False):
            cfg_resp = self.client.post(
                f"{self.BASE}/email-configs/",
                {
                    "name": "Default SMTP",
                    "purpose": "default",
                    "is_active": True,
                    "is_default": True,
                    "host": "smtp.pegatto.in",
                    "port": 587,
                    "secure": False,
                    "user": "noreply@pegatto.in",
                    "password": "my-smtp-secret",
                    "from_name": "Pegatto",
                    "from_email": "noreply@pegatto.in",
                },
                format="json",
            )
            self.assertEqual(cfg_resp.status_code, status.HTTP_201_CREATED)
            self.assertTrue(cfg_resp.data["has_password"])
            self.assertNotIn("password", cfg_resp.data)
            self.assertNotIn("password_encrypted", cfg_resp.data)
            cfg_id = cfg_resp.data["id"]

            cfg = PegattoEmailConfig.objects.get(pk=cfg_id)
            self.assertTrue(is_encrypted_secret(cfg.password_encrypted))
            self.assertEqual(decrypt_secret(cfg.password_encrypted), "my-smtp-secret")
            orig_cipher = cfg.password_encrypted

            # Blank password preserves encrypted secret
            patch_cfg = self.client.patch(
                f"{self.BASE}/email-configs/{cfg_id}/",
                {"from_name": "Pegatto CMS", "password": ""},
                format="json",
            )
            self.assertEqual(patch_cfg.status_code, status.HTTP_200_OK)
            cfg.refresh_from_db()
            self.assertEqual(cfg.password_encrypted, orig_cipher)

            with patch(
                "pegatto_cms.views.verify_and_send_test_email",
                return_value={"ok": True, "error": None},
            ) as mock_verify:
                ok_test = self.client.post(
                    f"{self.BASE}/email-configs/{cfg_id}/test/",
                    {"to": "qa@pegatto.in"},
                    format="json",
                )
            self.assertEqual(ok_test.status_code, status.HTTP_200_OK)
            self.assertEqual(ok_test.data, {"ok": True, "error": None})
            mock_verify.assert_called_once_with(cfg, "qa@pegatto.in")

            with patch(
                "pegatto_cms.views.verify_and_send_test_email",
                return_value={"ok": False, "error": "535 Bad credentials"},
            ):
                fail_test = self.client.post(
                    f"{self.BASE}/email-configs/{cfg_id}/test/",
                    {"to": "qa@pegatto.in"},
                    format="json",
                )
            self.assertEqual(fail_test.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(fail_test.data, {"ok": False, "error": "535 Bad credentials"})

        # EmailSettings singleton GET/PATCH + validation
        settings_get = self.client.get(f"{self.BASE}/email-settings/")
        self.assertEqual(settings_get.status_code, status.HTTP_200_OK)
        self.assertEqual(settings_get.data["recipient_emails"], ["admin@pegatto.in"])

        self.assertEqual(
            self.client.patch(
                f"{self.BASE}/email-settings/",
                {"recipient_emails": []},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                f"{self.BASE}/email-settings/",
                {"recipient_emails": ["not-an-email"]},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        settings_patch = self.client.patch(
            f"{self.BASE}/email-settings/",
            {
                "enabled": False,
                "recipient_emails": ["Ops@Pegatto.in", "sales@pegatto.in", "ops@pegatto.in"],
                "notify_newsletter": True,
            },
            format="json",
        )
        self.assertEqual(settings_patch.status_code, status.HTTP_200_OK)
        self.assertFalse(settings_patch.data["enabled"])
        self.assertEqual(settings_patch.data["recipient_emails"], ["ops@pegatto.in", "sales@pegatto.in"])
        self.assertTrue(settings_patch.data["notify_newsletter"])
        self.assertEqual(PegattoEmailSettings.objects.count(), 1)

    def test_edge_cases_landing_page_slots_cta_variants_bool_score_and_put_preservation(self):
        self._auth_admin()

        imgs = [
            PegattoMedia.objects.create(
                alt=f"Slot {i}",
                filename=f"slot-{i}.png",
                r2_key=f"media/slot-{i}.png",
                url=f"https://cdn.pegatto.in/media/slot-{i}.png",
                mime_type="image/png",
                filesize=256,
            )
            for i in range(4)
        ]

        # Non-pegatto-people industry IndexNow URL + all 4 resolved_media slots
        edu_payload = _valid_landing_page_payload(
            title="Campus Ops Suite",
            industry="pegatto-education",
            hero_image=imgs[0].pk,
            inside_image=imgs[1].pk,
            roles_image=imgs[2].pk,
            meta_image=imgs[3].pk,
        )
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": [], "error": None},
        ), patch(
            "pegatto_cms.views.ping_indexnow",
            return_value={"pinged": True, "url": "https://pegatto.in/industries/pegatto-education/campus-ops-suite", "error": None},
        ) as mock_edu_indexnow:
            edu_resp = self.client.post(f"{self.BASE}/landing-pages/", edu_payload, format="json")
        self.assertEqual(edu_resp.status_code, status.HTTP_201_CREATED)
        for img in imgs:
            self.assertIn(str(img.pk), edu_resp.data["resolved_media"])
        mock_edu_indexnow.assert_called_once_with(
            "https://pegatto.in/industries/pegatto-education/campus-ops-suite"
        )

        # Over-limit copy on published landing page -> 400
        too_long = self.client.patch(
            f"{self.BASE}/landing-pages/{edu_resp.data['id']}/",
            {"hero_description": "x" * 601, "problem_pull_out": "y" * 351},
            format="json",
        )
        self.assertEqual(too_long.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("hero_description", too_long.data)
        self.assertIn("problem_pull_out", too_long.data)

        # Post invalid CTA variant -> 400; valid CTA + unpublish does not ping IndexNow
        bad_cta = self.client.post(
            f"{self.BASE}/posts/",
            {"title": "CTA Post", "cta": {"variant": "danger"}},
            format="json",
        )
        self.assertEqual(bad_cta.status_code, status.HTTP_400_BAD_REQUEST)

        # Assessment template rejects boolean score and empty/oversized question lists
        bool_score = self.client.post(
            f"{self.BASE}/assessment-templates/",
            {
                "product": "it",
                "intro_heading": "IT Check",
                "intro_lead": "Assess IT ops",
                "questions": [
                    {
                        "question": "Q1?",
                        "gap": "Gap 1",
                        "options": [
                            {"text": "Yes", "score": True},
                            {"text": "No", "score": 0},
                        ],
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(bool_score.status_code, status.HTTP_400_BAD_REQUEST)

        empty_questions = self.client.post(
            f"{self.BASE}/assessment-templates/",
            {
                "product": "it",
                "intro_heading": "IT Check",
                "intro_lead": "Assess IT ops",
                "questions": [],
            },
            format="json",
        )
        self.assertEqual(empty_questions.status_code, status.HTTP_400_BAD_REQUEST)

        # EmailConfig PUT without password preserves password_encrypted, PATCH with new password rotates
        with patch.dict(os.environ, {"PEGATTO_EMAIL_ENCRYPTION_KEY": "pegatto-test-key"}, clear=False):
            cfg_resp = self.client.post(
                f"{self.BASE}/email-configs/",
                {
                    "name": "Rotation SMTP",
                    "purpose": "notifications",
                    "host": "smtp.pegatto.in",
                    "port": 587,
                    "password": "initial-secret",
                    "from_email": "alerts@pegatto.in",
                },
                format="json",
            )
            cfg_id = cfg_resp.data["id"]
            cfg = PegattoEmailConfig.objects.get(pk=cfg_id)
            orig_cipher = cfg.password_encrypted

            put_resp = self.client.put(
                f"{self.BASE}/email-configs/{cfg_id}/",
                {
                    "name": "Rotation SMTP",
                    "purpose": "notifications",
                    "is_active": True,
                    "is_default": False,
                    "host": "smtp.pegatto.in",
                    "port": 587,
                    "secure": False,
                    "user": "",
                    "from_name": "Alerts",
                    "from_email": "alerts@pegatto.in",
                    "reply_to": "",
                },
                format="json",
            )
            self.assertEqual(put_resp.status_code, status.HTTP_200_OK)
            cfg.refresh_from_db()
            self.assertEqual(cfg.password_encrypted, orig_cipher)

            rot_resp = self.client.patch(
                f"{self.BASE}/email-configs/{cfg_id}/",
                {"password": "rotated-secret"},
                format="json",
            )
            self.assertEqual(rot_resp.status_code, status.HTTP_200_OK)
            cfg.refresh_from_db()
            self.assertNotEqual(cfg.password_encrypted, orig_cipher)
            self.assertEqual(decrypt_secret(cfg.password_encrypted), "rotated-secret")

    def test_list_query_params_do_not_break_detail_or_write_refetch(self):
        self._auth_admin()

        # 1. POST /admin/tags/?search=nomatch creating #schoolerp must return 201
        tag_resp = self.client.post(
            f"{self.BASE}/tags/?search=nomatch",
            {"name": "School ERP"},
            format="json",
        )
        self.assertEqual(tag_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(tag_resp.data["name"], "#schoolerp")

        # 2. Posts: POST draft with ?status=published, PATCH publish with ?status=draft, GET/PATCH/DELETE detail with non-matching ?status=draft
        cat = PegattoCategory.objects.create(name="Updates")
        author = PegattoAuthor.objects.create(name="Editor", email="editor@pegatto.in")
        img = PegattoMedia.objects.create(
            alt="Post Img",
            filename="post.png",
            r2_key="media/post.png",
            url="https://cdn.pegatto.in/media/post.png",
            mime_type="image/png",
            filesize=512,
        )
        post_create = self.client.post(
            f"{self.BASE}/posts/?status=published",
            {
                "title": "Draft Post With Mismatched Query",
                "status": "draft",
                "excerpt": "Excerpt text",
                "content_html": "<p>Body</p>",
                "featured_image": img.pk,
                "category": cat.pk,
                "author": author.pk,
            },
            format="json",
        )
        self.assertEqual(post_create.status_code, status.HTTP_201_CREATED)
        post_id = post_create.data["id"]

        post_pub = self.client.patch(
            f"{self.BASE}/posts/{post_id}/?status=draft",
            {"status": "published"},
            format="json",
        )
        self.assertEqual(post_pub.status_code, status.HTTP_200_OK)
        self.assertEqual(post_pub.data["status"], "published")

        post_get = self.client.get(f"{self.BASE}/posts/{post_id}/?status=draft&search=nomatch")
        self.assertEqual(post_get.status_code, status.HTTP_200_OK)
        self.assertEqual(post_get.data["id"], post_id)

        post_del = self.client.delete(f"{self.BASE}/posts/{post_id}/?status=draft")
        self.assertEqual(post_del.status_code, status.HTTP_204_NO_CONTENT)

        # 3. Landing Pages: POST draft with ?status=published, PATCH publish with ?status=draft, GET/DELETE detail with non-matching filters
        lp_create = self.client.post(
            f"{self.BASE}/landing-pages/?status=published&industry=pegatto-it",
            _valid_landing_page_payload(
                title="Education LP Draft",
                industry="pegatto-education",
                status="draft",
            ),
            format="json",
        )
        self.assertEqual(lp_create.status_code, status.HTTP_201_CREATED)
        lp_id = lp_create.data["id"]

        lp_pub = self.client.patch(
            f"{self.BASE}/landing-pages/{lp_id}/?status=draft",
            {"status": "published"},
            format="json",
        )
        self.assertEqual(lp_pub.status_code, status.HTTP_200_OK)
        self.assertEqual(lp_pub.data["status"], "published")

        lp_get = self.client.get(
            f"{self.BASE}/landing-pages/{lp_id}/?status=draft&industry=pegatto-it&search=nomatch"
        )
        self.assertEqual(lp_get.status_code, status.HTTP_200_OK)
        self.assertEqual(lp_get.data["id"], lp_id)

        lp_del = self.client.delete(f"{self.BASE}/landing-pages/{lp_id}/?status=draft")
        self.assertEqual(lp_del.status_code, status.HTTP_204_NO_CONTENT)
