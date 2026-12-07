from django.test import TestCase

from foyertech_cms.constants import (
    EMAIL_PURPOSES,
    INDUSTRY_SLUGS,
    INDUSTRY_TITLES,
    MAX_UPLOAD_BYTES,
    PAGE_SLUGS,
    PAGE_TITLES,
    SERVICE_SLUGS,
    SERVICE_TITLES,
)
from foyertech_cms.models import (
    FoyertechEmailConfig,
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)


class FoyertechModelsTest(TestCase):
    def test_slug_constants_match_spec(self):
        self.assertEqual(
            PAGE_SLUGS,
            (
                "home-page",
                "about-page",
                "careers-page",
                "services-page",
                "industries-page",
                "pegatto-page",
                "qintra-page",
                "contact-page",
                "site-settings",
            ),
        )
        self.assertEqual(
            SERVICE_SLUGS,
            (
                "ai-automation",
                "custom-software-development",
                "software-testing",
                "saas-product-engineering",
                "data-analytics",
                "it-consulting",
            ),
        )
        self.assertEqual(
            INDUSTRY_SLUGS,
            (
                "education",
                "manufacturing",
                "retail",
                "real-estate",
                "hr-workforce",
                "it-technology",
            ),
        )
        self.assertEqual(set(PAGE_TITLES.keys()), set(PAGE_SLUGS))
        self.assertEqual(set(SERVICE_TITLES.keys()), set(SERVICE_SLUGS))
        self.assertEqual(set(INDUSTRY_TITLES.keys()), set(INDUSTRY_SLUGS))
        self.assertEqual(MAX_UPLOAD_BYTES, 50 * 1024 * 1024)
        self.assertEqual(
            EMAIL_PURPOSES,
            ("default", "notifications", "newsletters", "careers", "other"),
        )

    def test_table_names_are_prefixed(self):
        self.assertEqual(FoyertechMedia._meta.db_table, "foyertech_cms_media")
        self.assertEqual(FoyertechPage._meta.db_table, "foyertech_cms_page")
        self.assertEqual(FoyertechService._meta.db_table, "foyertech_cms_service")
        self.assertEqual(FoyertechIndustry._meta.db_table, "foyertech_cms_industry")
        self.assertEqual(FoyertechEmailConfig._meta.db_table, "foyertech_cms_email_config")

    def test_single_default_email_config_enforced_on_save(self):
        first = FoyertechEmailConfig.objects.create(
            name="Primary",
            host="smtp.a.com",
            port=587,
            user="a@a.com",
            from_email="a@a.com",
            is_default=True,
        )
        second = FoyertechEmailConfig.objects.create(
            name="Secondary",
            host="smtp.b.com",
            port=587,
            user="b@b.com",
            from_email="b@b.com",
            is_default=True,
        )
        third = FoyertechEmailConfig.objects.create(
            name="NonDefault",
            host="smtp.c.com",
            port=587,
            user="c@c.com",
            from_email="c@c.com",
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
