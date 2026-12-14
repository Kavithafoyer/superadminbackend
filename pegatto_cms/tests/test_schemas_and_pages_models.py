from django.db import IntegrityError
from django.test import TestCase

from pegatto_cms.constants import (
    PAGE_SLUG_CHOICES,
    PAGE_TITLES,
    PRODUCT_PAGE_META,
    PRODUCT_PAGE_SLUG_CHOICES,
)
from pegatto_cms.models import PegattoPage, PegattoProductPage


class PegattoStaticPageModelTests(TestCase):
    def test_page_and_product_constants_match_spec(self):
        self.assertEqual(
            list(PAGE_TITLES.keys()),
            [
                "home-page",
                "about-page",
                "products-page",
                "partners-page",
                "contact-page",
                "site-settings",
            ],
        )
        self.assertEqual([slug for slug, _ in PAGE_SLUG_CHOICES], list(PAGE_TITLES.keys()))
        self.assertEqual(
            [slug for slug, _ in PRODUCT_PAGE_SLUG_CHOICES],
            ["education", "it", "retail", "real-estate", "people"],
        )
        self.assertEqual([item["order"] for item in PRODUCT_PAGE_META], [1, 2, 3, 4, 5])

    def test_page_slug_is_unique_and_defaults_content_dict(self):
        page = PegattoPage.objects.create(slug="home-page", title="Home Page")
        self.assertEqual(page.content, {})
        self.assertEqual(str(page), "Home Page (home-page)")

        with self.assertRaises(IntegrityError):
            PegattoPage.objects.create(slug="home-page", title="Duplicate")

    def test_product_page_ordering_and_uniqueness(self):
        PegattoProductPage.objects.create(
            slug="people", title="Pegatto People", display_order=5
        )
        PegattoProductPage.objects.create(
            slug="education", title="Pegatto Education", display_order=1
        )
        slugs = list(PegattoProductPage.objects.values_list("slug", flat=True))
        self.assertEqual(slugs, ["education", "people"])

        with self.assertRaises(IntegrityError):
            PegattoProductPage.objects.create(
                slug="education", title="Dup", display_order=2
            )
