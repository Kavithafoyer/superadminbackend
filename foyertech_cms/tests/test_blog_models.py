from django.contrib import admin
from django.db.models.deletion import ProtectedError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from foyertech_cms.constants import (
    BLOG_AUTHOR_ROLE_CHOICES,
    BLOG_POST_STATUS_CHOICES,
    PRODUCT_LINK_SLUGS,
    PRODUCT_LINK_TITLES,
)
from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogCategory,
    FoyertechBlogPost,
    FoyertechBlogTag,
    FoyertechMedia,
)
from foyertech_cms.services.blog_utils import (
    assign_unique_slug,
    compute_word_count_and_read_time,
    format_slug,
    scrub_media_img_tags,
    strip_html_to_text,
)


class BlogConstantsAndUtilsTest(SimpleTestCase):
    def test_blog_constants_match_spec(self):
        self.assertEqual(PRODUCT_LINK_SLUGS, ("pegatto-crm", "qintra"))
        self.assertEqual(
            PRODUCT_LINK_TITLES,
            {
                "pegatto-crm": "Pegatto Platform Suite",
                "qintra": "Qintra QA Platform",
            },
        )
        self.assertEqual(
            BLOG_POST_STATUS_CHOICES,
            (("draft", "Draft"), ("published", "Published")),
        )
        self.assertEqual(
            BLOG_AUTHOR_ROLE_CHOICES,
            (
                ("super_admin", "Super Admin"),
                ("admin", "Admin"),
                ("editor", "Editor"),
                ("contributor", "Contributor"),
            ),
        )

    def test_format_slug_and_strip_html_and_word_count(self):
        self.assertEqual(format_slug("  AI & Automation: 2026! "), "ai-automation-2026")
        self.assertEqual(format_slug("___"), "")
        self.assertEqual(format_slug("你好世界"), "")

        plain = strip_html_to_text(
            "<h1>Hello &amp; Welcome</h1><p>First   paragraph.</p><script>bad()</script>"
        )
        self.assertEqual(plain, "Hello & Welcome First paragraph.")

        self.assertEqual(compute_word_count_and_read_time(""), (0, "1 min read"))
        words_410 = "<p>" + " ".join(["word"] * 410) + "</p>"
        self.assertEqual(compute_word_count_and_read_time(words_410), (410, "2 min read"))

    def test_scrub_media_img_tags_removes_matching_and_preserves_others(self):
        html = (
            '<p>Intro text</p>'
            '<img src="https://cdn.example.com/foyertech/media/hero.png" alt="Hero" />'
            '<p>Middle</p>'
            '<img class="keep" src="https://cdn.example.com/foyertech/media/other.png" alt="Other">'
            '<p>Outro</p>'
        )
        cleaned, changed = scrub_media_img_tags(
            html,
            media_url="https://cdn.example.com/foyertech/media/hero.png",
            r2_key="foyertech/media/hero.png",
        )
        self.assertTrue(changed)
        self.assertNotIn("hero.png", cleaned)
        self.assertIn("other.png", cleaned)
        self.assertIn("<p>Intro text</p>", cleaned)
        self.assertIn("<p>Middle</p>", cleaned)
        self.assertIn("<p>Outro</p>", cleaned)

        # Match by r2_key alone even when domain differs
        cleaned_key, changed_key = scrub_media_img_tags(
            html,
            media_url="https://old-cdn.example.com/unused.png",
            r2_key="foyertech/media/hero.png",
        )
        self.assertTrue(changed_key)
        self.assertNotIn("hero.png", cleaned_key)
        self.assertIn("other.png", cleaned_key)

        # Unmatched media returns original html and changed=False
        unchanged, did_change = scrub_media_img_tags(
            html,
            media_url="https://cdn.example.com/foyertech/media/missing.png",
            r2_key="foyertech/media/missing.png",
        )
        self.assertFalse(did_change)
        self.assertEqual(unchanged, html)


class BlogModelsTest(TestCase):
    def test_category_tag_author_auto_slugs_and_collisions(self):
        cat1 = FoyertechBlogCategory.objects.create(name="AI Engineering")
        cat2 = FoyertechBlogCategory.objects.create(name="AI & Engineering")
        cat_non_ascii = FoyertechBlogCategory.objects.create(name="！！！")
        self.assertEqual(cat1.slug, "ai-engineering")
        self.assertEqual(cat2.slug, "ai-engineering-2")
        self.assertTrue(cat_non_ascii.slug)
        # Re-saving existing instance preserves its own slug
        cat1.description = "Updated"
        cat1.save()
        self.assertEqual(cat1.slug, "ai-engineering")

        tag1 = FoyertechBlogTag.objects.create(name="Zero Trust")
        tag2 = FoyertechBlogTag.objects.create(name="Zero-Trust!")
        self.assertEqual(tag1.slug, "zero-trust")
        self.assertEqual(tag2.slug, "zero-trust-2")

        author1 = FoyertechBlogAuthor.objects.create(
            name="Asha Rao",
            email="asha1@foyertech.com",
        )
        author2 = FoyertechBlogAuthor.objects.create(
            name="Asha Rao",
            email="asha2@foyertech.com",
        )
        author3 = FoyertechBlogAuthor.objects.create(
            name="---",
            email="asha3@foyertech.com",
        )
        self.assertEqual(author1.slug, "asha-rao")
        self.assertEqual(author2.slug, "asha-rao-2")
        self.assertEqual(author1.role, "contributor")
        self.assertTrue(author3.slug)

        # Direct assign_unique_slug collision + max_length check
        long_slug = assign_unique_slug(
            FoyertechBlogPost,
            "a" * 80,
            max_length=20,
        )
        self.assertLessEqual(len(long_slug), 20)

    def test_post_metrics_auto_calc_and_custom_read_time_override(self):
        words_410 = "<p>" + " ".join(["automation"] * 410) + "</p>"
        post_auto = FoyertechBlogPost.objects.create(
            title="Enterprise Automation Guide",
            content_html=words_410,
        )
        self.assertEqual(post_auto.slug, "enterprise-automation-guide")
        self.assertEqual(post_auto.word_count, 410)
        self.assertEqual(post_auto.read_time, "2 min read")
        self.assertEqual(post_auto.status, "draft")
        self.assertIsNone(post_auto.published_at)
        self.assertEqual(post_auto.related_services, [])
        self.assertEqual(post_auto.related_products, [])
        self.assertEqual(post_auto.faq_items, [])
        self.assertEqual(post_auto.cta, {})

        post_custom = FoyertechBlogPost.objects.create(
            title="Enterprise Automation Guide",
            content_html=words_410,
            read_time="8 min read",
        )
        self.assertEqual(post_custom.slug, "enterprise-automation-guide-2")
        self.assertEqual(post_custom.word_count, 410)
        self.assertEqual(post_custom.read_time, "8 min read")

    def test_post_published_at_auto_fill_and_preserve(self):
        draft_post = FoyertechBlogPost.objects.create(title="Draft Post")
        self.assertIsNone(draft_post.published_at)

        draft_post.status = "published"
        draft_post.save()
        self.assertIsNotNone(draft_post.published_at)

        explicit_dt = timezone.now() - timezone.timedelta(days=5)
        explicit_post = FoyertechBlogPost.objects.create(
            title="Backdated Post",
            status="published",
            published_at=explicit_dt,
        )
        self.assertEqual(explicit_post.published_at, explicit_dt)

    def test_category_and_author_protect_on_delete_when_in_use(self):
        media = FoyertechMedia.objects.create(
            alt="Avatar",
            filename="avatar.png",
            r2_key="foyertech/media/avatar.png",
            url="https://cdn.example.com/foyertech/media/avatar.png",
            mime_type="image/png",
            filesize=1024,
        )
        category = FoyertechBlogCategory.objects.create(name="Engineering")
        author = FoyertechBlogAuthor.objects.create(
            name="Karthik",
            email="karthik@foyertech.com",
            avatar=media,
        )
        tag = FoyertechBlogTag.objects.create(name="Django")
        post = FoyertechBlogPost.objects.create(
            title="Protected Post",
            category=category,
            author=author,
            featured_image=media,
        )
        post.tags.add(tag)

        with self.assertRaises(ProtectedError):
            category.delete()
        with self.assertRaises(ProtectedError):
            author.delete()

        # Deleting media sets SET_NULL FKs to None cleanly
        media.delete()
        author.refresh_from_db()
        post.refresh_from_db()
        self.assertIsNone(author.avatar)
        self.assertIsNone(post.featured_image)

    def test_blog_models_registered_in_admin_and_db_tables(self):
        self.assertEqual(FoyertechBlogCategory._meta.db_table, "foyertech_cms_blog_category")
        self.assertEqual(FoyertechBlogTag._meta.db_table, "foyertech_cms_blog_tag")
        self.assertEqual(FoyertechBlogAuthor._meta.db_table, "foyertech_cms_blog_author")
        self.assertEqual(FoyertechBlogPost._meta.db_table, "foyertech_cms_blog_post")

        for model_cls in (
            FoyertechBlogCategory,
            FoyertechBlogTag,
            FoyertechBlogAuthor,
            FoyertechBlogPost,
        ):
            self.assertIn(model_cls, admin.site._registry)
