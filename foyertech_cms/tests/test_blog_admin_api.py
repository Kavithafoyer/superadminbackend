from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from foyertech_cms.constants import PRODUCT_LINK_SLUGS, SERVICE_SLUGS
from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogCategory,
    FoyertechBlogPost,
    FoyertechBlogTag,
    FoyertechMedia,
)
from partner.models import Partner

User = get_user_model()


class BlogAdminApiTests(APITestCase):
    BASE = "/foyertech/foyertech-cms/admin/blog"

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="blog_superadmin",
            email="blogadmin@foyertech.com",
            password="StrongPassword123!",
            UserType="SuperAdmin",
        )
        self.partner = Partner.objects.create(
            Partner_Code="PARTNER_BLOG_01",
            Legal_Name="Partner Blog LLC",
            Primary_Email="partnerblog@example.com",
        )
        self.partner_user = User.objects.create_user(
            username="blog_partner_user",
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

    def _create_media(self, name: str = "sample") -> FoyertechMedia:
        return FoyertechMedia.objects.create(
            alt=f"{name} alt",
            filename=f"{name}.png",
            r2_key=f"foyertech/{name}.png",
            url=f"https://cdn.foyertech.test/foyertech/{name}.png",
            mime_type="image/png",
            filesize=2048,
            width=1200,
            height=630,
            created_by=self.admin_user,
            updated_by=self.admin_user,
        )

    def test_blog_admin_endpoints_reject_unauthenticated_and_partner_users(self):
        cat = FoyertechBlogCategory.objects.create(name="Engineering")
        tag = FoyertechBlogTag.objects.create(name="Django")
        author = FoyertechBlogAuthor.objects.create(
            name="Alice Dev",
            email="alice@foyertech.com",
        )
        post = FoyertechBlogPost.objects.create(title="Hello World")

        endpoints = [
            ("get", f"{self.BASE}/categories/"),
            ("post", f"{self.BASE}/categories/"),
            ("get", f"{self.BASE}/categories/{cat.pk}/"),
            ("patch", f"{self.BASE}/categories/{cat.pk}/"),
            ("delete", f"{self.BASE}/categories/{cat.pk}/"),
            ("get", f"{self.BASE}/tags/"),
            ("post", f"{self.BASE}/tags/"),
            ("get", f"{self.BASE}/tags/{tag.pk}/"),
            ("patch", f"{self.BASE}/tags/{tag.pk}/"),
            ("delete", f"{self.BASE}/tags/{tag.pk}/"),
            ("get", f"{self.BASE}/authors/"),
            ("post", f"{self.BASE}/authors/"),
            ("get", f"{self.BASE}/authors/{author.pk}/"),
            ("patch", f"{self.BASE}/authors/{author.pk}/"),
            ("delete", f"{self.BASE}/authors/{author.pk}/"),
            ("get", f"{self.BASE}/posts/"),
            ("post", f"{self.BASE}/posts/"),
            ("get", f"{self.BASE}/posts/{post.pk}/"),
            ("patch", f"{self.BASE}/posts/{post.pk}/"),
            ("delete", f"{self.BASE}/posts/{post.pk}/"),
        ]

        self.client.credentials()
        for method, url in endpoints:
            resp = getattr(self.client, method)(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_401_UNAUTHORIZED,
                f"Expected 401 for unauthenticated {method.upper()} {url}, got {resp.status_code}",
            )

        self._auth_partner()
        for method, url in endpoints:
            resp = getattr(self.client, method)(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_403_FORBIDDEN,
                f"Expected 403 for partner {method.upper()} {url}, got {resp.status_code}",
            )

    @patch(
        "foyertech_cms.blog_views.trigger_revalidation",
        return_value={"triggered": True, "tags": [], "error": None},
    )
    def test_category_crud_validation_post_count_delete_guard_and_revalidation(
        self, mock_revalidate
    ):
        self._auth_admin()

        # Blank name -> 400
        resp = self.client.post(f"{self.BASE}/categories/", {"name": "   "}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Create category with auto-slug
        resp = self.client.post(
            f"{self.BASE}/categories/",
            {"name": "Cloud Architecture", "description": "Infra guides", "display_order": 2},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        cat_id = resp.data["id"]
        self.assertEqual(resp.data["slug"], "cloud-architecture")
        self.assertEqual(resp.data["post_count"], 0)
        self.assertEqual(resp.data["updated_by"], self.admin_user.id)
        self.assertIn("revalidation", resp.data)
        self.assertNotIn("indexnow", resp.data)

        # Case-insensitive duplicate name -> 400
        dup_resp = self.client.post(
            f"{self.BASE}/categories/",
            {"name": "cloud architecture"},
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", dup_resp.data)

        # Explicit slug collision -> 400
        slug_dup = self.client.post(
            f"{self.BASE}/categories/",
            {"name": "Cloud Ops", "slug": "cloud-architecture"},
            format="json",
        )
        self.assertEqual(slug_dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("slug", slug_dup.data)

        # Auto-slug collision resolves uniquely via assign_unique_slug
        cat2_resp = self.client.post(
            f"{self.BASE}/categories/",
            {"name": "Cloud/Architecture"},
            format="json",
        )
        self.assertEqual(cat2_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(cat2_resp.data["slug"], "cloud-architecture-2")

        # Attach 1 draft + 1 published post to cat_id
        cat_obj = FoyertechBlogCategory.objects.get(pk=cat_id)
        author = FoyertechBlogAuthor.objects.create(name="Jane", email="jane@foyertech.com")
        FoyertechBlogPost.objects.create(
            title="Draft Cloud Post",
            slug="draft-cloud-post",
            category=cat_obj,
            author=author,
            status="draft",
        )
        FoyertechBlogPost.objects.create(
            title="Published Cloud Post",
            slug="published-cloud-post",
            excerpt="Summary",
            content_html="<p>Body</p>",
            category=cat_obj,
            author=author,
            status="published",
        )

        # Unpaginated list includes post_count = 2 (draft + published)
        list_resp = self.client.get(f"{self.BASE}/categories/")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(list_resp.data, list)
        cat_row = next(r for r in list_resp.data if r["id"] == cat_id)
        self.assertEqual(cat_row["post_count"], 2)

        # Delete blocked -> 409 Conflict with post_count
        del_blocked = self.client.delete(f"{self.BASE}/categories/{cat_id}/")
        self.assertEqual(del_blocked.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(del_blocked.data["post_count"], 2)
        self.assertIn("detail", del_blocked.data)
        self.assertTrue(FoyertechBlogCategory.objects.filter(pk=cat_id).exists())

        # PATCH rename slug emits old + new category slug + published post slugs only
        mock_revalidate.reset_mock()
        patch_resp = self.client.patch(
            f"{self.BASE}/categories/{cat_id}/",
            {"slug": "cloud-engineering"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["slug"], "cloud-engineering")
        called_tags = mock_revalidate.call_args[0][0]
        self.assertEqual(
            called_tags,
            [
                "collection:blog",
                "collection:blog:categories",
                "collection:blog:category:cloud-engineering",
                "collection:blog:category:cloud-architecture",
                "collection:blog:published-cloud-post",
            ],
        )
        self.assertNotIn("collection:blog:draft-cloud-post", called_tags)

        # Delete empty category -> 204 + revalidation
        mock_revalidate.reset_mock()
        cat2_id = cat2_resp.data["id"]
        del_ok = self.client.delete(f"{self.BASE}/categories/{cat2_id}/")
        self.assertEqual(del_ok.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(FoyertechBlogCategory.objects.filter(pk=cat2_id).exists())
        del_tags = mock_revalidate.call_args[0][0]
        self.assertIn("collection:blog", del_tags)
        self.assertIn("collection:blog:categories", del_tags)
        self.assertIn("collection:blog:category:cloud-architecture-2", del_tags)

    @patch(
        "foyertech_cms.blog_views.trigger_revalidation",
        return_value={"triggered": True, "tags": [], "error": None},
    )
    def test_tag_crud_search_validation_and_revalidation(self, mock_revalidate):
        self._auth_admin()

        # Punctuation-only name -> 400
        bad_resp = self.client.post(f"{self.BASE}/tags/", {"name": "!!!"}, format="json")
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", bad_resp.data)

        # Create preserves trimmed plain label (no # prefix)
        resp = self.client.post(
            f"{self.BASE}/tags/",
            {"name": "  AI Agents  "},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        tag_id = resp.data["id"]
        self.assertEqual(resp.data["name"], "AI Agents")
        self.assertEqual(resp.data["slug"], "ai-agents")

        # Case-insensitive duplicate -> 400
        dup = self.client.post(f"{self.BASE}/tags/", {"name": "ai agents"}, format="json")
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", dup.data)

        # Explicit slug collision -> 400
        slug_dup = self.client.post(
            f"{self.BASE}/tags/",
            {"name": "Autonomous Systems", "slug": "ai-agents"},
            format="json",
        )
        self.assertEqual(slug_dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("slug", slug_dup.data)

        # Unpaginated list + ?search=
        self.client.post(f"{self.BASE}/tags/", {"name": "Kubernetes"}, format="json")
        search_resp = self.client.get(f"{self.BASE}/tags/?search=agent")
        self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(search_resp.data, list)
        self.assertEqual([t["id"] for t in search_resp.data], [tag_id])

        # Associate with 1 published + 1 draft post
        cat = FoyertechBlogCategory.objects.create(name="AI")
        author = FoyertechBlogAuthor.objects.create(name="Bob", email="bob@foyertech.com")
        pub_post = FoyertechBlogPost.objects.create(
            title="Pub Tag Post",
            slug="pub-tag-post",
            excerpt="Ex",
            content_html="<p>Body</p>",
            category=cat,
            author=author,
            status="published",
        )
        draft_post = FoyertechBlogPost.objects.create(
            title="Draft Tag Post",
            slug="draft-tag-post",
            status="draft",
        )
        tag_obj = FoyertechBlogTag.objects.get(pk=tag_id)
        pub_post.tags.add(tag_obj)
        draft_post.tags.add(tag_obj)

        # PATCH tag rename -> revalidates collection:blog + published posts only
        mock_revalidate.reset_mock()
        patch_resp = self.client.patch(
            f"{self.BASE}/tags/{tag_id}/",
            {"name": "Agentic AI"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["name"], "Agentic AI")
        called_tags = mock_revalidate.call_args[0][0]
        self.assertEqual(called_tags, ["collection:blog", "collection:blog:pub-tag-post"])

        # DELETE tag -> 204 + revalidates collection:blog + affected published posts
        mock_revalidate.reset_mock()
        del_resp = self.client.delete(f"{self.BASE}/tags/{tag_id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            mock_revalidate.call_args[0][0],
            ["collection:blog", "collection:blog:pub-tag-post"],
        )

    @patch(
        "foyertech_cms.blog_views.trigger_revalidation",
        return_value={"triggered": True, "tags": [], "error": None},
    )
    def test_author_crud_validation_delete_guard_and_revalidation(self, mock_revalidate):
        self._auth_admin()
        avatar = self._create_media("author-avatar")

        # Invalid LinkedIn URL -> 400
        for bad_url in ("linkedin.com/in/alice", "javascript:alert(1)", "ftp://example.com/in/a"):
            resp = self.client.post(
                f"{self.BASE}/authors/",
                {"name": "Alice", "email": "alice@foyertech.com", "linkedin": bad_url},
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("linkedin", resp.data)

        # Create author with avatar & auto-slug
        resp = self.client.post(
            f"{self.BASE}/authors/",
            {
                "name": "Alice Writer",
                "email": "Alice.Writer@Foyertech.com",
                "role": "editor",
                "job_title": "Principal Architect",
                "credentials": "AWS SA Pro",
                "avatar": avatar.id,
                "bio": "Initial bio",
                "linkedin": "https://www.linkedin.com/in/alice-writer",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        author_id = resp.data["id"]
        self.assertEqual(resp.data["slug"], "alice-writer")
        self.assertEqual(resp.data["email"], "alice.writer@foyertech.com")
        self.assertEqual(resp.data["avatar"], avatar.id)
        self.assertEqual(resp.data["resolved_avatar"]["id"], avatar.id)
        self.assertEqual(resp.data["resolved_avatar"]["mimeType"], "image/png")
        self.assertEqual(resp.data["post_count"], 0)
        self.assertEqual(resp.data["created_by"], self.admin_user.id)
        self.assertEqual(resp.data["updated_by"], self.admin_user.id)

        # Duplicate email__iexact -> 400
        dup_email = self.client.post(
            f"{self.BASE}/authors/",
            {"name": "Other Alice", "email": "ALICE.WRITER@foyertech.com"},
            format="json",
        )
        self.assertEqual(dup_email.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", dup_email.data)

        # Explicit slug collision -> 400
        dup_slug = self.client.post(
            f"{self.BASE}/authors/",
            {"name": "Bob", "email": "bob@foyertech.com", "slug": "alice-writer"},
            format="json",
        )
        self.assertEqual(dup_slug.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("slug", dup_slug.data)

        # Second author without avatar (resolved_avatar is None)
        author2_resp = self.client.post(
            f"{self.BASE}/authors/",
            {"name": "No Avatar", "email": "noavatar@foyertech.com"},
            format="json",
        )
        self.assertEqual(author2_resp.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(author2_resp.data["resolved_avatar"])

        # Attach published & draft posts to author 1
        cat = FoyertechBlogCategory.objects.create(name="Security")
        author_obj = FoyertechBlogAuthor.objects.get(pk=author_id)
        FoyertechBlogPost.objects.create(
            title="Author Pub Post",
            slug="author-pub-post",
            excerpt="Ex",
            content_html="<p>Body</p>",
            category=cat,
            author=author_obj,
            status="published",
        )
        FoyertechBlogPost.objects.create(
            title="Author Draft Post",
            slug="author-draft-post",
            author=author_obj,
            status="draft",
        )

        # Delete blocked -> 409 Conflict
        del_blocked = self.client.delete(f"{self.BASE}/authors/{author_id}/")
        self.assertEqual(del_blocked.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(del_blocked.data["post_count"], 2)

        # PATCH bio, avatar, and slug rename -> revalidation tags include old & new slug + published post
        avatar2 = self._create_media("author-avatar-2")
        mock_revalidate.reset_mock()
        patch_resp = self.client.patch(
            f"{self.BASE}/authors/{author_id}/",
            {"bio": "Updated bio", "avatar": avatar2.id, "slug": "alice-principal"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["resolved_avatar"]["id"], avatar2.id)
        called_tags = mock_revalidate.call_args[0][0]
        self.assertEqual(
            called_tags,
            [
                "collection:blog",
                "collection:blog:authors",
                "collection:blog:author:alice-principal",
                "collection:blog:author:alice-writer",
                "collection:blog:author-pub-post",
            ],
        )

        # Delete empty author2 -> 204
        author2_id = author2_resp.data["id"]
        del_ok = self.client.delete(f"{self.BASE}/authors/{author2_id}/")
        self.assertEqual(del_ok.status_code, status.HTTP_204_NO_CONTENT)

    @patch(
        "foyertech_cms.blog_views.ping_indexnow",
        return_value={"pinged": True, "url": "https://foyertech.com/blog/test", "error": None},
    )
    @patch(
        "foyertech_cms.blog_views.trigger_revalidation",
        return_value={"triggered": True, "tags": [], "error": None},
    )
    def test_post_crud_publish_validation_field_validators_and_hydration(
        self, mock_revalidate, mock_indexnow
    ):
        self._auth_admin()
        cat1 = FoyertechBlogCategory.objects.create(name="Engineering", slug="engineering")
        cat2 = FoyertechBlogCategory.objects.create(name="Product", slug="product")
        avatar = self._create_media("post-author-avatar")
        featured_img = self._create_media("post-featured")
        meta_img = self._create_media("post-meta")
        author1 = FoyertechBlogAuthor.objects.create(
            name="John",
            slug="john",
            email="john@foyertech.com",
            job_title="CTO",
            credentials="PhD",
            avatar=avatar,
        )
        author2 = FoyertechBlogAuthor.objects.create(
            name="Sara",
            slug="sara",
            email="sara@foyertech.com",
        )
        tag1 = FoyertechBlogTag.objects.create(name="Python")
        tag2 = FoyertechBlogTag.objects.create(name="Scale")

        # 1. Create draft with minimal payload -> 201, IndexNow NOT called
        draft_resp = self.client.post(
            f"{self.BASE}/posts/",
            {
                "title": "Draft Engineering Guide",
                "related_services": [SERVICE_SLUGS[0], SERVICE_SLUGS[1], SERVICE_SLUGS[0]],
                "related_products": [PRODUCT_LINK_SLUGS[0], PRODUCT_LINK_SLUGS[0]],
            },
            format="json",
        )
        self.assertEqual(draft_resp.status_code, status.HTTP_201_CREATED)
        post_id = draft_resp.data["id"]
        self.assertEqual(draft_resp.data["slug"], "draft-engineering-guide")
        self.assertEqual(draft_resp.data["related_services"], [SERVICE_SLUGS[0], SERVICE_SLUGS[1]])
        self.assertEqual(draft_resp.data["related_products"], [PRODUCT_LINK_SLUGS[0]])
        self.assertEqual(draft_resp.data["resolved_media"], {})
        self.assertIsNone(draft_resp.data["category_summary"])
        self.assertIsNone(draft_resp.data["author_summary"])
        self.assertEqual(draft_resp.data["tag_summaries"], [])
        self.assertFalse(draft_resp.data["indexnow"]["pinged"])
        mock_indexnow.assert_not_called()

        # 2. Publish validation failures on empty/HTML-only content & missing fields
        pub_fail = self.client.post(
            f"{self.BASE}/posts/",
            {
                "title": "Incomplete Post",
                "status": "published",
                "content_html": "<p><br></p>",
            },
            format="json",
        )
        self.assertEqual(pub_fail.status_code, status.HTTP_400_BAD_REQUEST)
        for field in ("excerpt", "content_html", "category", "author"):
            self.assertIn(field, pub_fail.data)

        # 3. Field validators (related_services, related_products, faq_items, cta, canonical_url)
        invalid_cases = [
            {"related_services": "ai-automation"},
            {"related_services": [123]},
            {"related_services": ["unknown-service"]},
            {"related_products": "qintra"},
            {"related_products": ["unknown-product"]},
            {"faq_items": [{"question": f"Q{i}", "answer": f"A{i}"} for i in range(11)]},
            {"faq_items": [{"question": "  ", "answer": "Valid"}]},
            {"faq_items": [{"question": "Valid", "answer": ""}]},
            {"faq_items": ["not-a-dict"]},
            {"cta": "not-a-dict"},
            {"cta": {"unknownKey": "x"}},
            {"cta": {"buttonText": "Go", "buttonHref": "javascript:alert(1)"}},
            {"cta": {"buttonText": "Go", "buttonHref": "//evil.com/phish"}},
            {"canonical_url": "//evil.com/canonical"},
            {"canonical_url": "javascript:alert(1)"},
            {"canonical_url": "not-a-valid-url"},
        ]
        for bad_payload in invalid_cases:
            r = self.client.patch(f"{self.BASE}/posts/{post_id}/", bad_payload, format="json")
            self.assertEqual(
                r.status_code,
                status.HTTP_400_BAD_REQUEST,
                f"Expected 400 for payload {bad_payload}, got {r.status_code}: {r.data}",
            )

        # Explicit slug collision -> 400
        other_post = FoyertechBlogPost.objects.create(title="Existing Slug", slug="existing-slug")
        slug_coll = self.client.patch(
            f"{self.BASE}/posts/{post_id}/",
            {"slug": other_post.slug},
            format="json",
        )
        self.assertEqual(slug_coll.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("slug", slug_coll.data)

        # 4. Populate fields on draft, then partial PATCH {"status": "published"} falls back to instance fields
        prep_resp = self.client.patch(
            f"{self.BASE}/posts/{post_id}/",
            {
                "excerpt": "Concise summary",
                "content_html": "<p>Real engineering content with several words.</p>",
                "category": cat1.id,
                "author": author1.id,
                "tags": [tag1.id, tag2.id],
                "featured_image": featured_img.id,
                "meta_image": meta_img.id,
                "faq_items": [{"question": " What is it? ", "answer": " A guide. "}],
                "cta": {
                    "eyebrow": "Ready?",
                    "heading": "Talk to us",
                    "description": "Book a call",
                    "buttonText": "Contact",
                    "buttonHref": "/contact",
                },
                "canonical_url": "https://foyertech.com/blog/draft-engineering-guide",
            },
            format="json",
        )
        self.assertEqual(prep_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            prep_resp.data["faq_items"],
            [{"question": "What is it?", "answer": "A guide."}],
        )
        self.assertEqual(set(prep_resp.data["resolved_media"].keys()), {"featured_image", "meta_image"})
        self.assertEqual(prep_resp.data["resolved_media"]["featured_image"]["id"], featured_img.id)
        self.assertEqual(
            prep_resp.data["author_summary"],
            {
                "id": author1.id,
                "name": "John",
                "slug": "john",
                "job_title": "CTO",
                "credentials": "PhD",
                "avatar_url": avatar.url,
            },
        )
        self.assertEqual(
            prep_resp.data["category_summary"],
            {"id": cat1.id, "name": "Engineering", "slug": "engineering"},
        )
        self.assertEqual(len(prep_resp.data["tag_summaries"]), 2)

        # Partial publish PATCH (status only!) -> 200 + IndexNow ping
        mock_revalidate.reset_mock()
        mock_indexnow.reset_mock()
        pub_resp = self.client.patch(
            f"{self.BASE}/posts/{post_id}/",
            {"status": "published"},
            format="json",
        )
        self.assertEqual(pub_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pub_resp.data["status"], "published")
        self.assertIsNotNone(pub_resp.data["published_at"])
        self.assertTrue(pub_resp.data["indexnow"]["pinged"])
        mock_indexnow.assert_called_once_with(
            "https://foyertech.com/blog/draft-engineering-guide"
        )

        # 5. PATCH slug, category, and author -> revalidates old + new tags
        mock_revalidate.reset_mock()
        mock_indexnow.reset_mock()
        move_resp = self.client.patch(
            f"{self.BASE}/posts/{post_id}/",
            {
                "slug": "engineering-guide-v2",
                "category": cat2.id,
                "author": author2.id,
            },
            format="json",
        )
        self.assertEqual(move_resp.status_code, status.HTTP_200_OK)
        move_tags = mock_revalidate.call_args[0][0]
        for expected_tag in (
            "collection:blog",
            "collection:blog:engineering-guide-v2",
            "collection:blog:draft-engineering-guide",
            "collection:blog:categories",
            "collection:blog:category:product",
            "collection:blog:category:engineering",
            "collection:blog:authors",
            "collection:blog:author:sara",
            "collection:blog:author:john",
        ):
            self.assertIn(expected_tag, move_tags)
        mock_indexnow.assert_called_once_with("https://foyertech.com/blog/engineering-guide-v2")

        # 6. Future-scheduled published post does NOT ping IndexNow
        mock_indexnow.reset_mock()
        future_resp = self.client.post(
            f"{self.BASE}/posts/",
            {
                "title": "Future Post",
                "excerpt": "Later",
                "content_html": "<p>Scheduled</p>",
                "category": cat1.id,
                "author": author1.id,
                "status": "published",
                "published_at": (timezone.now() + timedelta(days=2)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(future_resp.status_code, status.HTTP_201_CREATED)
        self.assertFalse(future_resp.data["indexnow"]["pinged"])
        mock_indexnow.assert_not_called()

        # 7. Delete post -> 204 + revalidation
        mock_revalidate.reset_mock()
        del_resp = self.client.delete(f"{self.BASE}/posts/{post_id}/")
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(FoyertechBlogPost.objects.filter(pk=post_id).exists())
        del_tags = mock_revalidate.call_args[0][0]
        self.assertIn("collection:blog:engineering-guide-v2", del_tags)
        self.assertIn("collection:blog:category:product", del_tags)
        self.assertIn("collection:blog:author:sara", del_tags)

    def test_post_list_pagination_and_filters(self):
        self._auth_admin()
        cat_eng = FoyertechBlogCategory.objects.create(name="Engineering", slug="engineering")
        cat_ops = FoyertechBlogCategory.objects.create(name="Operations", slug="operations")
        auth_a = FoyertechBlogAuthor.objects.create(name="Alpha", slug="alpha", email="a@foyertech.com")
        auth_b = FoyertechBlogAuthor.objects.create(name="Beta", slug="beta", email="b@foyertech.com")

        p1 = FoyertechBlogPost.objects.create(
            title="Zero Downtime Deployments",
            subtitle="Blue green guide",
            slug="zero-downtime",
            excerpt="Rollout safely",
            content_html="<p>Body</p>",
            category=cat_eng,
            author=auth_a,
            status="published",
            featured=True,
        )
        p2 = FoyertechBlogPost.objects.create(
            title="Incident Playbooks",
            subtitle="Ops checklist",
            slug="incident-playbooks",
            excerpt="On-call workflow",
            content_html="<p>Body</p>",
            category=cat_ops,
            author=auth_b,
            status="draft",
            featured=False,
        )
        p3 = FoyertechBlogPost.objects.create(
            title="Observability Basics",
            subtitle="Tracing guide",
            slug="observability-basics",
            excerpt="Metrics and logs",
            content_html="<p>Body</p>",
            category=cat_eng,
            author=auth_b,
            status="published",
            featured=False,
        )

        # Pagination
        page_resp = self.client.get(f"{self.BASE}/posts/?page_size=2")
        self.assertEqual(page_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(page_resp.data["count"], 3)
        self.assertEqual(len(page_resp.data["results"]), 2)

        # Status filter
        r_status = self.client.get(f"{self.BASE}/posts/?status=draft")
        self.assertEqual([r["id"] for r in r_status.data["results"]], [p2.id])

        # Category filter by ID and by slug
        r_cat_id = self.client.get(f"{self.BASE}/posts/?category={cat_ops.id}")
        self.assertEqual([r["id"] for r in r_cat_id.data["results"]], [p2.id])
        r_cat_slug = self.client.get(f"{self.BASE}/posts/?category=engineering")
        self.assertEqual({r["id"] for r in r_cat_slug.data["results"]}, {p1.id, p3.id})

        # Author filter by ID and by slug
        r_auth_id = self.client.get(f"{self.BASE}/posts/?author={auth_a.id}")
        self.assertEqual([r["id"] for r in r_auth_id.data["results"]], [p1.id])
        r_auth_slug = self.client.get(f"{self.BASE}/posts/?author=beta")
        self.assertEqual({r["id"] for r in r_auth_slug.data["results"]}, {p2.id, p3.id})

        # Featured filter
        r_feat = self.client.get(f"{self.BASE}/posts/?featured=true")
        self.assertEqual([r["id"] for r in r_feat.data["results"]], [p1.id])
        r_not_feat = self.client.get(f"{self.BASE}/posts/?featured=false")
        self.assertEqual({r["id"] for r in r_not_feat.data["results"]}, {p2.id, p3.id})

        # Search matching subtitle / excerpt / title / slug
        r_search_sub = self.client.get(f"{self.BASE}/posts/?search=Blue green")
        self.assertEqual([r["id"] for r in r_search_sub.data["results"]], [p1.id])
        r_search_exc = self.client.get(f"{self.BASE}/posts/?search=On-call")
        self.assertEqual([r["id"] for r in r_search_exc.data["results"]], [p2.id])

    @patch(
        "foyertech_cms.blog_views.ping_indexnow",
        side_effect=RuntimeError("IndexNow network down"),
    )
    @patch(
        "foyertech_cms.blog_views.trigger_revalidation",
        side_effect=RuntimeError("Webhook crashed"),
    )
    def test_webhook_and_indexnow_failures_do_not_block_or_rollback_saves(
        self, mock_revalidate, mock_indexnow
    ):
        self._auth_admin()
        cat = FoyertechBlogCategory.objects.create(name="Resilience")
        author = FoyertechBlogAuthor.objects.create(name="Sam", email="sam@foyertech.com")

        resp = self.client.post(
            f"{self.BASE}/posts/",
            {
                "title": "Resilient Publish",
                "excerpt": "Still saves",
                "content_html": "<p>Content</p>",
                "category": cat.id,
                "author": author.id,
                "status": "published",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(FoyertechBlogPost.objects.filter(pk=resp.data["id"]).exists())
        self.assertFalse(resp.data["revalidation"]["triggered"])
        self.assertIn("Webhook crashed", resp.data["revalidation"]["error"])
        self.assertFalse(resp.data["indexnow"]["pinged"])
        self.assertIn("IndexNow network down", resp.data["indexnow"]["error"])
