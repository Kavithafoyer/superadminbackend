import os
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIRequestFactory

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
    FoyertechEmailSettings,
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)
from foyertech_cms.permissions import (
    FoyertechCmsAdminPermission,
    FoyertechCmsPublicApiKeyPermission,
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
                "privacy-policy-page",
                "terms-of-service-page",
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


class FoyertechPermissionsTest(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.admin_permission = FoyertechCmsAdminPermission()
        self.public_permission = FoyertechCmsPublicApiKeyPermission()

    def test_admin_permission_allows_authenticated_non_partner(self):
        request = self.factory.get("/")
        request.user = SimpleNamespace(is_authenticated=True, Partner_Id=None)
        self.assertTrue(self.admin_permission.has_permission(request, None))

        request_no_partner_attr = self.factory.get("/")
        request_no_partner_attr.user = SimpleNamespace(is_authenticated=True)
        self.assertTrue(self.admin_permission.has_permission(request_no_partner_attr, None))

    def test_admin_permission_rejects_anonymous_and_partner(self):
        anon_request = self.factory.get("/")
        anon_request.user = AnonymousUser()
        self.assertFalse(self.admin_permission.has_permission(anon_request, None))

        none_user_request = self.factory.get("/")
        none_user_request.user = None
        self.assertFalse(self.admin_permission.has_permission(none_user_request, None))

        partner_request = self.factory.get("/")
        partner_request.user = SimpleNamespace(is_authenticated=True, Partner_Id=object())
        self.assertFalse(self.admin_permission.has_permission(partner_request, None))

    def test_public_key_matches_or_rejects(self):
        with patch.dict(os.environ, {"FOYERTECH_CMS_API_KEY": "  secret-key-123  "}, clear=False):
            valid_request = self.factory.get("/", HTTP_X_FOYERTECH_CMS_KEY="secret-key-123")
            self.assertTrue(self.public_permission.has_permission(valid_request, None))

            wrong_request = self.factory.get("/", HTTP_X_FOYERTECH_CMS_KEY="wrong-key")
            self.assertFalse(self.public_permission.has_permission(wrong_request, None))

            missing_request = self.factory.get("/")
            self.assertFalse(self.public_permission.has_permission(missing_request, None))

    @override_settings(DEBUG=False)
    def test_public_key_fails_closed_in_production_when_unset(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FOYERTECH_CMS_API_KEY", None)
            request = self.factory.get("/")
            self.assertFalse(self.public_permission.has_permission(request, None))

        with patch.dict(os.environ, {"FOYERTECH_CMS_API_KEY": "   "}, clear=False):
            request = self.factory.get("/", HTTP_X_FOYERTECH_CMS_KEY="anything")
            self.assertFalse(self.public_permission.has_permission(request, None))

    @override_settings(DEBUG=True)
    def test_public_key_allows_local_debug_when_unset(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FOYERTECH_CMS_API_KEY", None)
            request = self.factory.get("/")
            with self.assertLogs("foyertech_cms.permissions", level="WARNING") as logs:
                self.assertTrue(self.public_permission.has_permission(request, None))
            self.assertTrue(any("FOYERTECH_CMS_API_KEY" in msg for msg in logs.output))


class FoyertechEmailSettingsModelTest(TestCase):
    def test_table_name_and_get_solo_defaults(self):
        self.assertEqual(
            FoyertechEmailSettings._meta.db_table,
            "foyertech_cms_email_settings",
        )
        solo = FoyertechEmailSettings.get_solo()
        self.assertEqual(solo.pk, 1)
        self.assertTrue(solo.enabled)
        self.assertTrue(solo.notify_contact)
        self.assertTrue(solo.send_visitor_confirmation)
        self.assertEqual(
            solo.recipient_emails,
            ["info@foyertech.com", "karthik@foyertech.com"],
        )

    def test_saving_second_instance_overwrites_pk_1(self):
        first = FoyertechEmailSettings.get_solo()
        self.assertEqual(first.pk, 1)

        second = FoyertechEmailSettings(
            enabled=False,
            notify_contact=False,
            send_visitor_confirmation=False,
            recipient_emails=["ops@foyertech.com"],
        )
        second.save()

        self.assertEqual(second.pk, 1)
        self.assertEqual(FoyertechEmailSettings.objects.count(), 1)
        refreshed = FoyertechEmailSettings.get_solo()
        self.assertFalse(refreshed.enabled)
        self.assertFalse(refreshed.notify_contact)
        self.assertFalse(refreshed.send_visitor_confirmation)
        self.assertEqual(refreshed.recipient_emails, ["ops@foyertech.com"])
