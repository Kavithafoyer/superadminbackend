import re
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.db import OperationalError
from django.test import TestCase

from foyertech_cms.blog_serializers import FoyertechBlogPostSerializer
from foyertech_cms.constants import PRODUCT_LINK_SLUGS, SERVICE_SLUGS
from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogCategory,
    FoyertechBlogPost,
    FoyertechBlogTag,
    FoyertechMedia,
)
from pegatto_cms.models import PegattoAuthor, PegattoMedia


class SeedFoyertechBlogCommandTests(TestCase):
    def test_dry_run_writes_zero_rows(self):
        out = StringIO()
        call_command("seed_foyertech_blog", dry_run=True, stdout=out)

        self.assertEqual(FoyertechBlogCategory.objects.count(), 0)
        self.assertEqual(FoyertechBlogTag.objects.count(), 0)
        self.assertEqual(FoyertechBlogAuthor.objects.count(), 0)
        self.assertEqual(FoyertechBlogPost.objects.count(), 0)
        self.assertIn("dry-run", out.getvalue().lower())

    def test_copies_pegatto_abdul_profile_without_cross_bucket_avatar(self):
        pegatto_avatar = PegattoMedia.objects.create(
            alt="Abdul",
            filename="abdul.png",
            r2_key="pegatto/avatars/abdul.png",
            url="https://cdn.example.com/pegatto/avatars/abdul.png",
            mime_type="image/png",
            filesize=1024,
        )
        PegattoAuthor.objects.create(
            name="Abdul",
            email="Abdul@foyertech.com",
            role="super_admin",
            job_title="Developer",
            avatar=pegatto_avatar,
            bio="Engineering lead building AI and SaaS systems at Foyertech.",
            linkedin="https://www.linkedin.com/in/abdul-foyertech",
        )

        call_command("seed_foyertech_blog", stdout=StringIO())

        author = FoyertechBlogAuthor.objects.get(email="abdul@foyertech.com")
        self.assertEqual(author.name, "Abdul")
        self.assertEqual(author.role, "super_admin")
        self.assertEqual(author.job_title, "Developer")
        self.assertEqual(
            author.bio,
            "Engineering lead building AI and SaaS systems at Foyertech.",
        )
        self.assertEqual(
            author.linkedin,
            "https://www.linkedin.com/in/abdul-foyertech",
        )
        self.assertEqual(author.credentials, "")
        self.assertIsNone(author.avatar)

    def test_fallback_abdul_when_pegatto_author_missing_or_table_unavailable(self):
        call_command("seed_foyertech_blog", stdout=StringIO())
        author = FoyertechBlogAuthor.objects.get(email="abdul@foyertech.com")
        self.assertEqual(author.name, "Abdul")
        self.assertEqual(author.role, "super_admin")
        self.assertEqual(author.job_title, "Developer")
        self.assertEqual(author.credentials, "")
        self.assertEqual(author.bio, "")
        self.assertEqual(author.linkedin, "")
        self.assertIsNone(author.avatar)

        FoyertechBlogPost.objects.all().delete()
        FoyertechBlogAuthor.objects.all().delete()

        with patch(
            "foyertech_cms.management.commands._seed_data_blog.apps.get_model",
            side_effect=LookupError("pegatto_cms not installed"),
        ):
            call_command("seed_foyertech_blog", stdout=StringIO())
        self.assertTrue(
            FoyertechBlogAuthor.objects.filter(email="abdul@foyertech.com").exists()
        )

        FoyertechBlogPost.objects.all().delete()
        FoyertechBlogAuthor.objects.all().delete()

        with patch(
            "foyertech_cms.management.commands._seed_data_blog.apps.get_model",
            side_effect=OperationalError("no such table: pegatto_cms_author"),
        ):
            call_command("seed_foyertech_blog", stdout=StringIO())
        self.assertTrue(
            FoyertechBlogAuthor.objects.filter(email="abdul@foyertech.com").exists()
        )

    def test_seeds_categories_plain_tags_and_two_seo_articles(self):
        call_command("seed_foyertech_blog", stdout=StringIO())

        expected_categories = [
            ("ai-automation", "AI & Automation", 1),
            ("software-engineering", "Software Engineering", 2),
            ("products-platforms", "Products & Platforms", 3),
            ("qa-testing", "QA & Testing", 4),
        ]
        self.assertEqual(FoyertechBlogCategory.objects.count(), 4)
        for slug, name, order in expected_categories:
            cat = FoyertechBlogCategory.objects.get(slug=slug)
            self.assertEqual(cat.name, name)
            self.assertEqual(cat.display_order, order)
            self.assertTrue(cat.description)

        expected_tags = {
            "AI Automation",
            "Custom Software",
            "SaaS Architecture",
            "Pegatto CRM",
            "Qintra QA",
            "Workflow Automation",
            "Software Testing",
        }
        self.assertEqual(FoyertechBlogTag.objects.count(), 7)
        actual_tags = set(FoyertechBlogTag.objects.values_list("name", flat=True))
        self.assertEqual(actual_tags, expected_tags)
        for tag_name in actual_tags:
            self.assertFalse(tag_name.startswith("#"))

        self.assertEqual(FoyertechBlogAuthor.objects.count(), 1)
        self.assertEqual(FoyertechBlogPost.objects.count(), 2)

        post1 = FoyertechBlogPost.objects.get(
            slug="custom-ai-automation-operational-bottlenecks"
        )
        post2 = FoyertechBlogPost.objects.get(
            slug="disconnected-software-modular-platform-guide"
        )

        self.assertTrue(post1.featured)
        self.assertFalse(post2.featured)
        self.assertEqual(post1.category.slug, "ai-automation")
        self.assertEqual(post2.category.slug, "products-platforms")
        self.assertEqual(post1.related_services, ["ai-automation", "custom-software-development"])
        self.assertEqual(post1.related_products, [])
        self.assertEqual(post2.related_services, ["saas-product-engineering", "software-testing"])
        self.assertEqual(post2.related_products, ["pegatto-crm", "qintra"])

        self.assertEqual(
            set(post1.tags.values_list("name", flat=True)),
            {"AI Automation", "Workflow Automation", "Custom Software"},
        )
        self.assertEqual(
            set(post2.tags.values_list("name", flat=True)),
            {"SaaS Architecture", "Pegatto CRM", "Qintra QA", "Software Testing"},
        )

        self.assertIn('href="/services/ai-automation"', post1.content_html)
        self.assertIn('href="/services/custom-software-development"', post1.content_html)
        self.assertIn('href="/products/pegatto-crm"', post2.content_html)
        self.assertIn('href="/products/qintra"', post2.content_html)
        self.assertIn('href="/services/saas-product-engineering"', post2.content_html)
        self.assertIn('href="/services/software-testing"', post2.content_html)

        for post in (post1, post2):
            self.assertEqual(post.status, "published")
            self.assertIsNotNone(post.published_at)
            self.assertEqual(post.author.email, "abdul@foyertech.com")
            self.assertIsNone(post.featured_image)
            self.assertIsNone(post.meta_image)
            self.assertGreaterEqual(post.word_count, 1250)
            self.assertLessEqual(len(post.meta_title), 60)
            self.assertGreaterEqual(len(post.meta_description), 140)
            self.assertLessEqual(len(post.meta_description), 160)
            self.assertEqual(len(post.faq_items), 3)
            self.assertEqual(post.cta.get("buttonHref"), "/contact-us")
            self.assertIsNone(re.search(r"<h1\b", post.content_html, re.IGNORECASE))
            self.assertIn("<table", post.content_html.lower())
            for svc in post.related_services:
                self.assertIn(svc, SERVICE_SLUGS)
            for prod in post.related_products:
                self.assertIn(prod, PRODUCT_LINK_SLUGS)

            serializer = FoyertechBlogPostSerializer(
                instance=post,
                data={
                    "title": post.title,
                    "subtitle": post.subtitle,
                    "slug": post.slug,
                    "excerpt": post.excerpt,
                    "content_html": post.content_html,
                    "category": post.category_id,
                    "author": post.author_id,
                    "tags": list(post.tags.values_list("id", flat=True)),
                    "related_services": post.related_services,
                    "related_products": post.related_products,
                    "faq_items": post.faq_items,
                    "cta": post.cta,
                    "status": post.status,
                    "published_at": post.published_at,
                    "featured": post.featured,
                    "primary_keyword": post.primary_keyword,
                    "secondary_keywords": post.secondary_keywords,
                    "meta_title": post.meta_title,
                    "meta_description": post.meta_description,
                },
            )
            self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_idempotency_preserves_edits_and_overwrite_restores_canonical_data(self):
        call_command("seed_foyertech_blog", stdout=StringIO())

        media = FoyertechMedia.objects.create(
            alt="Post Hero",
            filename="hero.webp",
            r2_key="foyertech/blog/hero.webp",
            url="https://cdn.example.com/foyertech/blog/hero.webp",
            mime_type="image/webp",
            filesize=4096,
        )
        post1 = FoyertechBlogPost.objects.get(
            slug="custom-ai-automation-operational-bottlenecks"
        )
        canonical_title = post1.title
        canonical_excerpt = post1.excerpt
        post1.title = "Custom Edited Blog Title"
        post1.excerpt = "Custom edited excerpt"
        post1.featured_image = media
        post1.tags.clear()
        post1.save()

        # Re-run without --overwrite: 0 created, 0 updated, preserves manual edits
        second_out = StringIO()
        call_command("seed_foyertech_blog", stdout=second_out)

        post1.refresh_from_db()
        self.assertEqual(post1.title, "Custom Edited Blog Title")
        self.assertEqual(post1.excerpt, "Custom edited excerpt")
        self.assertEqual(post1.featured_image_id, media.id)
        self.assertEqual(post1.tags.count(), 0)
        self.assertEqual(FoyertechBlogCategory.objects.count(), 4)
        self.assertEqual(FoyertechBlogTag.objects.count(), 7)
        self.assertEqual(FoyertechBlogAuthor.objects.count(), 1)
        self.assertEqual(FoyertechBlogPost.objects.count(), 2)
        self.assertIn("+0/~0", second_out.getvalue())

        # Re-run with --overwrite: restores canonical content & tags, preserves uploaded media
        overwrite_out = StringIO()
        call_command("seed_foyertech_blog", overwrite=True, stdout=overwrite_out)

        post1.refresh_from_db()
        self.assertEqual(post1.title, canonical_title)
        self.assertEqual(post1.excerpt, canonical_excerpt)
        self.assertEqual(post1.featured_image_id, media.id)
        self.assertEqual(
            set(post1.tags.values_list("name", flat=True)),
            {"AI Automation", "Workflow Automation", "Custom Software"},
        )
