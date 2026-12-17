import os
from unittest.mock import MagicMock, patch

import requests
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken
from django.test import SimpleTestCase

from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogCategory,
    FoyertechBlogPost,
    FoyertechMedia,
)
from foyertech_cms.services.indexnow import (
    DEFAULT_SITE_URL,
    INDEXNOW_ENDPOINT,
    build_blog_post_url,
    ping_indexnow,
)
from foyertech_cms.services.media_resolver import (
    find_referencing_documents,
    scrub_media_references,
)

User = get_user_model()


class BlogMediaResolverAndDeleteTests(APITestCase):
    BASE = "/foyertech/foyertech-cms/admin"

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="blog_media_admin",
            email="blogadmin@foyertech.com",
            password="StrongPassword123!",
            UserType="SuperAdmin",
        )
        self.token = str(AccessToken.for_user(self.admin_user))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token}")

    def _create_media(self, name: str) -> FoyertechMedia:
        return FoyertechMedia.objects.create(
            alt=f"{name} alt",
            filename=f"{name}.png",
            r2_key=f"foyertech/{name}.png",
            url=f"https://cdn.foyertech.test/foyertech/{name}.png",
            mime_type="image/png",
            filesize=1024,
            width=800,
            height=600,
            created_by=self.admin_user,
            updated_by=self.admin_user,
        )

    def test_find_referencing_documents_covers_author_avatar_post_fks_and_inline_html(self):
        avatar_media = self._create_media("avatar")
        featured_media = self._create_media("featured")
        meta_media = self._create_media("meta")
        inline_media = self._create_media("hero")
        lookalike_media = self._create_media("hero.png-v2")

        category = FoyertechBlogCategory.objects.create(name="Engineering")
        author = FoyertechBlogAuthor.objects.create(
            name="Aarav Mehta",
            email="aarav@foyertech.com",
            avatar=avatar_media,
        )

        published_post = FoyertechBlogPost.objects.create(
            title="Published Architecture Post",
            status="published",
            category=category,
            author=author,
            featured_image=featured_media,
            meta_image=meta_media,
            content_html=(
                "<p>Intro paragraph.</p>"
                f'<img src="{inline_media.url}" alt="Hero">'
                '<img src="https://cdn.foyertech.test/foyertech/keep.png" alt="Keep">'
            ),
        )
        draft_post = FoyertechBlogPost.objects.create(
            title="Draft Key Variant Post",
            status="draft",
            category=category,
            author=author,
            content_html=(
                "<p>Draft body.</p>"
                f'<img src="https://other-cdn.example.com/{inline_media.r2_key}?w=600" alt="Key match">'
                f'<img src="{lookalike_media.url}" alt="Lookalike">'
            ),
        )

        # Author avatar refs include published post slug tag, not draft post slug tag
        avatar_refs = find_referencing_documents(avatar_media.id)
        self.assertEqual(len(avatar_refs), 1)
        self.assertEqual(avatar_refs[0]["type"], "blog_author")
        self.assertEqual(avatar_refs[0]["slug"], author.slug)
        self.assertIn("collection:blog", avatar_refs[0]["tags"])
        self.assertIn("collection:blog:authors", avatar_refs[0]["tags"])
        self.assertIn(f"collection:blog:author:{author.slug}", avatar_refs[0]["tags"])
        self.assertIn(f"collection:blog:{published_post.slug}", avatar_refs[0]["tags"])
        self.assertNotIn(f"collection:blog:{draft_post.slug}", avatar_refs[0]["tags"])

        # Featured image & meta image refs on published post
        for m in (featured_media, meta_media):
            refs = find_referencing_documents(m.id)
            self.assertEqual(len(refs), 1)
            self.assertEqual(refs[0]["type"], "blog_post")
            self.assertEqual(refs[0]["slug"], published_post.slug)
            self.assertIn("collection:blog", refs[0]["tags"])
            self.assertIn(f"collection:blog:{published_post.slug}", refs[0]["tags"])
            self.assertIn("collection:blog:categories", refs[0]["tags"])
            self.assertIn(f"collection:blog:category:{category.slug}", refs[0]["tags"])
            self.assertIn("collection:blog:authors", refs[0]["tags"])
            self.assertIn(f"collection:blog:author:{author.slug}", refs[0]["tags"])

        # Inline img matching both full url (published) and r2_key variant (draft)
        inline_refs = find_referencing_documents(inline_media.id)
        self.assertEqual(
            {(r["type"], r["slug"]) for r in inline_refs},
            {
                ("blog_post", published_post.slug),
                ("blog_post", draft_post.slug),
            },
        )

        # Lookalike filename does NOT match inline_media
        lookalike_refs = find_referencing_documents(lookalike_media.id)
        self.assertEqual(
            {(r["type"], r["slug"]) for r in lookalike_refs},
            {("blog_post", draft_post.slug)},
        )
        # Ensure prefix lookalike media is not flagged by inline_media's post
        only_hero_post = FoyertechBlogPost.objects.create(
            title="Only Lookalike Post",
            status="draft",
            content_html=f'<img src="{lookalike_media.url}" alt="Only lookalike">',
        )
        inline_slugs = {r["slug"] for r in find_referencing_documents(inline_media.id)}
        self.assertNotIn(only_hero_post.slug, inline_slugs)

    def test_delete_returns_409_when_referenced_only_in_content_html_or_author_avatar(self):
        inline_only = self._create_media("inline-only")
        avatar_only = self._create_media("avatar-only")

        author = FoyertechBlogAuthor.objects.create(
            name="Neha Rao",
            email="neha@foyertech.com",
            avatar=avatar_only,
        )
        post = FoyertechBlogPost.objects.create(
            title="Inline Only Post",
            status="published",
            author=author,
            content_html=f'<p>Text</p><img src="{inline_only.url}" alt="Inline">',
        )

        resp_inline = self.client.delete(f"{self.BASE}/media/{inline_only.id}/")
        self.assertEqual(resp_inline.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(resp_inline.data["referenced_by"][0]["type"], "blog_post")
        self.assertEqual(resp_inline.data["referenced_by"][0]["slug"], post.slug)
        self.assertTrue(FoyertechMedia.objects.filter(pk=inline_only.id).exists())

        resp_avatar = self.client.delete(f"{self.BASE}/media/{avatar_only.id}/")
        self.assertEqual(resp_avatar.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(resp_avatar.data["referenced_by"][0]["type"], "blog_author")
        self.assertEqual(resp_avatar.data["referenced_by"][0]["slug"], author.slug)
        self.assertTrue(FoyertechMedia.objects.filter(pk=avatar_only.id).exists())

    def test_force_delete_scrubs_targeted_img_tags_fks_updates_word_count_and_revalidates(self):
        target_media = self._create_media("target-pic")
        keep_media = self._create_media("keep-pic")
        category = FoyertechBlogCategory.objects.create(name="Product")
        author = FoyertechBlogAuthor.objects.create(
            name="Rohan Verma",
            email="rohan@foyertech.com",
            avatar=target_media,
        )

        auto_post = FoyertechBlogPost.objects.create(
            title="Auto Read Time Post",
            status="published",
            category=category,
            author=author,
            featured_image=target_media,
            meta_image=target_media,
            content_html=(
                "<p>First sentence stays intact.</p>"
                f'<img src="{target_media.url}" alt="Target">'
                f'<img src="{keep_media.url}" alt="Keep">'
                "<p>Second sentence also stays.</p>"
            ),
        )
        custom_post = FoyertechBlogPost.objects.create(
            title="Custom Read Time Post",
            status="draft",
            author=author,
            meta_image=target_media,
            read_time="7 min custom",
            content_html=(
                "<p>Draft prose remains.</p>"
                f'<img src="/media/{target_media.r2_key}" alt="Target Key">'
            ),
        )

        with patch("foyertech_cms.views.delete_media_file") as mock_del_file, patch(
            "foyertech_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": [], "error": None},
        ) as mock_reval:
            resp = self.client.delete(f"{self.BASE}/media/{target_media.id}/?force=true")

        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        mock_del_file.assert_called_once_with(target_media.r2_key)
        self.assertFalse(FoyertechMedia.objects.filter(pk=target_media.id).exists())

        author.refresh_from_db()
        auto_post.refresh_from_db()
        custom_post.refresh_from_db()

        self.assertIsNone(author.avatar_id)
        self.assertIsNone(auto_post.featured_image_id)
        self.assertIsNone(auto_post.meta_image_id)
        self.assertNotIn("target-pic.png", auto_post.content_html)
        self.assertIn("keep-pic.png", auto_post.content_html)
        self.assertIn("<p>First sentence stays intact.</p>", auto_post.content_html)
        self.assertIn("<p>Second sentence also stays.</p>", auto_post.content_html)
        self.assertEqual(auto_post.word_count, 8)
        self.assertEqual(auto_post.read_time, "1 min read")

        self.assertIsNone(custom_post.meta_image_id)
        self.assertNotIn("target-pic.png", custom_post.content_html)
        self.assertIn("<p>Draft prose remains.</p>", custom_post.content_html)
        self.assertEqual(custom_post.word_count, 3)
        self.assertEqual(custom_post.read_time, "7 min custom")

        mock_reval.assert_called_once()
        called_tags = mock_reval.call_args.args[0]
        self.assertEqual(len(called_tags), len(set(called_tags)))
        for expected_tag in (
            "collection:blog",
            "collection:blog:authors",
            f"collection:blog:author:{author.slug}",
            f"collection:blog:{auto_post.slug}",
            f"collection:blog:{custom_post.slug}",
            "collection:blog:categories",
            f"collection:blog:category:{category.slug}",
        ):
            self.assertIn(expected_tag, called_tags)

    def test_scrub_media_references_handles_unsaved_or_none(self):
        self.assertEqual(scrub_media_references(None), [])
        unsaved = FoyertechMedia(alt="u", filename="u.png", r2_key="f/u.png", url="/media/f/u.png", mime_type="image/png")
        self.assertEqual(scrub_media_references(unsaved), [])


class IndexNowServiceTests(SimpleTestCase):
    def test_build_blog_post_url_default_and_env_override(self):
        self.assertEqual(DEFAULT_SITE_URL, "https://foyertech.com")
        self.assertEqual(INDEXNOW_ENDPOINT, "https://api.indexnow.org/indexnow")

        with patch.dict(os.environ, {"FOYERTECH_SITE_URL": ""}, clear=False):
            self.assertEqual(
                build_blog_post_url("/ai-systems-2026"),
                "https://foyertech.com/blog/ai-systems-2026",
            )

        with patch.dict(
            os.environ,
            {"FOYERTECH_SITE_URL": " https://staging.foyertech.com/ "},
            clear=False,
        ):
            self.assertEqual(
                build_blog_post_url("ai-systems-2026"),
                "https://staging.foyertech.com/blog/ai-systems-2026",
            )

    def test_ping_indexnow_skip_success_non_2xx_and_network_error(self):
        post_url = "https://foyertech.com/blog/ai-systems-2026"

        # Unconfigured key -> skip without HTTP call
        with patch.dict(os.environ, {"FOYERTECH_INDEXNOW_API_KEY": ""}, clear=False), patch(
            "foyertech_cms.services.indexnow.requests.get"
        ) as mock_get:
            res = ping_indexnow(post_url)
            self.assertEqual(res, {"pinged": False, "url": post_url, "error": None})
            mock_get.assert_not_called()

        # Configured key
        with patch.dict(os.environ, {"FOYERTECH_INDEXNOW_API_KEY": "foyer-idx-key"}, clear=False):
            # 200 / 202 success
            ok_resp = MagicMock(status_code=200, text="ok")
            with patch(
                "foyertech_cms.services.indexnow.requests.get",
                return_value=ok_resp,
            ) as mock_get:
                res = ping_indexnow(post_url)
                self.assertEqual(res, {"pinged": True, "url": post_url, "error": None})
                mock_get.assert_called_once_with(
                    INDEXNOW_ENDPOINT,
                    params={"url": post_url, "key": "foyer-idx-key"},
                    timeout=3,
                )

            # Non-2xx response
            err_resp = MagicMock(status_code=429, text="rate limited")
            with patch(
                "foyertech_cms.services.indexnow.requests.get",
                return_value=err_resp,
            ), self.assertLogs("foyertech_cms.services.indexnow", level="WARNING"):
                res = ping_indexnow(post_url)
                self.assertFalse(res["pinged"])
                self.assertEqual(res["url"], post_url)
                self.assertIn("429", res["error"])

            # Network exception
            with patch(
                "foyertech_cms.services.indexnow.requests.get",
                side_effect=requests.Timeout("indexnow timed out"),
            ), self.assertLogs("foyertech_cms.services.indexnow", level="WARNING"):
                res = ping_indexnow(post_url)
                self.assertFalse(res["pinged"])
                self.assertEqual(res["url"], post_url)
                self.assertIn("indexnow timed out", res["error"])
