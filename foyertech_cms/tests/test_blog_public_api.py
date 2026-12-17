import os
from datetime import timedelta
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogCategory,
    FoyertechBlogPost,
    FoyertechBlogTag,
    FoyertechMedia,
)


class PublicBlogApiTests(APITestCase):
    API_BASE = "/api/foyertech-cms/public/blog"
    TENANT_BASE = "/foyertech/foyertech-cms/public/blog"
    API_KEY = "test-public-cms-key"

    def setUp(self):
        self.client = APIClient()

    def _headers(self, key: str | None = API_KEY) -> dict[str, str]:
        if key is None:
            return {}
        return {"HTTP_X_FOYERTECH_CMS_KEY": key}

    def _create_media(self, suffix: str) -> FoyertechMedia:
        return FoyertechMedia.objects.create(
            alt=f"Alt {suffix}",
            filename=f"blog-{suffix}.png",
            r2_key=f"foyertech/blog-{suffix}.png",
            url=f"https://cdn.example.com/foyertech/blog-{suffix}.png",
            mime_type="image/png",
            filesize=2048,
            width=1200,
            height=630,
        )

    def _expected_media_dict(self, media: FoyertechMedia) -> dict:
        return {
            "id": media.id,
            "url": media.url,
            "alt": media.alt,
            "filename": media.filename,
            "mimeType": media.mime_type,
            "filesize": media.filesize,
            "width": media.width,
            "height": media.height,
        }

    def test_public_blog_endpoints_enforce_api_key_and_read_only_methods(self):
        avatar = self._create_media("avatar")
        category = FoyertechBlogCategory.objects.create(
            name="Engineering", slug="engineering"
        )
        author = FoyertechBlogAuthor.objects.create(
            name="Alice Dev",
            slug="alice-dev",
            email="alice@foyertech.com",
            avatar=avatar,
        )
        post = FoyertechBlogPost.objects.create(
            title="Live Post",
            slug="live-post",
            excerpt="Summary text",
            content_html="<p>Published content</p>",
            category=category,
            author=author,
            status="published",
            published_at=timezone.now() - timedelta(hours=1),
        )

        get_urls = [
            f"{self.API_BASE}/posts/",
            f"{self.API_BASE}/posts/{post.slug}/",
            f"{self.API_BASE}/categories/",
            f"{self.API_BASE}/categories/{category.slug}/",
            f"{self.API_BASE}/authors/",
            f"{self.API_BASE}/authors/{author.slug}/",
        ]

        with override_settings(DEBUG=False), patch.dict(
            os.environ, {"FOYERTECH_CMS_API_KEY": self.API_KEY}, clear=False
        ):
            for url in get_urls:
                self.assertEqual(
                    self.client.get(url).status_code,
                    status.HTTP_403_FORBIDDEN,
                )
                self.assertEqual(
                    self.client.get(url, **self._headers("wrong-key")).status_code,
                    status.HTTP_403_FORBIDDEN,
                )
                valid_resp = self.client.get(url, **self._headers())
                self.assertEqual(valid_resp.status_code, status.HTTP_200_OK)

                tenant_url = url.replace(self.API_BASE, self.TENANT_BASE)
                tenant_resp = self.client.get(tenant_url, **self._headers())
                self.assertEqual(tenant_resp.status_code, status.HTTP_200_OK)
                self.assertEqual(tenant_resp.json(), valid_resp.json())

                for method in ("post", "put", "patch", "delete"):
                    resp = getattr(self.client, method)(
                        url, data={}, format="json", **self._headers()
                    )
                    self.assertEqual(resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

        with override_settings(DEBUG=False), patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FOYERTECH_CMS_API_KEY", None)
            for url in get_urls:
                self.assertEqual(
                    self.client.get(url).status_code,
                    status.HTTP_403_FORBIDDEN,
                )

    def test_visibility_guards_exclude_draft_and_future_posts_and_empty_taxonomies(self):
        now = timezone.now()
        cat_live = FoyertechBlogCategory.objects.create(
            name="Live Cat", slug="live-cat", display_order=1
        )
        cat_draft_only = FoyertechBlogCategory.objects.create(
            name="Draft Only Cat", slug="draft-only-cat", display_order=2
        )
        cat_future_only = FoyertechBlogCategory.objects.create(
            name="Future Only Cat", slug="future-only-cat", display_order=3
        )
        cat_empty = FoyertechBlogCategory.objects.create(
            name="Empty Cat", slug="empty-cat", display_order=4
        )

        author_live = FoyertechBlogAuthor.objects.create(
            name="Live Author", slug="live-author", email="live@foyertech.com"
        )
        author_draft_only = FoyertechBlogAuthor.objects.create(
            name="Draft Author", slug="draft-author", email="draft@foyertech.com"
        )
        author_future_only = FoyertechBlogAuthor.objects.create(
            name="Future Author", slug="future-author", email="future@foyertech.com"
        )

        tag_a = FoyertechBlogTag.objects.create(name="AI", slug="ai")
        tag_b = FoyertechBlogTag.objects.create(name="Cloud", slug="cloud")

        live_post = FoyertechBlogPost.objects.create(
            title="Live Post",
            slug="live-post",
            excerpt="Visible excerpt",
            content_html="<p>Visible body</p>",
            category=cat_live,
            author=author_live,
            status="published",
            published_at=now - timedelta(minutes=5),
        )
        live_post.tags.set([tag_a, tag_b])

        null_published_at_post = FoyertechBlogPost.objects.create(
            title="Legacy Published Post",
            slug="legacy-published-post",
            excerpt="Legacy excerpt",
            content_html="<p>Legacy body</p>",
            category=cat_live,
            author=author_live,
            status="published",
            published_at=now - timedelta(minutes=10),
        )
        FoyertechBlogPost.objects.filter(pk=null_published_at_post.pk).update(
            published_at=None
        )

        draft_post = FoyertechBlogPost.objects.create(
            title="Draft Post",
            slug="draft-post",
            excerpt="Draft excerpt",
            content_html="<p>Draft body</p>",
            category=cat_draft_only,
            author=author_draft_only,
            status="draft",
        )
        future_post = FoyertechBlogPost.objects.create(
            title="Future Post",
            slug="future-post",
            excerpt="Future excerpt",
            content_html="<p>Future body</p>",
            category=cat_future_only,
            author=author_future_only,
            status="published",
            published_at=now + timedelta(minutes=10),
        )
        # Also attach a draft & future post to cat_live / author_live to verify postCount
        FoyertechBlogPost.objects.create(
            title="Extra Draft",
            slug="extra-draft",
            excerpt="Hidden",
            content_html="<p>Hidden</p>",
            category=cat_live,
            author=author_live,
            status="draft",
        )
        FoyertechBlogPost.objects.create(
            title="Extra Future",
            slug="extra-future",
            excerpt="Hidden future",
            content_html="<p>Hidden future</p>",
            category=cat_live,
            author=author_live,
            status="published",
            published_at=now + timedelta(minutes=10),
        )

        with patch.dict(
            os.environ, {"FOYERTECH_CMS_API_KEY": self.API_KEY}, clear=False
        ):
            posts_resp = self.client.get(f"{self.API_BASE}/posts/", **self._headers())
            self.assertEqual(posts_resp.status_code, status.HTTP_200_OK)
            slugs = {item["slug"] for item in posts_resp.json()}
            self.assertEqual(slugs, {live_post.slug, null_published_at_post.slug})

            for hidden_slug in (draft_post.slug, future_post.slug, "missing-post"):
                self.assertEqual(
                    self.client.get(
                        f"{self.API_BASE}/posts/{hidden_slug}/", **self._headers()
                    ).status_code,
                    status.HTTP_404_NOT_FOUND,
                )

            cats_resp = self.client.get(
                f"{self.API_BASE}/categories/", **self._headers()
            )
            self.assertEqual(cats_resp.status_code, status.HTTP_200_OK)
            cats_data = cats_resp.json()
            self.assertEqual([c["slug"] for c in cats_data], [cat_live.slug])
            self.assertEqual(cats_data[0]["postCount"], 2)

            for hidden_cat in (cat_draft_only.slug, cat_future_only.slug, cat_empty.slug, "no-cat"):
                self.assertEqual(
                    self.client.get(
                        f"{self.API_BASE}/categories/{hidden_cat}/", **self._headers()
                    ).status_code,
                    status.HTTP_404_NOT_FOUND,
                )

            authors_resp = self.client.get(
                f"{self.API_BASE}/authors/", **self._headers()
            )
            self.assertEqual(authors_resp.status_code, status.HTTP_200_OK)
            authors_data = authors_resp.json()
            self.assertEqual([a["slug"] for a in authors_data], [author_live.slug])
            self.assertEqual(authors_data[0]["postCount"], 2)

            for hidden_author in (author_draft_only.slug, author_future_only.slug, "no-author"):
                self.assertEqual(
                    self.client.get(
                        f"{self.API_BASE}/authors/{hidden_author}/", **self._headers()
                    ).status_code,
                    status.HTTP_404_NOT_FOUND,
                )

    def test_camelcase_summary_and_detail_payload_shapes(self):
        featured_img = self._create_media("featured")
        meta_img = self._create_media("meta")
        avatar_img = self._create_media("avatar")

        category = FoyertechBlogCategory.objects.create(
            name="Architecture",
            slug="architecture",
            description="Systems design posts",
            display_order=1,
        )
        tag = FoyertechBlogTag.objects.create(name="Django REST", slug="django-rest")
        author = FoyertechBlogAuthor.objects.create(
            name="Priya Nair",
            slug="priya-nair",
            email="priya@foyertech.com",
            role="author",
            job_title="Principal Architect",
            credentials="M.Tech, AWS SA",
            avatar=avatar_img,
            bio="Designs distributed backends.",
            linkedin="https://linkedin.com/in/priyanair",
        )
        published_at = timezone.now() - timedelta(days=1)
        post = FoyertechBlogPost.objects.create(
            title="Designing Resilient APIs",
            subtitle="Patterns for multi-tenant reliability",
            slug="designing-resilient-apis",
            featured_image=featured_img,
            excerpt="Practical patterns for resilient services.",
            content_html="<p>One two three four five</p>",
            read_time="4 min read",
            category=category,
            author=author,
            related_services=["custom-software", "cloud-devops"],
            related_products=["crm", "qintra"],
            faq_items=[{"question": "Why retries?", "answer": "To handle transient faults."}],
            cta={
                "eyebrow": "Next Step",
                "heading": "Talk to our team",
                "description": "",
                "buttonText": "Contact Us",
                "buttonHref": "/contact",
            },
            status="published",
            published_at=published_at,
            featured=True,
            primary_keyword="resilient apis",
            secondary_keywords="api gateway, circuit breaker, , idempotency",
            canonical_url="https://foyertech.com/blog/designing-resilient-apis",
            meta_title="Resilient APIs Guide",
            meta_description="Learn how Foyertech builds resilient APIs.",
            meta_image=meta_img,
        )
        post.tags.add(tag)

        blank_cta_post = FoyertechBlogPost.objects.create(
            title="Minimal Post",
            slug="minimal-post",
            excerpt="Short excerpt",
            content_html="<p>Short body</p>",
            category=category,
            author=author,
            cta={"eyebrow": "", "heading": "   "},
            status="published",
            published_at=published_at - timedelta(hours=2),
        )
        FoyertechBlogPost.objects.filter(pk=blank_cta_post.pk).update(read_time="")

        with patch.dict(
            os.environ, {"FOYERTECH_CMS_API_KEY": self.API_KEY}, clear=False
        ):
            list_resp = self.client.get(f"{self.API_BASE}/posts/", **self._headers())
            self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
            summaries = list_resp.json()
            self.assertEqual(len(summaries), 2)

            summary = summaries[0]
            self.assertEqual(
                set(summary.keys()),
                {
                    "id",
                    "title",
                    "subtitle",
                    "slug",
                    "excerpt",
                    "featuredImage",
                    "category",
                    "tags",
                    "author",
                    "wordCount",
                    "readTime",
                    "relatedServices",
                    "relatedProducts",
                    "featured",
                    "publishedAt",
                    "updatedAt",
                },
            )
            self.assertNotIn("contentHtml", summary)
            self.assertNotIn("faqItems", summary)
            self.assertNotIn("cta", summary)
            self.assertNotIn("seo", summary)
            self.assertEqual(summary["featuredImage"], self._expected_media_dict(featured_img))
            self.assertEqual(
                summary["category"],
                {"id": category.id, "name": "Architecture", "slug": "architecture"},
            )
            self.assertEqual(
                summary["tags"],
                [{"id": tag.id, "name": "Django REST", "slug": "django-rest"}],
            )
            self.assertEqual(
                summary["author"],
                {
                    "id": author.id,
                    "name": "Priya Nair",
                    "slug": "priya-nair",
                    "jobTitle": "Principal Architect",
                    "credentials": "M.Tech, AWS SA",
                    "avatar": self._expected_media_dict(avatar_img),
                },
            )
            self.assertEqual(summary["wordCount"], 5)
            self.assertEqual(summary["readTime"], "4 min read")
            self.assertEqual(summary["relatedServices"], ["custom-software", "cloud-devops"])
            self.assertEqual(summary["relatedProducts"], ["crm", "qintra"])
            self.assertTrue(summary["featured"])
            self.assertEqual(summary["publishedAt"], post.published_at.isoformat())
            self.assertEqual(summary["updatedAt"], post.updated_at.isoformat())

            self.assertEqual(summaries[1]["readTime"], "1 min read")
            self.assertIsNone(summaries[1]["featuredImage"])

            detail_resp = self.client.get(
                f"{self.API_BASE}/posts/{post.slug}/", **self._headers()
            )
            self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
            detail = detail_resp.json()
            self.assertEqual(detail["contentHtml"], "<p>One two three four five</p>")
            self.assertEqual(
                detail["faqItems"],
                [{"question": "Why retries?", "answer": "To handle transient faults."}],
            )
            self.assertEqual(
                detail["cta"],
                {
                    "eyebrow": "Next Step",
                    "heading": "Talk to our team",
                    "buttonText": "Contact Us",
                    "buttonHref": "/contact",
                },
            )
            self.assertEqual(
                detail["author"],
                {
                    "id": author.id,
                    "name": "Priya Nair",
                    "slug": "priya-nair",
                    "role": "author",
                    "jobTitle": "Principal Architect",
                    "credentials": "M.Tech, AWS SA",
                    "bio": "Designs distributed backends.",
                    "linkedin": "https://linkedin.com/in/priyanair",
                    "avatar": self._expected_media_dict(avatar_img),
                },
            )
            self.assertEqual(
                detail["seo"],
                {
                    "primaryKeyword": "resilient apis",
                    "secondaryKeywords": ["api gateway", "circuit breaker", "idempotency"],
                    "canonicalUrl": "https://foyertech.com/blog/designing-resilient-apis",
                    "metaTitle": "Resilient APIs Guide",
                    "metaDescription": "Learn how Foyertech builds resilient APIs.",
                    "metaImage": self._expected_media_dict(meta_img),
                },
            )

            minimal_detail = self.client.get(
                f"{self.API_BASE}/posts/{blank_cta_post.slug}/", **self._headers()
            ).json()
            self.assertIsNone(minimal_detail["cta"])
            self.assertEqual(
                minimal_detail["seo"],
                {
                    "primaryKeyword": None,
                    "secondaryKeywords": [],
                    "canonicalUrl": None,
                    "metaTitle": None,
                    "metaDescription": None,
                    "metaImage": None,
                },
            )

    def test_post_list_filters_and_ordering(self):
        now = timezone.now()
        cat_a = FoyertechBlogCategory.objects.create(name="Cat A", slug="cat-a")
        cat_b = FoyertechBlogCategory.objects.create(name="Cat B", slug="cat-b")
        author_a = FoyertechBlogAuthor.objects.create(
            name="Author A", slug="author-a", email="a@foyertech.com"
        )
        author_b = FoyertechBlogAuthor.objects.create(
            name="Author B", slug="author-b", email="b@foyertech.com"
        )
        tag_x = FoyertechBlogTag.objects.create(name="Tag X", slug="tag-x")
        tag_y = FoyertechBlogTag.objects.create(name="Tag Y", slug="tag-y")

        p_newest_non_featured = FoyertechBlogPost.objects.create(
            title="Newest Regular",
            slug="newest-regular",
            excerpt="e",
            content_html="<p>b</p>",
            category=cat_a,
            author=author_a,
            related_services=["ai-automation"],
            related_products=["bolt"],
            featured=False,
            status="published",
            published_at=now - timedelta(hours=1),
        )
        p_newest_non_featured.tags.add(tag_x)

        p_featured_older = FoyertechBlogPost.objects.create(
            title="Featured Older",
            slug="featured-older",
            excerpt="e",
            content_html="<p>b</p>",
            category=cat_b,
            author=author_b,
            related_services=["ai-automation", "custom-software"],
            related_products=["crm"],
            featured=True,
            status="published",
            published_at=now - timedelta(days=5),
        )
        p_featured_older.tags.add(tag_y)

        p_featured_newer = FoyertechBlogPost.objects.create(
            title="Featured Newer",
            slug="featured-newer",
            excerpt="e",
            content_html="<p>b</p>",
            category=cat_a,
            author=author_b,
            related_services=["custom-software"],
            related_products=["bolt", "crm"],
            featured=True,
            status="published",
            published_at=now - timedelta(days=2),
        )
        p_featured_newer.tags.add(tag_x, tag_y)

        with patch.dict(
            os.environ, {"FOYERTECH_CMS_API_KEY": self.API_KEY}, clear=False
        ):
            # Default order: featured first, then newest published_at
            all_slugs = [
                p["slug"]
                for p in self.client.get(
                    f"{self.API_BASE}/posts/", **self._headers()
                ).json()
            ]
            self.assertEqual(
                all_slugs,
                [p_featured_newer.slug, p_featured_older.slug, p_newest_non_featured.slug],
            )

            self.assertEqual(
                [
                    p["slug"]
                    for p in self.client.get(
                        f"{self.API_BASE}/posts/?category=cat-a", **self._headers()
                    ).json()
                ],
                [p_featured_newer.slug, p_newest_non_featured.slug],
            )
            self.assertEqual(
                [
                    p["slug"]
                    for p in self.client.get(
                        f"{self.API_BASE}/posts/?tag=tag-y", **self._headers()
                    ).json()
                ],
                [p_featured_newer.slug, p_featured_older.slug],
            )
            self.assertEqual(
                [
                    p["slug"]
                    for p in self.client.get(
                        f"{self.API_BASE}/posts/?author=author-a", **self._headers()
                    ).json()
                ],
                [p_newest_non_featured.slug],
            )
            self.assertEqual(
                [
                    p["slug"]
                    for p in self.client.get(
                        f"{self.API_BASE}/posts/?featured=true", **self._headers()
                    ).json()
                ],
                [p_featured_newer.slug, p_featured_older.slug],
            )
            self.assertEqual(
                [
                    p["slug"]
                    for p in self.client.get(
                        f"{self.API_BASE}/posts/?featured=0", **self._headers()
                    ).json()
                ],
                [p_newest_non_featured.slug],
            )
            self.assertEqual(
                [
                    p["slug"]
                    for p in self.client.get(
                        f"{self.API_BASE}/posts/?service=ai-automation",
                        **self._headers(),
                    ).json()
                ],
                [p_featured_older.slug, p_newest_non_featured.slug],
            )
            self.assertEqual(
                [
                    p["slug"]
                    for p in self.client.get(
                        f"{self.API_BASE}/posts/?product=bolt", **self._headers()
                    ).json()
                ],
                [p_featured_newer.slug, p_newest_non_featured.slug],
            )
            # service filter applied BEFORE limit
            self.assertEqual(
                [
                    p["slug"]
                    for p in self.client.get(
                        f"{self.API_BASE}/posts/?service=ai-automation&limit=1",
                        **self._headers(),
                    ).json()
                ],
                [p_featured_older.slug],
            )
            # Invalid/non-positive limits ignored cleanly
            for bad_limit in ("0", "-2", "abc"):
                self.assertEqual(
                    len(
                        self.client.get(
                            f"{self.API_BASE}/posts/?limit={bad_limit}",
                            **self._headers(),
                        ).json()
                    ),
                    3,
                )

    def test_categories_and_authors_list_and_detail_payloads(self):
        now = timezone.now()
        avatar = self._create_media("auth-av")
        cat_z = FoyertechBlogCategory.objects.create(
            name="Zeta", slug="zeta", description="Zeta desc", display_order=2
        )
        cat_a = FoyertechBlogCategory.objects.create(
            name="Alpha", slug="alpha", description="Alpha desc", display_order=1
        )
        author_b = FoyertechBlogAuthor.objects.create(
            name="Zara",
            slug="zara",
            email="zara@foyertech.com",
            role="editor",
            job_title="Editor",
            credentials="PhD",
            bio="Writes cleanly.",
            linkedin="https://linkedin.com/in/zara",
            avatar=avatar,
        )
        author_a = FoyertechBlogAuthor.objects.create(
            name="Aaron",
            slug="aaron",
            email="aaron@foyertech.com",
        )

        p1 = FoyertechBlogPost.objects.create(
            title="Alpha Post",
            slug="alpha-post",
            excerpt="Excerpt 1",
            content_html="<p>Body 1</p>",
            category=cat_a,
            author=author_b,
            status="published",
            published_at=now - timedelta(hours=2),
        )
        p2 = FoyertechBlogPost.objects.create(
            title="Zeta Post",
            slug="zeta-post",
            excerpt="Excerpt 2",
            content_html="<p>Body 2</p>",
            category=cat_z,
            author=author_a,
            status="published",
            published_at=now - timedelta(hours=1),
        )

        with patch.dict(
            os.environ, {"FOYERTECH_CMS_API_KEY": self.API_KEY}, clear=False
        ):
            cat_list = self.client.get(
                f"{self.API_BASE}/categories/", **self._headers()
            ).json()
            self.assertEqual(
                cat_list,
                [
                    {
                        "id": cat_a.id,
                        "name": "Alpha",
                        "slug": "alpha",
                        "description": "Alpha desc",
                        "displayOrder": 1,
                        "postCount": 1,
                    },
                    {
                        "id": cat_z.id,
                        "name": "Zeta",
                        "slug": "zeta",
                        "description": "Zeta desc",
                        "displayOrder": 2,
                        "postCount": 1,
                    },
                ],
            )

            cat_detail = self.client.get(
                f"{self.API_BASE}/categories/alpha/", **self._headers()
            )
            self.assertEqual(cat_detail.status_code, status.HTTP_200_OK)
            self.assertEqual(cat_detail.json()["category"], cat_list[0])
            self.assertEqual([p["slug"] for p in cat_detail.json()["posts"]], [p1.slug])
            self.assertNotIn("contentHtml", cat_detail.json()["posts"][0])

            author_list = self.client.get(
                f"{self.API_BASE}/authors/", **self._headers()
            ).json()
            self.assertEqual(
                author_list,
                [
                    {
                        "id": author_a.id,
                        "name": "Aaron",
                        "slug": "aaron",
                        "role": "contributor",
                        "jobTitle": "",
                        "credentials": "",
                        "bio": "",
                        "linkedin": "",
                        "avatar": None,
                        "postCount": 1,
                    },
                    {
                        "id": author_b.id,
                        "name": "Zara",
                        "slug": "zara",
                        "role": "editor",
                        "jobTitle": "Editor",
                        "credentials": "PhD",
                        "bio": "Writes cleanly.",
                        "linkedin": "https://linkedin.com/in/zara",
                        "avatar": self._expected_media_dict(avatar),
                        "postCount": 1,
                    },
                ],
            )
            for item in author_list:
                self.assertNotIn("email", item)

            author_detail = self.client.get(
                f"{self.API_BASE}/authors/zara/", **self._headers()
            )
            self.assertEqual(author_detail.status_code, status.HTTP_200_OK)
            self.assertEqual(author_detail.json()["author"], author_list[1])
            self.assertEqual([p["slug"] for p in author_detail.json()["posts"]], [p1.slug])
            self.assertNotIn("contentHtml", author_detail.json()["posts"][0])
            self.assertEqual(
                self.client.get(
                    f"{self.API_BASE}/authors/aaron/", **self._headers()
                ).json()["posts"][0]["slug"],
                p2.slug,
            )
