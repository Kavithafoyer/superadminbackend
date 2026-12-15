import os
from datetime import datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.db import IntegrityError
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from pegatto_cms.models import (
    PegattoAssessmentSubmission,
    PegattoAssessmentTemplate,
    PegattoAuthor,
    PegattoCategory,
    PegattoComment,
    PegattoLandingPage,
    PegattoMedia,
    PegattoNewsletterSubscriber,
    PegattoPost,
    PegattoProductDemo,
    PegattoTag,
)


class PegattoPublicApiTests(APITestCase):
    BASE = "/api/pegatto-cms/public"
    API_KEY = "test-public-pegatto-api-key"

    def setUp(self):
        super().setUp()
        self.env_patcher = patch.dict(
            os.environ,
            {
                "PEGATTO_CMS_API_KEY": self.API_KEY,
                "PEGATTO_SITE_URL": "https://pegatto.in",
            },
            clear=False,
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

        self.client = APIClient()
        self.client.credentials(HTTP_X_PEGATTO_CMS_KEY=self.API_KEY)

        self.media_counter = 0

    def _create_media(self, name: str, resource_type: str = "image", alt: str = "Alt") -> PegattoMedia:
        self.media_counter += 1
        ext = "mp4" if resource_type == "video" else "png"
        mime = "video/mp4" if resource_type == "video" else "image/png"
        return PegattoMedia.objects.create(
            alt=alt,
            filename=f"{name}.{ext}",
            r2_key=f"media/{name}-{self.media_counter}.{ext}",
            url=f"https://cdn.pegatto.in/media/{name}-{self.media_counter}.{ext}",
            mime_type=mime,
            resource_type=resource_type,
            filesize=2048,
            width=1200 if resource_type == "image" else None,
            height=630 if resource_type == "image" else None,
        )

    def _create_post(
        self,
        title: str,
        *,
        slug: str | None = None,
        status_val: str = "published",
        category: PegattoCategory | None = None,
        author: PegattoAuthor | None = None,
        featured_image: PegattoMedia | None = None,
        meta_image: PegattoMedia | None = None,
        tags: list[PegattoTag] | None = None,
        published_at: datetime | None = None,
        **extra,
    ) -> PegattoPost:
        post = PegattoPost.objects.create(
            title=title,
            slug=slug or "",
            status=status_val,
            category=category,
            author=author,
            featured_image=featured_image,
            meta_image=meta_image,
            published_at=published_at,
            excerpt=extra.pop("excerpt", f"Excerpt for {title}"),
            content_html=extra.pop("content_html", f"<p>Body for {title}</p>"),
            **extra,
        )
        if tags:
            post.tags.set(tags)
        return post

    def _create_landing_page(
        self,
        title: str,
        *,
        slug: str | None = None,
        industry: str = "pegatto-education",
        status_val: str = "published",
        tags: list[PegattoTag] | None = None,
        hero_image: PegattoMedia | None = None,
        inside_image: PegattoMedia | None = None,
        roles_image: PegattoMedia | None = None,
        **extra,
    ) -> PegattoLandingPage:
        lp = PegattoLandingPage.objects.create(
            title=title,
            slug=slug or "",
            industry=industry,
            status=status_val,
            hero_h1=extra.pop("hero_h1", f"{title} H1"),
            hero_tagline=extra.pop("hero_tagline", "Connect. Automate. Grow."),
            hero_description=extra.pop("hero_description", "Hero description copy"),
            hero_image=hero_image,
            inside_image=inside_image,
            roles_image=roles_image,
            problem_h2=extra.pop("problem_h2", "Problem H2"),
            problem_paragraphs=extra.pop("problem_paragraphs", [{"text": "Problem paragraph 1"}]),
            problem_pull_out=extra.pop("problem_pull_out", "Pull out quote"),
            inside_h2=extra.pop("inside_h2", "Inside H2"),
            inside_intro=extra.pop("inside_intro", "Inside intro"),
            modules=extra.pop(
                "modules",
                [
                    {"name": "M1", "description": "D1"},
                    {"name": "M2", "description": "D2"},
                    {"name": "M3", "description": "D3"},
                    {"name": "M4", "description": "D4"},
                ],
            ),
            roles_h2=extra.pop("roles_h2", "Roles H2"),
            roles=extra.pop(
                "roles",
                [
                    {"role": "Principal", "description": "R1"},
                    {"role": "Teacher", "description": "R2"},
                    {"role": "Parent", "description": "R3"},
                ],
            ),
            faq_h2=extra.pop("faq_h2", "Frequently Asked Questions"),
            faq_items=extra.pop(
                "faq_items",
                [
                    {"question": "Q1?", "answer": "A1"},
                    {"question": "Q2?", "answer": "A2"},
                    {"question": "Q3?", "answer": "A3"},
                ],
            ),
            cta_h2=extra.pop("cta_h2", "CTA H2"),
            cta_description=extra.pop("cta_description", "CTA desc"),
            **extra,
        )
        if tags:
            lp.tags.set(tags)
        return lp

    # ------------------------------------------------------------------
    # 1. API Key & Method Security (Fail-Closed)
    # ------------------------------------------------------------------
    @override_settings(DEBUG=False)
    def test_public_endpoints_enforce_api_key_and_fail_closed_in_prod(self):
        endpoints = [
            ("get", f"{self.BASE}/posts/"),
            ("get", f"{self.BASE}/posts/any-slug/"),
            ("get", f"{self.BASE}/landing-pages/"),
            ("get", f"{self.BASE}/landing-pages/pegatto-education/any-slug/"),
            ("get", f"{self.BASE}/product-demos/"),
            ("get", f"{self.BASE}/categories/"),
            ("get", f"{self.BASE}/tags/"),
            ("get", f"{self.BASE}/assessment-templates/education/"),
            ("get", f"{self.BASE}/comments/any-slug/"),
            ("post", f"{self.BASE}/comments/"),
            ("post", f"{self.BASE}/comments/1/like/"),
            ("post", f"{self.BASE}/contact/"),
            ("post", f"{self.BASE}/newsletter/"),
            ("post", f"{self.BASE}/assessment/"),
            ("post", f"{self.BASE}/assessment/book-demo/"),
            ("post", f"{self.BASE}/partners/register/"),
        ]

        # Missing or wrong API key -> 403
        self.client.credentials()
        for method, url in endpoints:
            resp = getattr(self.client, method)(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_403_FORBIDDEN,
                f"Expected 403 without key for {method.upper()} {url}, got {resp.status_code}",
            )

        self.client.credentials(HTTP_X_PEGATTO_CMS_KEY="wrong-key")
        for method, url in endpoints:
            resp = getattr(self.client, method)(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_403_FORBIDDEN,
                f"Expected 403 with wrong key for {method.upper()} {url}, got {resp.status_code}",
            )

        # Unset PEGATTO_CMS_API_KEY in prod (DEBUG=False) -> fail closed 403
        with patch.dict(os.environ, {"PEGATTO_CMS_API_KEY": ""}, clear=False):
            self.client.credentials(HTTP_X_PEGATTO_CMS_KEY=self.API_KEY)
            resp = self.client.get(f"{self.BASE}/posts/")
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_public_endpoints_reject_unsupported_http_methods(self):
        self.assertEqual(
            self.client.post(f"{self.BASE}/posts/", {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/contact/").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    # ------------------------------------------------------------------
    # 2. Public Posts (GET posts/ & GET posts/<slug>/)
    # ------------------------------------------------------------------
    def test_public_posts_list_unpaginated_sorted_excludes_drafts_and_matches_contract(self):
        cat = PegattoCategory.objects.create(name="Education", description="Edu guides")
        tag1 = PegattoTag.objects.create(name="SchoolERP")
        tag2 = PegattoTag.objects.create(name="Admissions")
        avatar = self._create_media("avatar", alt="Author Avatar")
        hero = self._create_media("hero", alt="Featured Alt")
        og = self._create_media("og", alt="OG Image")
        author = PegattoAuthor.objects.create(
            name="Meera Nair",
            email="meera@pegatto.in",
            role="author",
            job_title="Head of Product",
            avatar=avatar,
            bio="Writes on connected campuses.",
            linkedin="https://linkedin.com/in/meeranair",
        )

        base_dt = datetime(2026, 12, 9, 10, 0, 0, tzinfo=dt_timezone.utc)
        # Create 12 published posts (>10 to prove pagination_class = None) + 2 drafts
        for idx in range(1, 13):
            self._create_post(
                f"Published Post {idx}",
                slug=f"published-post-{idx}",
                status_val="published",
                published_at=base_dt - timedelta(days=12 - idx),
                category=cat if idx == 12 else None,
                author=author if idx == 12 else None,
                featured_image=hero if idx == 12 else None,
                meta_image=og if idx == 12 else None,
                tags=[tag1, tag2] if idx == 12 else [],
                subtitle="Subheading" if idx == 12 else "",
                read_time="7 min read",
                featured=(idx == 12),
                must_read=(idx == 12),
                trending=(idx == 12),
                views=420 if idx == 12 else idx,
                cta=(
                    {
                        "badge": "Pegatto Edu",
                        "title": "See it live",
                        "description": "Book a walkthrough",
                        "label": "Book Demo",
                        "href": "/contact?intent=demo",
                        "variant": "accent",
                    }
                    if idx == 12
                    else {}
                ),
                primary_keyword="school erp" if idx == 12 else "",
                secondary_keywords="admissions, fees, attendance" if idx == 12 else "",
                canonical_url="https://pegatto.in/blog/published-post-12" if idx == 12 else "",
                meta_title="Meta Title 12" if idx == 12 else "",
                meta_description="Meta Desc 12" if idx == 12 else "",
            )

        self._create_post("Secret Draft 1", slug="secret-draft-1", status_val="draft")
        self._create_post("Secret Draft 2", slug="secret-draft-2", status_val="draft")

        resp = self.client.get(f"{self.BASE}/posts/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(resp.data, list)
        self.assertEqual(len(resp.data), 12)

        returned_slugs = [p["slug"] for p in resp.data]
        self.assertNotIn("secret-draft-1", returned_slugs)
        self.assertNotIn("secret-draft-2", returned_slugs)
        # Newest first (-published_at, -id)
        self.assertEqual(returned_slugs[0], "published-post-12")
        self.assertEqual(returned_slugs[-1], "published-post-1")

        newest = resp.data[0]
        self.assertIsInstance(newest["id"], str)
        self.assertEqual(newest["title"], "Published Post 12")
        self.assertEqual(newest["subtitle"], "Subheading")
        self.assertEqual(newest["excerpt"], "Excerpt for Published Post 12")
        self.assertEqual(newest["content"], "<p>Body for Published Post 12</p>")
        self.assertEqual(newest["category"], "Education")
        self.assertEqual(set(newest["tags"]), {"#schoolerp", "#admissions"})
        self.assertEqual(newest["author"], "Meera Nair")
        self.assertEqual(newest["authorAvatar"], avatar.url)
        self.assertEqual(newest["authorRole"], "Head of Product")
        self.assertEqual(newest["authorBio"], "Writes on connected campuses.")
        self.assertEqual(newest["authorLinkedin"], "https://linkedin.com/in/meeranair")
        self.assertEqual(newest["date"], "Dec 9, 2026")
        self.assertEqual(newest["dateIso"], "2026-12-09")
        self.assertEqual(newest["readTime"], "7 min read")
        self.assertEqual(newest["imageSrc"], hero.url)
        self.assertEqual(newest["imageAlt"], "Featured Alt")
        self.assertTrue(newest["featured"])
        self.assertTrue(newest["mustRead"])
        self.assertTrue(newest["trending"])
        self.assertEqual(newest["views"], 420)
        self.assertEqual(
            newest["cta"],
            {
                "badge": "Pegatto Edu",
                "title": "See it live",
                "description": "Book a walkthrough",
                "label": "Book Demo",
                "href": "/contact?intent=demo",
                "variant": "accent",
            },
        )
        self.assertEqual(
            newest["seo"],
            {
                "metaTitle": "Meta Title 12",
                "metaDescription": "Meta Desc 12",
                "ogTitle": "Meta Title 12",
                "ogDescription": "Meta Desc 12",
                "ogImage": og.url,
                "focusKeyword": "school erp",
                "secondaryKeywords": ["admissions", "fees", "attendance"],
                "canonicalUrl": "https://pegatto.in/blog/published-post-12",
            },
        )
        self.assertIn("updatedAt", newest)

        # Fallback defaults on minimal post (no category/author/featured_image)
        oldest = resp.data[-1]
        self.assertEqual(oldest["category"], "General")
        self.assertEqual(oldest["author"], "Pegatto Team")
        self.assertEqual(oldest["imageSrc"], "")
        self.assertEqual(oldest["imageAlt"], "Published Post 1")
        self.assertEqual(oldest["seo"]["secondaryKeywords"], [])

    def test_public_post_detail_returns_published_and_hides_drafts(self):
        self._create_post(
            "Live Article",
            slug="live-article",
            status_val="published",
            published_at=None,
        )
        self._create_post("Draft Article", slug="draft-article", status_val="draft")

        resp = self.client.get(f"{self.BASE}/posts/live-article/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["slug"], "live-article")
        self.assertEqual(resp.data["date"], "Recent")

        self.assertEqual(
            self.client.get(f"{self.BASE}/posts/draft-article/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/posts/does-not-exist/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # ------------------------------------------------------------------
    # 3. Public Landing Pages & relatedPosts Scoring
    # ------------------------------------------------------------------
    def test_public_landing_pages_list_unpaginated_filter_and_shape(self):
        hero_img = self._create_media("lp-hero")
        inside_img = self._create_media("lp-inside")
        roles_img = self._create_media("lp-roles")
        tag = PegattoTag.objects.create(name="HRMS")

        for idx in range(1, 12):
            self._create_landing_page(
                f"Edu Page {idx}",
                slug=f"edu-page-{idx}",
                industry="pegatto-education",
                status_val="published",
            )
        self._create_landing_page(
            "People HRMS",
            slug="attendance-payroll",
            industry="pegatto-people",
            status_val="published",
            tags=[tag],
            hero_image=hero_img,
            inside_image=inside_img,
            roles_image=roles_img,
            primary_keyword="hr attendance",
            secondary_keywords="payroll, leave",
            meta_title="People HRMS Tag",
            meta_description="People meta desc",
        )
        self._create_landing_page(
            "Draft People Page",
            slug="draft-people",
            industry="pegatto-people",
            status_val="draft",
        )

        # Unfiltered returns all 12 published pages unpaginated (excludes draft)
        all_resp = self.client.get(f"{self.BASE}/landing-pages/")
        self.assertEqual(all_resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(all_resp.data, list)
        self.assertEqual(len(all_resp.data), 12)
        self.assertNotIn("draft-people", [p["slug"] for p in all_resp.data])

        # Filtered by industry
        people_resp = self.client.get(f"{self.BASE}/landing-pages/?industry=pegatto-people")
        self.assertEqual(people_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(people_resp.data), 1)
        item = people_resp.data[0]
        self.assertEqual(item["slug"], "attendance-payroll")
        self.assertEqual(item["industry"], "pegatto-people")
        self.assertTrue(item["canonicalUrl"].endswith("/products/pegatto-people/attendance-payroll"))
        self.assertEqual(item["primaryKeyword"], "hr attendance")
        self.assertEqual(item["secondaryKeywords"], ["payroll", "leave"])
        self.assertEqual(item["titleTag"], "People HRMS Tag")
        self.assertEqual(item["metaDescription"], "People meta desc")
        self.assertEqual(item["tags"], ["#hrms"])
        self.assertEqual(item["hero"]["heroImageUrl"], hero_img.url)
        self.assertEqual(item["problem"]["paragraphs"], ["Problem paragraph 1"])
        self.assertEqual(item["problem"]["pullOut"], "Pull out quote")
        self.assertEqual(item["whatIsInside"]["insideImageUrl"], inside_img.url)
        self.assertEqual(len(item["whatIsInside"]["modules"]), 4)
        self.assertEqual(item["builtForEveryUser"]["rolesImageUrl"], roles_img.url)
        self.assertEqual(len(item["builtForEveryUser"]["roles"]), 3)
        self.assertEqual(item["faq"]["h2"], "Frequently Asked Questions")
        self.assertEqual(len(item["faq"]["items"]), 3)
        self.assertEqual(item["finalCta"]["h2"], "CTA H2")
        self.assertIn("updatedAt", item)

        # Default canonical for non-people industry
        edu_resp = self.client.get(f"{self.BASE}/landing-pages/?industry=pegatto-education")
        self.assertTrue(
            edu_resp.data[0]["canonicalUrl"].startswith("https://pegatto.in/industries/pegatto-education/")
        )

    def test_public_landing_page_detail_related_posts_scoring_and_draft_exclusion(self):
        edu_cat = PegattoCategory.objects.create(name="Education")
        retail_cat = PegattoCategory.objects.create(name="Retail")
        t_erp = PegattoTag.objects.create(name="SchoolERP")
        t_fees = PegattoTag.objects.create(name="Fees")
        t_other = PegattoTag.objects.create(name="POS")

        lp = self._create_landing_page(
            "School Fee Management",
            slug="school-fee-management",
            industry="pegatto-education",
            status_val="published",
            tags=[t_erp, t_fees],
        )
        self._create_landing_page(
            "Draft LP",
            slug="draft-lp",
            industry="pegatto-education",
            status_val="draft",
        )

        now = timezone.now()
        # Score = 3 + 3 + 1 = 7
        p_best = self._create_post(
            "Best Match",
            slug="best-match",
            category=edu_cat,
            tags=[t_erp, t_fees],
            published_at=now - timedelta(days=5),
        )
        # Score = 3 + 0 = 3
        p_mid = self._create_post(
            "Mid Match",
            slug="mid-match",
            category=retail_cat,
            tags=[t_erp],
            published_at=now - timedelta(days=1),
        )
        # Score = 0 + 1 = 1
        p_edu = self._create_post(
            "Edu Only Match",
            slug="edu-only-match",
            category=edu_cat,
            tags=[t_other],
            published_at=now - timedelta(days=2),
        )
        # Score = 0
        self._create_post(
            "Zero Match",
            slug="zero-match",
            category=retail_cat,
            tags=[t_other],
            published_at=now,
        )
        # Draft with max score MUST NOT appear in relatedPosts
        self._create_post(
            "Draft Best Match",
            slug="draft-best-match",
            status_val="draft",
            category=edu_cat,
            tags=[t_erp, t_fees],
            published_at=now,
        )

        resp = self.client.get(
            f"{self.BASE}/landing-pages/pegatto-education/{lp.slug}/"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["slug"], lp.slug)
        related = resp.data["relatedPosts"]
        self.assertEqual(
            [p["slug"] for p in related],
            [p_best.slug, p_mid.slug, p_edu.slug],
        )

        # Draft or mismatched industry -> 404
        self.assertEqual(
            self.client.get(
                f"{self.BASE}/landing-pages/pegatto-education/draft-lp/"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(
                f"{self.BASE}/landing-pages/pegatto-it/{lp.slug}/"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # ------------------------------------------------------------------
    # 4. Public Product Demos, Categories, Tags, Assessment Templates
    # ------------------------------------------------------------------
    def test_public_product_demos_categories_tags_and_assessment_templates(self):
        video = self._create_media("demo-vid", resource_type="video")
        thumb = self._create_media("demo-thumb", resource_type="image")

        for idx in range(1, 12):
            PegattoProductDemo.objects.create(
                title=f"Demo {idx}",
                slug=f"demo-{idx}",
                product="education" if idx <= 10 else "it",
                video=video,
                custom_thumbnail=thumb if idx == 11 else None,
            )

        demos_resp = self.client.get(f"{self.BASE}/product-demos/")
        self.assertEqual(demos_resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(demos_resp.data, list)
        self.assertEqual(len(demos_resp.data), 11)
        self.assertEqual(demos_resp.data[0]["slug"], "demo-11")
        self.assertIsInstance(demos_resp.data[0]["id"], str)
        self.assertEqual(demos_resp.data[0]["videoUrl"], video.url)
        self.assertEqual(demos_resp.data[0]["thumbnailUrl"], thumb.url)

        it_demos = self.client.get(f"{self.BASE}/product-demos/?product=it")
        self.assertEqual(it_demos.status_code, status.HTTP_200_OK)
        self.assertEqual(len(it_demos.data), 1)
        self.assertEqual(it_demos.data[0]["product"], "it")

        # Categories (>10, ordered name ASC)
        for idx in range(12, 0, -1):
            PegattoCategory.objects.create(
                name=f"Cat {idx:02d}",
                slug=f"cat-{idx:02d}",
                description=f"Desc {idx}",
            )
        cat_resp = self.client.get(f"{self.BASE}/categories/")
        self.assertEqual(cat_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(cat_resp.data), 12)
        self.assertEqual(cat_resp.data[0]["name"], "Cat 01")
        self.assertEqual(set(cat_resp.data[0].keys()), {"id", "name", "slug", "description"})

        # Tags (>10, ordered name ASC)
        for idx in range(12, 0, -1):
            PegattoTag.objects.create(name=f"tag{idx:02d}")
        tag_resp = self.client.get(f"{self.BASE}/tags/")
        self.assertEqual(tag_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(tag_resp.data), 12)
        self.assertEqual(tag_resp.data[0]["name"], "#tag01")
        self.assertEqual(set(tag_resp.data[0].keys()), {"id", "name", "slug"})

        # Assessment Template
        PegattoAssessmentTemplate.objects.create(
            product="education",
            intro_heading="Check your campus readiness",
            intro_lead="5 quick questions",
            questions=[
                {
                    "id": "edu-q1",
                    "question": "How are admissions tracked?",
                    "options": [
                        {"text": "Paper", "score": 0},
                        {"text": "CRM", "score": 2},
                    ],
                    "gap": "Digitize admissions pipeline.",
                }
            ],
        )
        tpl_resp = self.client.get(f"{self.BASE}/assessment-templates/education/")
        self.assertEqual(tpl_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            tpl_resp.data,
            {
                "id": "education",
                "introHeading": "Check your campus readiness",
                "introLead": "5 quick questions",
                "questions": [
                    {
                        "id": "edu-q1",
                        "question": "How are admissions tracked?",
                        "options": [
                            {"text": "Paper", "score": 0},
                            {"text": "CRM", "score": 2},
                        ],
                        "gap": "Digitize admissions pipeline.",
                    }
                ],
            },
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/assessment-templates/pegatto-education/").status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/assessment-templates/retail/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # ------------------------------------------------------------------
    # 5. Public Comments (Read tree, Email masking, Orphan promotion, Post, Honeypot, Like)
    # ------------------------------------------------------------------
    def test_public_comments_get_masks_emails_excludes_pending_spam_and_promotes_orphans(self):
        post = self._create_post("Commented Post", slug="commented-post", status_val="published")
        draft_post = self._create_post("Draft Commented Post", slug="draft-commented-post", status_val="draft")
        other_post = self._create_post("Other Post", slug="other-post", status_val="published")

        foreign_comment = PegattoComment.objects.create(
            post=other_post,
            commenter_name="Foreign",
            commenter_email="foreign@example.com",
            content="Foreign parent",
            status="published",
        )
        PegattoComment.objects.create(
            post=draft_post,
            commenter_name="Draft Reader",
            commenter_email="draft@example.com",
            content="Comment on draft post",
            status="published",
        )

        # Create 11 top-level published comments to prove unpaginated
        roots = []
        for idx in range(1, 12):
            roots.append(
                PegattoComment.objects.create(
                    post=post,
                    commenter_name=f"Reader {idx}",
                    commenter_email=f"secret{idx}@example.com",
                    content=f"Top comment {idx}",
                    status="published",
                    likes_count=idx,
                )
            )

        PegattoComment.objects.create(
            post=post,
            parent=roots[0],
            commenter_name="Author",
            commenter_email="author@pegatto.in",
            content="Published reply",
            status="published",
            is_author=True,
        )
        pending_parent = PegattoComment.objects.create(
            post=post,
            commenter_name="Pending User",
            commenter_email="pending@example.com",
            content="Pending parent",
            status="pending",
        )
        PegattoComment.objects.create(
            post=post,
            commenter_name="Spam Bot",
            commenter_email="spam@bot.invalid",
            content="Spam content",
            status="spam",
        )
        # Orphaned published replies (parent pending, or parent on another post)
        orphan_pending_parent = PegattoComment.objects.create(
            post=post,
            parent=pending_parent,
            commenter_name="Orphan One",
            commenter_email="orphan1@example.com",
            content="Reply to pending comment",
            status="published",
        )
        orphan_foreign_parent = PegattoComment.objects.create(
            post=post,
            parent=foreign_comment,
            commenter_name="Orphan Two",
            commenter_email="orphan2@example.com",
            content="Reply to foreign post comment",
            status="published",
        )

        resp = self.client.get(f"{self.BASE}/comments/{post.slug}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(resp.data, list)
        # 11 published roots + 2 promoted orphans = 13
        self.assertEqual(len(resp.data), 13)

        all_serialized_emails = []
        for item in resp.data:
            all_serialized_emails.append(item["authorEmail"])
            self.assertNotIn("secret", item["content"])
            for r in item.get("replies", []):
                all_serialized_emails.append(r["authorEmail"])

        self.assertTrue(all(email == "" for email in all_serialized_emails))
        self.assertEqual(len(resp.data[0]["replies"]), 1)
        self.assertEqual(resp.data[0]["replies"][0]["parentId"], str(roots[0].id))
        self.assertTrue(resp.data[0]["replies"][0]["isAuthor"])

        top_ids = [item["id"] for item in resp.data]
        self.assertIn(str(orphan_pending_parent.id), top_ids)
        self.assertIn(str(orphan_foreign_parent.id), top_ids)
        contents = [item["content"] for item in resp.data]
        self.assertNotIn("Pending parent", contents)
        self.assertNotIn("Spam content", contents)

        # Draft post comments must not leak
        draft_resp = self.client.get(f"{self.BASE}/comments/{draft_post.slug}/")
        self.assertEqual(draft_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(draft_resp.data, [])

    def test_public_comment_create_honeypot_validation_author_detection_and_side_effects(self):
        author = PegattoAuthor.objects.create(
            name="Post Author",
            email="writer@external.org",
            role="author",
        )
        post = self._create_post(
            "Interactive Post",
            slug="interactive-post",
            status_val="published",
            author=author,
        )
        draft_post = self._create_post("Draft Post", slug="draft-post", status_val="draft")
        other_post = self._create_post("Other Post", slug="other-post", status_val="published")
        foreign_comment = PegattoComment.objects.create(
            post=other_post,
            commenter_name="Other",
            commenter_email="other@example.com",
            content="Other comment",
            status="published",
        )

        # 1. Honeypot -> 200 silent drop, 0 DB rows, 0 emails, 0 revalidation
        with patch("pegatto_cms.public_views.send_notification_email") as mock_email, patch(
            "pegatto_cms.public_views.trigger_revalidation"
        ) as mock_reval:
            honeypot_resp = self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": post.slug,
                    "authorName": "Bot",
                    "authorEmail": "bot@spam.com",
                    "content": "Buy stuff",
                    "website_url": "https://spam-link.example",
                },
                format="json",
            )
        self.assertEqual(honeypot_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(honeypot_resp.data, {"success": True, "isSpamDropped": True})
        self.assertEqual(PegattoComment.objects.count(), 1)
        mock_email.assert_not_called()
        mock_reval.assert_not_called()

        # 2. Validation errors
        # HTML stripped down to <3 chars -> 400
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": post.slug,
                    "commenterName": "Valid User",
                    "commenterEmail": "user@example.com",
                    "content": "<b>hi</b>",
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        # Name too short / email invalid
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": post.slug,
                    "commenterName": "A",
                    "commenterEmail": "not-an-email",
                    "content": "Valid content here",
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        # Draft or missing post -> 404
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": draft_post.slug,
                    "commenterName": "Valid User",
                    "commenterEmail": "user@example.com",
                    "content": "Comment on draft",
                },
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        # Parent belonging to another post or non-published parent -> 400
        pending_same_post = PegattoComment.objects.create(
            post=post,
            commenter_name="Pending",
            commenter_email="pending@example.com",
            content="Pending parent",
            status="pending",
        )
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": post.slug,
                    "commenterName": "Valid User",
                    "commenterEmail": "user@example.com",
                    "content": "Trying pending parent",
                    "parentId": str(pending_same_post.id),
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": post.slug,
                    "commenterName": "Valid User",
                    "commenterEmail": "user@example.com",
                    "content": "Trying foreign parent",
                    "parentId": str(foreign_comment.id),
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # 3. Valid top-level comment by post author (email match) + HTML sanitization
        with patch("pegatto_cms.public_views.send_notification_email") as mock_email, patch(
            "pegatto_cms.public_views.trigger_revalidation"
        ) as mock_reval:
            ok_resp = self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": post.slug,
                    "authorName": " <b>Post Author</b> ",
                    "authorEmail": "WRITER@external.org",
                    "content": "  <script>bad()</script>Great post > all!  ",
                    "website_url": "   ",
                },
                format="json",
            )
        self.assertEqual(ok_resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(ok_resp.data["success"])
        comment_data = ok_resp.data["comment"]
        self.assertEqual(comment_data["authorName"], "Post Author")
        self.assertEqual(comment_data["authorEmail"], "")
        self.assertEqual(comment_data["content"], "bad()Great post  all!")
        self.assertTrue(comment_data["isAuthor"])
        self.assertEqual(comment_data["likesCount"], 0)
        self.assertEqual(comment_data["replies"], [])
        mock_email.assert_called_once()
        self.assertEqual(mock_email.call_args.args[0], "comment")
        mock_reval.assert_called_once_with([f"pegatto:comments:{post.slug}"])

        # 4. Valid reply by @pegatto.in staff -> isAuthor=True, parentId returned
        with patch("pegatto_cms.public_views.send_notification_email", side_effect=RuntimeError("SMTP down")), patch(
            "pegatto_cms.public_views.trigger_revalidation", side_effect=RuntimeError("Reval down")
        ):
            reply_resp = self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": post.slug,
                    "commenterName": "Staff",
                    "commenterEmail": "support@pegatto.in",
                    "content": "Happy to help!",
                    "parentId": comment_data["id"],
                },
                format="json",
            )
        self.assertEqual(reply_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reply_resp.data["comment"]["parentId"], comment_data["id"])
        self.assertEqual(reply_resp.data["comment"]["authorEmail"], "")
        self.assertTrue(reply_resp.data["comment"]["isAuthor"])

    def test_public_comment_like_atomic_increment_and_floor_at_zero(self):
        post = self._create_post("Liked Post", slug="liked-post", status_val="published")
        pub_comment = PegattoComment.objects.create(
            post=post,
            commenter_name="Reader",
            commenter_email="reader@example.com",
            content="Great read",
            status="published",
            likes_count=0,
        )
        pending_comment = PegattoComment.objects.create(
            post=post,
            commenter_name="Pending",
            commenter_email="pending@example.com",
            content="Pending",
            status="pending",
            likes_count=0,
        )

        # Unlike at 0 stays at 0 (never negative / IntegrityError)
        floor_resp = self.client.post(
            f"{self.BASE}/comments/{pub_comment.id}/like/",
            {"action": "unlike"},
            format="json",
        )
        self.assertEqual(floor_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(floor_resp.data, {"success": True, "likesCount": 0})

        # Like increments to 1 (default action="like")
        like_resp = self.client.post(
            f"{self.BASE}/comments/{pub_comment.id}/like/",
            {},
            format="json",
        )
        self.assertEqual(like_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(like_resp.data, {"success": True, "likesCount": 1})

        # Unlike decrements back to 0
        unlike_resp = self.client.post(
            f"{self.BASE}/comments/{pub_comment.id}/like/",
            {"action": "unlike"},
            format="json",
        )
        self.assertEqual(unlike_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(unlike_resp.data, {"success": True, "likesCount": 0})

        # Pending/missing -> 404; invalid action -> 400
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/{pending_comment.id}/like/",
                {"action": "like"},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/{pub_comment.id}/like/",
                {"action": "bad"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # ------------------------------------------------------------------
    # 6. Public Forms: Contact, Newsletter, Assessment, Book-Demo, Partners
    # ------------------------------------------------------------------
    def test_public_contact_dispatches_crm_upserts_newsletter_and_handles_crm_errors(self):
        # Missing required fields -> 400
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/contact/",
                {"name": "Asha", "email": "bad-email", "company": "Acme"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/contact/",
                {"name": "Asha", "email": "asha@acme.com"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Success with product_enquiry + newsletter opt-in
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "CRM-901", "error": None, "status_code": 201},
        ) as mock_crm, patch("pegatto_cms.public_views.send_notification_email") as mock_email:
            resp = self.client.post(
                f"{self.BASE}/contact/",
                {
                    "name": "Asha Rao",
                    "email": "ASHA@School.edu",
                    "company": "Sunrise Academy",
                    "phone": "9876543210",
                    "countryCode": "+91",
                    "interest": "Human Resources & People",
                    "message": "Need HRMS demo",
                    "source": "product_enquiry",
                    "subscribeToNewsletter": True,
                },
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            resp.data,
            {
                "success": True,
                "leadId": "CRM-901",
                "lead": {"LeadId": "CRM-901"},
                "message": "Lead submitted and synced successfully",
            },
        )
        crm_payload = mock_crm.call_args.args[0]
        self.assertEqual(crm_payload["EmailId"], "asha@school.edu")
        self.assertEqual(crm_payload["Lead_Json"]["source"], "product_enquiry")
        self.assertEqual(crm_payload["Lead_Json"]["product"], "people")
        self.assertEqual(mock_email.call_args.args[0], "product_enquiry")

        sub = PegattoNewsletterSubscriber.objects.get(email="asha@school.edu")
        self.assertEqual(sub.status, "active")
        self.assertEqual(sub.source, "product_enquiry")

        # CRM 4xx -> 400 and does NOT send admin notification email
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": False, "crm_lead_id": None, "error": "EmailId: invalid", "status_code": 400},
        ), patch("pegatto_cms.public_views.send_notification_email") as mock_email_400:
            err_400 = self.client.post(
                f"{self.BASE}/contact/",
                {"name": "Bob", "email": "bob@acme.com", "company": "Acme"},
                format="json",
            )
        self.assertEqual(err_400.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(err_400.data["success"], False)
        self.assertEqual(err_400.data["error"], "EmailId: invalid")
        mock_email_400.assert_not_called()

        # CRM 5xx / network outage -> 502
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": False, "crm_lead_id": None, "error": "Gateway timeout", "status_code": 503},
        ), patch("pegatto_cms.public_views.send_notification_email"):
            err_502 = self.client.post(
                f"{self.BASE}/contact/",
                {"name": "Bob", "email": "bob@acme.com", "company": "Acme"},
                format="json",
            )
        self.assertEqual(err_502.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertEqual(err_502.data["success"], False)
        self.assertEqual(err_502.data["error"], "Gateway timeout")

        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": False, "crm_lead_id": None, "error": "", "status_code": None},
        ), patch("pegatto_cms.public_views.send_notification_email"):
            net_502 = self.client.post(
                f"{self.BASE}/contact/",
                {"name": "Bob", "email": "bob@acme.com", "company": "Acme"},
                format="json",
            )
        self.assertEqual(net_502.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertEqual(net_502.data["error"], "CRM service unavailable")

        # Contact with subscribeToNewsletter=True reactivates an unsubscribed subscriber
        sub.status = "unsubscribed"
        sub.unsubscribed_at = timezone.now()
        sub.save()
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "CRM-902", "error": None, "status_code": 200},
        ), patch("pegatto_cms.public_views.send_notification_email") as mock_contact_email:
            react_contact = self.client.post(
                f"{self.BASE}/contact/",
                {
                    "name": "Asha Rao",
                    "email": "asha@school.edu",
                    "company": "Sunrise Academy",
                    "subscribeToNewsletter": True,
                },
                format="json",
            )
        self.assertEqual(react_contact.status_code, status.HTTP_200_OK)
        self.assertEqual(mock_contact_email.call_args.args[0], "contact")
        sub.refresh_from_db()
        self.assertEqual(sub.status, "active")
        self.assertIsNone(sub.unsubscribed_at)

    def test_public_newsletter_subscribe_duplicate_and_reactivate(self):
        # Invalid email -> 400
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/newsletter/",
                {"email": "bad-email"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # 1. New subscriber
        with patch("pegatto_cms.public_views.send_notification_email") as mock_email:
            new_resp = self.client.post(
                f"{self.BASE}/newsletter/",
                {"email": "Reader@School.EDU", "name": "Priya", "source": "blog_cta"},
                format="json",
            )
        self.assertEqual(new_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            new_resp.data,
            {"success": True, "message": "Thank you for subscribing to our newsletter!"},
        )
        mock_email.assert_called_once()
        self.assertEqual(mock_email.call_args.args[0], "newsletter")
        sub = PegattoNewsletterSubscriber.objects.get(email="reader@school.edu")
        self.assertEqual(sub.status, "active")

        # 2. Existing active (case-insensitive) -> NO email
        with patch("pegatto_cms.public_views.send_notification_email") as mock_email:
            dup_resp = self.client.post(
                f"{self.BASE}/newsletter/",
                {"email": "reader@school.edu"},
                format="json",
            )
        self.assertEqual(dup_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            dup_resp.data,
            {"success": True, "message": "You're already subscribed to our newsletter!"},
        )
        mock_email.assert_not_called()

        # 3. Unsubscribed -> reactivate and fire email
        sub.status = "unsubscribed"
        sub.unsubscribed_at = timezone.now()
        sub.save()

        with patch("pegatto_cms.public_views.send_notification_email") as mock_email:
            react_resp = self.client.post(
                f"{self.BASE}/newsletter/",
                {"email": "READER@school.edu", "name": "Priya Updated"},
                format="json",
            )
        self.assertEqual(react_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            react_resp.data,
            {
                "success": True,
                "message": "Welcome back! You have re-subscribed to our newsletter.",
            },
        )
        mock_email.assert_called_once()
        sub.refresh_from_db()
        self.assertEqual(sub.status, "active")
        self.assertIsNone(sub.unsubscribed_at)
        self.assertEqual(sub.name, "Priya Updated")

    def test_public_assessment_and_book_demo_flows(self):
        # Invalid productKey / missing fields -> 400
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/assessment/",
                {
                    "fullName": "Riya",
                    "email": "riya@school.edu",
                    "companyName": "Sunrise",
                    "phone": "9999999999",
                    "countryCode": "+91",
                    "productKey": "qintra",  # not in 5 valid assessment products
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # 1. Assessment submission with CRM sync success & auto-computed band
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "CRM-ASM-1", "error": None, "status_code": 200},
        ) as mock_crm, patch("pegatto_cms.public_views.send_notification_email") as mock_email:
            resp = self.client.post(
                f"{self.BASE}/assessment/",
                {
                    "fullName": "Riya Sen",
                    "email": "RIYA@school.edu",
                    "companyName": "Sunrise Academy",
                    "phone": "9876543210",
                    "countryCode": "+91",
                    "productKey": "education",
                    "score": 8,
                    "maxScore": 10,
                    "answers": [{"questionId": "q1", "questionText": "Q1", "selectedOptionText": "Auto", "score": 2}],
                    "gapFindings": [],
                    "strengths": ["Automated billing"],
                },
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["leadId"], "CRM-ASM-1")
        self.assertEqual(resp.data["crmLeadId"], "CRM-ASM-1")
        sub = PegattoAssessmentSubmission.objects.get(pk=resp.data["submissionId"])
        self.assertEqual(sub.submitter_email, "riya@school.edu")
        self.assertEqual(sub.band, "WELL CONNECTED")
        self.assertEqual(sub.crm_sync_status, "synced")
        self.assertEqual(sub.crm_lead_id, "CRM-ASM-1")
        self.assertFalse(sub.requested_demo)
        mock_crm.assert_called_once()
        self.assertEqual(mock_email.call_args.args[0], "assessment")

        # 2. Assessment submission when CRM fails -> still saves with crm_sync_status='failed' & warning
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": False, "crm_lead_id": None, "error": "CRM down", "status_code": 503},
        ), patch("pegatto_cms.public_views.send_notification_email"):
            fail_resp = self.client.post(
                f"{self.BASE}/assessment/",
                {
                    "fullName": "Kiran Patel",
                    "email": "kiran@retail.co",
                    "companyName": "RetailMart",
                    "phone": "9123456789",
                    "countryCode": "+91",
                    "productKey": "retail",
                    "score": 3,
                },
                format="json",
            )
        self.assertEqual(fail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(fail_resp.data["warning"], "CRM sync queued/failed")
        failed_sub = PegattoAssessmentSubmission.objects.get(pk=fail_resp.data["submissionId"])
        self.assertEqual(failed_sub.band, "MOSTLY MANUAL")
        self.assertEqual(failed_sub.crm_sync_status, "failed")
        self.assertEqual(failed_sub.crm_error, "CRM down")

        # 3. Book demo matching by email + product (no submissionId passed)
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/assessment/book-demo/",
                {"email": "riya@school.edu", "companyName": "Sunrise Academy", "productKey": "invalid"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "CRM-ASM-1", "error": None, "status_code": 200},
        ) as mock_demo_crm, patch("pegatto_cms.public_views.send_notification_email") as mock_demo_email:
            demo_resp = self.client.post(
                f"{self.BASE}/assessment/book-demo/",
                {
                    "email": "RIYA@school.edu",
                    "companyName": "Sunrise Academy",
                    "productKey": "education",
                },
                format="json",
            )
        self.assertEqual(demo_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(demo_resp.data, {"success": True, "message": "Demo request received"})
        sub.refresh_from_db()
        self.assertTrue(sub.requested_demo)
        self.assertIsNotNone(sub.demo_requested_at)
        self.assertTrue(mock_demo_crm.call_args.args[0]["Lead_Json"]["details"]["requested_demo"])
        self.assertEqual(mock_demo_email.call_args.args[0], "assessment_demo")

        # Book demo targeting explicit submissionId (and PARTLY CONNECTED mid-range score)
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "CRM-ASM-2", "error": None, "status_code": 200},
        ), patch("pegatto_cms.public_views.send_notification_email"):
            mid_resp = self.client.post(
                f"{self.BASE}/assessment/",
                {
                    "fullName": "Neha Verma",
                    "email": "neha@itcorp.com",
                    "companyName": "ITCorp",
                    "phone": "9811111111",
                    "countryCode": "+91",
                    "productKey": "it",
                    "score": 5,
                },
                format="json",
            )
        mid_sub = PegattoAssessmentSubmission.objects.get(pk=mid_resp.data["submissionId"])
        self.assertEqual(mid_sub.band, "PARTLY CONNECTED")

        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "CRM-ASM-2", "error": None, "status_code": 200},
        ), patch("pegatto_cms.public_views.send_notification_email"):
            id_demo_resp = self.client.post(
                f"{self.BASE}/assessment/book-demo/",
                {
                    "submissionId": mid_sub.id,
                    "email": "neha@itcorp.com",
                    "companyName": "ITCorp",
                    "productKey": "it",
                },
                format="json",
            )
        self.assertEqual(id_demo_resp.status_code, status.HTTP_200_OK)
        mid_sub.refresh_from_db()
        self.assertTrue(mid_sub.requested_demo)

    def test_public_partner_registration_strict_agree_emails_and_crm(self):
        # agreeToContact must strictly be boolean True (not False, not "true", not 1)
        for bad_agree in (False, "true", 1, None):
            resp = self.client.post(
                f"{self.BASE}/partners/register/",
                {
                    "name": "Dev Partner",
                    "email": "dev@partner.io",
                    "phone": "9876543210",
                    "partnerType": "IT Consulting Firm",
                    "agreeToContact": bad_agree,
                },
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid registration with CRM success
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "PRT-77", "error": None, "status_code": 201},
        ) as mock_crm, patch(
            "pegatto_cms.public_views.send_partner_confirmation_email"
        ) as mock_confirm, patch(
            "pegatto_cms.public_views.send_notification_email"
        ) as mock_admin_email:
            ok_resp = self.client.post(
                f"{self.BASE}/partners/register/",
                {
                    "name": "Vikram Mehta",
                    "email": "VIKRAM@partner.io",
                    "phone": "9988776655",
                    "countryCode": "+91",
                    "company": "Mehta Consulting",
                    "partnerType": "Education Implementation Partner",
                    "agreeToContact": True,
                },
                format="json",
            )
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_resp.data, {"success": True, "leadId": "PRT-77"})
        crm_payload = mock_crm.call_args.args[0]
        self.assertEqual(crm_payload["Partner_Or_Customer_Leads"], "Partner")
        self.assertEqual(crm_payload["Lead_Json"]["source"], "partner_registration")
        mock_confirm.assert_called_once()
        mock_admin_email.assert_called_once()
        self.assertEqual(mock_admin_email.call_args.args[0], "partner_registration")

        # CRM non-4xx outage -> still 200 with warning & both emails sent
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": False, "crm_lead_id": None, "error": "Timeout", "status_code": None},
        ), patch("pegatto_cms.public_views.send_partner_confirmation_email") as mock_confirm, patch(
            "pegatto_cms.public_views.send_notification_email"
        ) as mock_admin_email:
            warn_resp = self.client.post(
                f"{self.BASE}/partners/register/",
                {
                    "name": "Vikram Mehta",
                    "email": "vikram@partner.io",
                    "phone": "9988776655",
                    "partnerType": "IT Partner",
                    "agreeToContact": True,
                },
                format="json",
            )
        self.assertEqual(warn_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            warn_resp.data,
            {"success": True, "leadId": None, "warning": "CRM sync queued/failed"},
        )
        mock_confirm.assert_called_once()
        mock_admin_email.assert_called_once()

        # CRM 4xx rejection -> 400 and no confirmation email
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": False, "crm_lead_id": None, "error": "Duplicate partner", "status_code": 400},
        ), patch("pegatto_cms.public_views.send_partner_confirmation_email") as mock_confirm, patch(
            "pegatto_cms.public_views.send_notification_email"
        ) as mock_admin_email:
            rej_resp = self.client.post(
                f"{self.BASE}/partners/register/",
                {
                    "name": "Vikram Mehta",
                    "email": "vikram@partner.io",
                    "phone": "9988776655",
                    "partnerType": "IT Partner",
                    "agreeToContact": True,
                },
                format="json",
            )
        self.assertEqual(rej_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(rej_resp.data, {"success": False, "error": "Duplicate partner"})
        mock_confirm.assert_not_called()
        mock_admin_email.assert_not_called()

    def test_public_assessment_book_demo_scopes_submission_id_and_preserves_country_code(self):
        sub_a = PegattoAssessmentSubmission.objects.create(
            submitter_name="Alice Secret",
            submitter_email="alice@orga.com",
            submitter_company="Org A",
            submitter_phone="5550001111",
            country_code="+1",
            product="education",
            score=7,
            max_score=10,
            band="PARTLY CONNECTED",
        )
        sub_blank_cc = PegattoAssessmentSubmission.objects.create(
            submitter_name="Carl Blank",
            submitter_email="carl@orgc.com",
            submitter_company="Org C",
            submitter_phone="4440002222",
            country_code="",
            product="education",
            score=5,
            max_score=10,
            band="PARTLY CONNECTED",
        )

        # User B passes User A's submissionId with mismatched email -> MUST NOT mutate sub_a or leak Alice's PII
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": None, "error": None, "status_code": 200},
        ) as mock_crm, patch("pegatto_cms.public_views.send_notification_email") as mock_email:
            resp = self.client.post(
                f"{self.BASE}/assessment/book-demo/",
                {
                    "submissionId": sub_a.id,
                    "email": "attacker@orgb.com",
                    "companyName": "Org B",
                    "productKey": "education",
                },
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        sub_a.refresh_from_db()
        self.assertFalse(sub_a.requested_demo)
        self.assertIsNone(sub_a.demo_requested_at)
        crm_payload = mock_crm.call_args.args[0]
        self.assertEqual(crm_payload["EmailId"], "attacker@orgb.com")
        self.assertEqual(crm_payload["PhoneNo"], "")
        self.assertEqual(crm_payload["MobileCountry_Id"], "IN")
        self.assertEqual(mock_email.call_args.args[1]["countryCode"], "+91")
        self.assertIsNone(mock_email.call_args.args[1]["submissionId"])

        # User A omits countryCode -> preserves submission.country_code ("+1")
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": None, "error": None, "status_code": 200},
        ) as mock_crm_a, patch("pegatto_cms.public_views.send_notification_email") as mock_email_a:
            resp_a = self.client.post(
                f"{self.BASE}/assessment/book-demo/",
                {
                    "submissionId": sub_a.id,
                    "email": "ALICE@orga.com",
                    "companyName": "Org A",
                    "productKey": "education",
                },
                format="json",
            )
        self.assertEqual(resp_a.status_code, status.HTTP_200_OK)
        sub_a.refresh_from_db()
        self.assertTrue(sub_a.requested_demo)
        self.assertEqual(mock_crm_a.call_args.args[0]["MobileCountry_Id"], "US")
        self.assertEqual(mock_email_a.call_args.args[1]["countryCode"], "+1")

        # Submission with blank country_code and omitted request countryCode -> falls back to "+91"
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": None, "error": None, "status_code": 200},
        ) as mock_crm_c, patch("pegatto_cms.public_views.send_notification_email") as mock_email_c:
            resp_c = self.client.post(
                f"{self.BASE}/assessment/book-demo/",
                {
                    "submissionId": sub_blank_cc.id,
                    "email": "carl@orgc.com",
                    "companyName": "Org C",
                    "productKey": "education",
                },
                format="json",
            )
        self.assertEqual(resp_c.status_code, status.HTTP_200_OK)
        self.assertEqual(mock_crm_c.call_args.args[0]["MobileCountry_Id"], "IN")
        self.assertEqual(mock_email_c.call_args.args[1]["countryCode"], "+91")

    def test_public_write_endpoints_reject_numeric_overflow_huge_ids_and_overlength_strings(self):
        post = self._create_post("Bounds Post", slug="bounds-post", status_val="published")
        base_assessment = {
            "fullName": "Riya Sen",
            "email": "riya@school.edu",
            "companyName": "Sunrise Academy",
            "phone": "9876543210",
            "countryCode": "+91",
            "productKey": "education",
        }

        # Numeric overflow / inf / negative on score & maxScore -> 400
        for bad_payload in (
            {**base_assessment, "score": "inf"},
            {**base_assessment, "score": "1e309"},
            {**base_assessment, "score": "99999999999999"},
            {**base_assessment, "score": -1},
            {**base_assessment, "maxScore": "inf"},
            {**base_assessment, "maxScore": "99999999999999"},
        ):
            resp = self.client.post(f"{self.BASE}/assessment/", bad_payload, format="json")
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST, bad_payload)

        # Over-length CharField inputs on assessment & newsletter -> 400
        for field, max_len in (
            ("fullName", 200),
            ("companyName", 255),
            ("phone", 50),
            ("countryCode", 16),
            ("pageUrl", 500),
        ):
            resp = self.client.post(
                f"{self.BASE}/assessment/",
                {**base_assessment, field: "x" * (max_len + 1)},
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST, field)

        self.assertEqual(
            self.client.post(
                f"{self.BASE}/newsletter/",
                {"email": "valid@school.edu", "name": "n" * 201},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Huge BigInt IDs (> 2**63 - 1) on parentId and submissionId -> 400
        huge_id = "9223372036854775808"
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": post.slug,
                    "commenterName": "Valid User",
                    "commenterEmail": "user@example.com",
                    "content": "Valid comment text",
                    "parentId": huge_id,
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/assessment/book-demo/",
                {
                    "submissionId": huge_id,
                    "email": "riya@school.edu",
                    "companyName": "Sunrise Academy",
                    "productKey": "education",
                },
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_public_comment_like_rejects_comment_on_draft_post(self):
        draft_post = self._create_post("Draft Like Post", slug="draft-like-post", status_val="draft")
        comment = PegattoComment.objects.create(
            post=draft_post,
            commenter_name="Reader",
            commenter_email="reader@example.com",
            content="Comment on draft post",
            status="published",
            likes_count=2,
        )

        resp = self.client.post(
            f"{self.BASE}/comments/{comment.id}/like/",
            {"action": "like"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)
        comment.refresh_from_db()
        self.assertEqual(comment.likes_count, 2)

    def test_public_comment_create_handles_null_and_whitespace_aliases(self):
        post = self._create_post("Alias Post", slug="alias-post", status_val="published")

        with patch("pegatto_cms.public_views.send_notification_email"), patch(
            "pegatto_cms.public_views.trigger_revalidation"
        ):
            resp_null = self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": post.slug,
                    "commenterName": None,
                    "authorName": "Alice Reader",
                    "commenterEmail": "   ",
                    "authorEmail": "alice@example.com",
                    "content": "Great article!",
                    "website_url": None,
                },
                format="json",
            )
            self.assertEqual(resp_null.status_code, status.HTTP_201_CREATED)
            self.assertEqual(resp_null.data["comment"]["authorName"], "Alice Reader")

            resp_ws = self.client.post(
                f"{self.BASE}/comments/",
                {
                    "postSlug": post.slug,
                    "commenterName": "   ",
                    "authorName": "Bob Reader",
                    "commenterEmail": None,
                    "authorEmail": "bob@example.com",
                    "content": "Helpful insights!",
                    "website_url": "   ",
                },
                format="json",
            )
            self.assertEqual(resp_ws.status_code, status.HTTP_201_CREATED)
            self.assertEqual(resp_ws.data["comment"]["authorName"], "Bob Reader")

        for bad_payload in (
            {
                "postSlug": None,
                "authorName": "Alice",
                "authorEmail": "alice@example.com",
                "content": "Valid content",
            },
            {
                "postSlug": post.slug,
                "authorName": "Alice",
                "authorEmail": "alice@example.com",
                "content": None,
            },
        ):
            self.assertEqual(
                self.client.post(
                    f"{self.BASE}/comments/",
                    bad_payload,
                    format="json",
                ).status_code,
                status.HTTP_400_BAD_REQUEST,
            )

    def test_public_newsletter_concurrent_integrity_error_returns_200_already_subscribed(self):
        with patch(
            "pegatto_cms.public_views.PegattoNewsletterSubscriber.objects.create",
            side_effect=IntegrityError("duplicate key value violates unique constraint"),
        ), patch("pegatto_cms.public_views.send_notification_email") as mock_email:
            resp = self.client.post(
                f"{self.BASE}/newsletter/",
                {"email": "race@school.edu", "name": "Race User"},
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            resp.data,
            {"success": True, "message": "You're already subscribed to our newsletter!"},
        )
        mock_email.assert_not_called()

    def test_public_assessment_book_demo_continues_when_crm_raises(self):
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            side_effect=RuntimeError("CRM connection exploded"),
        ), patch("pegatto_cms.public_views.send_notification_email") as mock_email:
            resp = self.client.post(
                f"{self.BASE}/assessment/book-demo/",
                {
                    "email": "safe@school.edu",
                    "companyName": "Safe School",
                    "productKey": "education",
                },
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data, {"success": True, "message": "Demo request received"})
        mock_email.assert_called_once()

    def test_public_contact_visitor_confirmation_sent_only_when_crm_succeeds(self):
        # 1. Contact success -> visitor confirmation sent with leadId
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "CRM-101", "error": None, "status_code": 201},
        ), patch("pegatto_cms.public_views.send_notification_email") as mock_admin_email, patch(
            "pegatto_cms.public_views.send_visitor_confirmation_email"
        ) as mock_visitor_email:
            contact_resp = self.client.post(
                f"{self.BASE}/contact/",
                {
                    "name": "Asha Rao",
                    "email": "asha@school.edu",
                    "company": "Sunrise Academy",
                    "topic": "Admissions",
                    "message": "Need details",
                },
                format="json",
            )
        self.assertEqual(contact_resp.status_code, status.HTTP_200_OK)
        mock_admin_email.assert_called_once()
        mock_visitor_email.assert_called_once()
        self.assertEqual(mock_visitor_email.call_args.args[0], "contact")
        self.assertEqual(mock_visitor_email.call_args.args[1]["leadId"], "CRM-101")
        self.assertEqual(mock_visitor_email.call_args.args[1]["email"], "asha@school.edu")
        self.assertEqual(mock_admin_email.call_args.args[1]["leadId"], "CRM-101")

        # 2. Product enquiry success -> visitor confirmation sent with "product_enquiry"
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "CRM-102", "error": None, "status_code": 201},
        ), patch("pegatto_cms.public_views.send_notification_email") as mock_admin_email, patch(
            "pegatto_cms.public_views.send_visitor_confirmation_email"
        ) as mock_visitor_email:
            enquiry_resp = self.client.post(
                f"{self.BASE}/contact/",
                {
                    "name": "Rajesh",
                    "email": "rajesh@retail.in",
                    "company": "Metro Retail",
                    "source": "product_enquiry",
                    "product": "retail",
                    "teamSize": "50-200",
                    "message": "POS demo",
                },
                format="json",
            )
        self.assertEqual(enquiry_resp.status_code, status.HTTP_200_OK)
        mock_admin_email.assert_called_once()
        mock_visitor_email.assert_called_once()
        self.assertEqual(mock_visitor_email.call_args.args[0], "product_enquiry")
        self.assertEqual(mock_visitor_email.call_args.args[1]["leadId"], "CRM-102")
        self.assertEqual(mock_visitor_email.call_args.args[1]["product"], "retail")

        # 3. CRM 400 -> 400 response, NO visitor confirmation
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": False, "crm_lead_id": None, "error": "Invalid field", "status_code": 400},
        ), patch("pegatto_cms.public_views.send_notification_email") as mock_admin_email, patch(
            "pegatto_cms.public_views.send_visitor_confirmation_email"
        ) as mock_visitor_email:
            err_400 = self.client.post(
                f"{self.BASE}/contact/",
                {"name": "Bob", "email": "bob@acme.com", "company": "Acme"},
                format="json",
            )
        self.assertEqual(err_400.status_code, status.HTTP_400_BAD_REQUEST)
        mock_admin_email.assert_not_called()
        mock_visitor_email.assert_not_called()

        # 4. CRM 503 -> 502 response, admin alert sent, NO visitor confirmation
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": False, "crm_lead_id": None, "error": "CRM down", "status_code": 503},
        ), patch("pegatto_cms.public_views.send_notification_email") as mock_admin_email, patch(
            "pegatto_cms.public_views.send_visitor_confirmation_email"
        ) as mock_visitor_email:
            err_502 = self.client.post(
                f"{self.BASE}/contact/",
                {"name": "Bob", "email": "bob@acme.com", "company": "Acme"},
                format="json",
            )
        self.assertEqual(err_502.status_code, status.HTTP_502_BAD_GATEWAY)
        mock_admin_email.assert_called_once()
        mock_visitor_email.assert_not_called()

        # 5. Visitor confirmation failure does not break 200 OK response
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "CRM-103", "error": None, "status_code": 200},
        ), patch("pegatto_cms.public_views.send_notification_email"), patch(
            "pegatto_cms.public_views.send_visitor_confirmation_email",
            side_effect=RuntimeError("Visitor SMTP error"),
        ):
            safe_resp = self.client.post(
                f"{self.BASE}/contact/",
                {"name": "Safe", "email": "safe@acme.com", "company": "Acme"},
                format="json",
            )
        self.assertEqual(safe_resp.status_code, status.HTTP_200_OK)

    def test_public_assessment_book_demo_sends_visitor_confirmation_alongside_admin_alert(self):
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": "CRM-DEMO-1", "error": None, "status_code": 200},
        ), patch("pegatto_cms.public_views.send_notification_email") as mock_admin_email, patch(
            "pegatto_cms.public_views.send_visitor_confirmation_email"
        ) as mock_visitor_email:
            resp = self.client.post(
                f"{self.BASE}/assessment/book-demo/",
                {
                    "name": "Principal Davis",
                    "email": "davis@school.edu",
                    "companyName": "Greenwood High",
                    "productKey": "education",
                    "score": 6,
                    "maxScore": 10,
                    "band": "PARTLY CONNECTED",
                },
                format="json",
            )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data, {"success": True, "message": "Demo request received"})
        mock_admin_email.assert_called_once()
        mock_visitor_email.assert_called_once()
        self.assertEqual(mock_admin_email.call_args.args[0], "assessment_demo")
        self.assertEqual(mock_visitor_email.call_args.args[0], "assessment_demo")
        self.assertEqual(mock_visitor_email.call_args.args[1]["email"], "davis@school.edu")
        self.assertEqual(mock_visitor_email.call_args.args[1]["companyName"], "Greenwood High")
        self.assertEqual(mock_visitor_email.call_args.args[1]["score"], 6)
        self.assertEqual(mock_visitor_email.call_args.args[1]["band"], "PARTLY CONNECTED")

        # Visitor confirmation failure does not break 200 OK response
        with patch(
            "pegatto_cms.public_views.send_lead_to_crm",
            return_value={"success": True, "crm_lead_id": None, "error": None, "status_code": 200},
        ), patch("pegatto_cms.public_views.send_notification_email"), patch(
            "pegatto_cms.public_views.send_visitor_confirmation_email",
            side_effect=RuntimeError("Visitor SMTP error"),
        ):
            safe_resp = self.client.post(
                f"{self.BASE}/assessment/book-demo/",
                {
                    "email": "davis@school.edu",
                    "companyName": "Greenwood High",
                    "productKey": "education",
                },
                format="json",
            )
        self.assertEqual(safe_resp.status_code, status.HTTP_200_OK)
