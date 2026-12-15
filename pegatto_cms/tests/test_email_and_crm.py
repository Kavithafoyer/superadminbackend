import os
import smtplib
from unittest.mock import MagicMock, patch

import requests
from django.test import SimpleTestCase, TestCase, override_settings

from pegatto_cms.models import PegattoEmailConfig, PegattoEmailSettings
from pegatto_cms.services.crm_sync import (
    DEFAULT_CRM_API_URL,
    build_crm_lead_payload,
    extract_lead_id,
    normalize_product_key,
    send_lead_to_crm,
    to_iso_country_code,
)
from pegatto_cms.services.crypto import encrypt_secret
from pegatto_cms.services.email_service import (
    CHANNEL_FIELD_MAP,
    render_action_button,
    render_email_shell,
    render_key_value_card,
    send_notification_email,
    send_partner_confirmation_email,
    send_visitor_confirmation_email,
    verify_and_send_test_email,
)


class EmailRenderHelpersTest(SimpleTestCase):
    def test_render_email_shell_badges_and_escaping(self):
        blue_html = render_email_shell(
            '<script>alert("x")</script>',
            "CONTACT & LEAD",
            "blue",
            "<p>Body</p>",
        )
        self.assertIn("PEGATTO", blue_html)
        self.assertIn("NOTIFICATIONS", blue_html)
        self.assertIn("#0b101e", blue_html)
        self.assertIn("#0e274a", blue_html)
        self.assertIn("#38bdf8", blue_html)
        self.assertIn("#158bff", blue_html)
        self.assertNotIn("<script>", blue_html)
        self.assertIn("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;", blue_html)
        self.assertIn("CONTACT &amp; LEAD", blue_html)
        self.assertIn("Pegatto. All rights reserved.", blue_html)

        green_html = render_email_shell("Sub", "NEWSLETTER", "green", "<p>Hi</p>")
        self.assertIn("#064e3b", green_html)
        self.assertIn("#10b981", green_html)

        red_html = render_email_shell("Hot", "HOT DEMO REQUEST", "red", "<p>Hi</p>")
        self.assertIn("#450a0a", red_html)
        self.assertIn("#ef4444", red_html)

    def test_render_key_value_card_and_action_buttons(self):
        card = render_key_value_card(
            [{"label": 'Field <1> & "A"', "valueHtml": "<strong>Value</strong>"}]
        )
        self.assertIn("Field &lt;1&gt; &amp; &quot;A&quot;", card)
        self.assertIn("<strong>Value</strong>", card)

        mailto_btn = render_action_button("Reply", "mailto:user@example.com", "primary")
        self.assertIn('href="mailto:user@example.com"', mailto_btn)
        self.assertNotIn("target=", mailto_btn)
        self.assertNotIn("rel=", mailto_btn)

        web_btn = render_action_button(
            'View "CRM" & More',
            'https://pegatto.in/leads?a=1&b=2"',
            "secondary",
        )
        self.assertIn('target="_blank"', web_btn)
        self.assertIn('rel="noopener noreferrer"', web_btn)
        self.assertIn("View &quot;CRM&quot; &amp; More", web_btn)
        self.assertIn("https://pegatto.in/leads?a=1&amp;b=2&quot;", web_btn)


class EmailServiceTest(TestCase):
    def setUp(self):
        super().setUp()
        self.env_patcher = patch.dict(
            os.environ,
            {
                "PEGATTO_EMAIL_ENCRYPTION_KEY": "pegatto-test-smtp-encryption-key-64",
                "PEGATTO_SUPERADMIN_UI_URL": "",
                "PEGATTO_SITE_URL": "",
            },
            clear=False,
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

        self.settings_obj = PegattoEmailSettings.get_solo()
        self.settings_obj.enabled = True
        self.settings_obj.recipient_emails = ["admin@pegatto.in", "ops@pegatto.in"]
        self.settings_obj.notify_contact = True
        self.settings_obj.notify_product_enquiry = True
        self.settings_obj.notify_assessment_submission = True
        self.settings_obj.notify_assessment_demo = True
        self.settings_obj.notify_newsletter = False
        self.settings_obj.notify_comments = True
        self.settings_obj.save()

        self.encrypted_pw = encrypt_secret("smtp-secret-pass")
        self.smtp_config = PegattoEmailConfig.objects.create(
            name="Primary SMTP",
            purpose="default",
            is_active=True,
            is_default=True,
            host="smtp.pegatto.test",
            port=587,
            secure=False,
            user="mailer@pegatto.in",
            password_encrypted=self.encrypted_pw,
            from_name="Pegatto Notifications",
            from_email="notifications@pegatto.in",
            reply_to="support@pegatto.in",
        )

    def _mock_smtp(self):
        mock_server = MagicMock()
        mock_server.__enter__.return_value = mock_server
        return mock_server

    def test_channel_field_map_matches_spec(self):
        self.assertEqual(
            CHANNEL_FIELD_MAP,
            {
                "contact": "notify_contact",
                "product_enquiry": "notify_product_enquiry",
                "assessment": "notify_assessment_submission",
                "assessment_demo": "notify_assessment_demo",
                "newsletter": "notify_newsletter",
                "comment": "notify_comments",
                "partner_registration": "notify_contact",
            },
        )

    def test_master_channel_and_recipient_gating(self):
        mock_server = self._mock_smtp()
        with patch("pegatto_cms.services.email_service.smtplib.SMTP", return_value=mock_server):
            # Master toggle disabled
            self.settings_obj.enabled = False
            self.settings_obj.save()
            res = send_notification_email(
                "contact",
                {"name": "Sarah", "email": "sarah@test.com", "company": "Acme"},
            )
            self.assertEqual(res["success"], True)
            self.assertEqual(res["skipped"], True)
            self.assertIn("master", res["reason"].lower())
            self.assertIsNone(res["error"])
            mock_server.send_message.assert_not_called()

            # Channel toggle disabled (newsletter defaults to False)
            self.settings_obj.enabled = True
            self.settings_obj.save()
            res = send_notification_email(
                "newsletter",
                {"email": "reader@blog.com", "source": "blog_cta"},
            )
            self.assertEqual(res["success"], True)
            self.assertEqual(res["skipped"], True)
            self.assertIn("channel", res["reason"].lower())
            mock_server.send_message.assert_not_called()

            # partner_registration shares notify_contact
            self.settings_obj.notify_contact = False
            self.settings_obj.save()
            res = send_notification_email(
                "partner_registration",
                {
                    "name": "Vikram",
                    "email": "vikram@agency.in",
                    "phone": "9876543210",
                    "partner_type": "IT Agency",
                },
            )
            self.assertEqual(res["success"], True)
            self.assertEqual(res["skipped"], True)
            mock_server.send_message.assert_not_called()

            # Empty recipients skips
            self.settings_obj.notify_contact = True
            self.settings_obj.recipient_emails = ["  ", ""]
            self.settings_obj.save()
            res = send_notification_email(
                "contact",
                {"name": "Bob", "email": "bob@test.com", "company": "Corp"},
            )
            self.assertEqual(res["success"], True)
            self.assertEqual(res["skipped"], True)
            self.assertIn("recipient", res["reason"].lower())
            mock_server.send_message.assert_not_called()

    def test_all_seven_templates_and_html_escaping(self):
        self.settings_obj.notify_newsletter = True
        self.settings_obj.save()

        cases = [
            (
                "contact",
                {
                    "name": '<script>alert("xss")</script>',
                    "email": "lead@school.edu",
                    "phone": "9876543210",
                    "countryCode": "+91",
                    "company": "Apex & Co <High>",
                    "teamSize": "50-200",
                    "topic": "Demo",
                    "product": "education",
                    "pageUrl": "/contact",
                    "message": "Need help <img src=x onerror=alert(1)>",
                },
                "[New Lead] Contact Form Inquiry - Apex & Co <High> (<script>alert(\"xss\")</script>)",
                "CONTACT LEAD",
                "https://admin.pegatto.in/leads",
                ["&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;", "Apex &amp; Co &lt;High&gt;", "Pegatto Education"],
            ),
            (
                "product_enquiry",
                {
                    "name": "Alice",
                    "email": "alice@retail.in",
                    "phone": "1122334455",
                    "country_code": "+44",
                    "company": "RetailHub",
                    "product": "retail",
                    "message": "POS sync",
                },
                "[Product Enquiry] Pegatto Retail - RetailHub (Alice)",
                "PRODUCT ENQUIRY",
                "https://admin.pegatto.in/leads",
                ["Target Product", "Pegatto Retail", "+44 1122334455"],
            ),
            (
                "assessment",
                {
                    "name": "Dean Evans",
                    "email": "dean@academy.edu",
                    "phone": "5566778899",
                    "countryCode": "+91",
                    "companyName": "City Academy",
                    "productKey": "education",
                    "score": 7,
                    "maxScore": 10,
                    "band": "PARTLY CONNECTED",
                    "gapFindings": [{"questionText": "Fees", "diagnosis": "Manual sync"}],
                    "strengths": ["Central DB"],
                },
                "[Assessment Lead] Pegatto Education (7/10 - PARTLY CONNECTED) - City Academy",
                "ASSESSMENT LEAD",
                "https://admin.pegatto.in/website-cms/pegatto/assessments",
                ["7/10", "PARTLY CONNECTED", "Manual sync", "Central DB"],
            ),
            (
                "assessment_demo",
                {
                    "name": "Principal Davis",
                    "email": "davis@school.edu",
                    "phone": "9988776655",
                    "countryCode": "+91",
                    "companyName": "Greenwood High",
                    "productKey": "it",
                    "score": 3,
                    "maxScore": 10,
                    "band": "MOSTLY MANUAL",
                    "gapFindings": [{"question": "Tickets", "diagnosis": "Email threads"}],
                },
                "🔥 [Hot Demo Request] Assessment Follow-up - Greenwood High (Principal Davis)",
                "HOT DEMO REQUEST",
                "https://admin.pegatto.in/website-cms/pegatto/assessments",
                ["URGENT", "#450a0a", "#ef4444", "3/10", "Email threads"],
            ),
            (
                "newsletter",
                {
                    "email": "sub@enterprise.com",
                    "name": "Jane Doe",
                    "source": "blog_cta",
                },
                "[New Subscriber] Newsletter Signup - sub@enterprise.com",
                "NEWSLETTER",
                "https://admin.pegatto.in/website-cms/pegatto/newsletter",
                ["Audience Growth", "#064e3b", "Jane Doe", "blog_cta"],
            ),
            (
                "comment",
                {
                    "authorName": "Tech Reader",
                    "authorEmail": "reader@tech.io",
                    "postTitle": "Modern ERP 2026",
                    "postSlug": "modern-erp-2026",
                    "content": "Great post!",
                },
                '[New Comment] On Post: "Modern ERP 2026" by Tech Reader',
                "BLOG COMMENT",
                "https://admin.pegatto.in/website-cms/pegatto/comments",
                ["modern-erp-2026", "Great post!", "Moderate in CMS"],
            ),
            (
                "partner_registration",
                {
                    "name": "Vikram Mehta",
                    "email": "vikram@cloud.in",
                    "phone": "9876543210",
                    "countryCode": "+91",
                    "company": "CloudScale",
                    "partnerType": "IT Agency",
                    "pageUrl": "/partners/register",
                },
                "[Partner Registration] CloudScale (Vikram Mehta) - IT Agency",
                "PARTNER LEAD",
                "https://admin.pegatto.in/leads",
                ["Partner Type", "IT Agency", "CloudScale"],
            ),
        ]

        with patch.dict(
            os.environ,
            {
                "PEGATTO_SUPERADMIN_UI_URL": "https://admin.pegatto.in/",
                "PEGATTO_SITE_URL": "https://pegatto.in",
            },
            clear=False,
        ):
            for event_type, payload, expected_subject, expected_badge, expected_cta, snippets in cases:
                with self.subTest(event_type=event_type):
                    mock_server = self._mock_smtp()
                    with patch(
                        "pegatto_cms.services.email_service.smtplib.SMTP",
                        return_value=mock_server,
                    ) as smtp_cls, patch("django.core.mail.send_mail") as django_send_mail:
                        res = send_notification_email(event_type, payload)

                    self.assertEqual(
                        res,
                        {"success": True, "skipped": False, "reason": None, "error": None},
                    )
                    django_send_mail.assert_not_called()
                    smtp_cls.assert_called_once_with("smtp.pegatto.test", 587, timeout=10)
                    mock_server.starttls.assert_called_once()
                    mock_server.login.assert_called_once_with("mailer@pegatto.in", "smtp-secret-pass")

                    sent_msg = mock_server.send_message.call_args.args[0]
                    self.assertEqual(sent_msg["Subject"], expected_subject)
                    self.assertEqual(sent_msg["To"], "admin@pegatto.in, ops@pegatto.in")
                    self.assertEqual(sent_msg["Reply-To"], "support@pegatto.in")
                    html_body = sent_msg.get_content()
                    self.assertNotIn("<script>", html_body)
                    self.assertIn(expected_badge, html_body)
                    self.assertIn(expected_cta, html_body)
                    for snippet in snippets:
                        self.assertIn(snippet, html_body)

    def test_admin_cta_url_falls_back_to_site_url_and_default_and_handles_edge_subjects(self):
        self.settings_obj.recipient_emails = [{"email": "dict-admin@pegatto.in"}]
        self.settings_obj.save()

        mock_server = self._mock_smtp()
        with patch.dict(
            os.environ,
            {"PEGATTO_SUPERADMIN_UI_URL": "", "PEGATTO_SITE_URL": "https://staging.pegatto.in/"},
            clear=False,
        ), patch("pegatto_cms.services.email_service.smtplib.SMTP", return_value=mock_server):
            res = send_notification_email(
                "assessment_demo",
                {
                    "name": "",
                    "email": "founder@stealth.io",
                    "companyName": "Stealth AI",
                    "productKey": "it",
                    "score": 5,
                    "band": "PARTLY CONNECTED",
                },
            )
        self.assertTrue(res["success"])
        sent_msg = mock_server.send_message.call_args.args[0]
        self.assertEqual(sent_msg["To"], "dict-admin@pegatto.in")
        self.assertEqual(sent_msg["Subject"], "🔥 [Hot Demo Request] Assessment Follow-up - Stealth AI")
        self.assertNotIn("()", sent_msg["Subject"])
        self.assertIn("Reply to Lead", sent_msg.get_content())
        self.assertIn(
            "https://staging.pegatto.in/website-cms/pegatto/assessments",
            sent_msg.get_content(),
        )

        # Inactive default config is skipped in favor of active SSL config
        self.smtp_config.is_active = False
        self.smtp_config.save()
        PegattoEmailConfig.objects.create(
            name="Backup SSL SMTP",
            is_active=True,
            is_default=False,
            host="ssl.backup.test",
            port=465,
            secure=True,
            user="ssl@pegatto.in",
            password_encrypted=self.encrypted_pw,
            from_email="alerts@pegatto.in",
        )
        mock_ssl = self._mock_smtp()
        with patch(
            "pegatto_cms.services.email_service.smtplib.SMTP_SSL",
            return_value=mock_ssl,
        ) as ssl_cls:
            res_partner = send_notification_email(
                "partner_registration",
                {
                    "name": "Elena",
                    "email": "elena@freelance.org",
                    "partnerType": "Individual Consultant",
                },
            )
        self.assertTrue(res_partner["success"])
        ssl_cls.assert_called_once_with("ssl.backup.test", 465, timeout=10)
        ssl_msg = mock_ssl.send_message.call_args.args[0]
        self.assertEqual(
            ssl_msg["Subject"],
            "[Partner Registration] Elena - Individual Consultant",
        )

        # Unsupported event type does not raise
        bad_evt = send_notification_email("unknown_event", {"email": "a@b.com"})
        self.assertFalse(bad_evt["success"])
        self.assertFalse(bad_evt["skipped"])
        self.assertTrue(bad_evt["error"])

        # WELL CONNECTED and MOSTLY MANUAL assessment band pills
        mock_well = self._mock_smtp()
        with patch("pegatto_cms.services.email_service.smtplib.SMTP_SSL", return_value=mock_well):
            res_well = send_notification_email(
                "assessment",
                {
                    "name": "Alice",
                    "email": "alice@top.com",
                    "companyName": "Top Corp",
                    "productKey": "it",
                    "score": 9,
                    "band": "WELL CONNECTED",
                },
            )
        self.assertTrue(res_well["success"])
        well_html = mock_well.send_message.call_args.args[0].get_content()
        self.assertIn("#dcfce7", well_html)
        self.assertIn("WELL CONNECTED", well_html)

        mock_manual = self._mock_smtp()
        with patch("pegatto_cms.services.email_service.smtplib.SMTP_SSL", return_value=mock_manual):
            res_manual = send_notification_email(
                "assessment",
                {
                    "name": "Bob",
                    "email": "bob@manual.com",
                    "companyName": "Manual Corp",
                    "productKey": "retail",
                    "score": 2,
                    "band": "MOSTLY MANUAL",
                },
            )
        self.assertTrue(res_manual["success"])
        manual_html = mock_manual.send_message.call_args.args[0].get_content()
        self.assertIn("#fee2e2", manual_html)
        self.assertIn("MOSTLY MANUAL", manual_html)

    def test_partner_confirmation_bypasses_email_settings_toggles(self):
        self.settings_obj.enabled = False
        self.settings_obj.notify_contact = False
        self.settings_obj.recipient_emails = []
        self.settings_obj.save()

        mock_server = self._mock_smtp()
        with patch.dict(
            os.environ,
            {
                "PEGATTO_SUPERADMIN_UI_URL": "https://admin.pegatto.in",
                "PEGATTO_SITE_URL": "https://pegatto.in/",
            },
            clear=False,
        ), patch("pegatto_cms.services.email_service.smtplib.SMTP", return_value=mock_server):
            res = send_partner_confirmation_email(
                {
                    "name": "<Vikram> & Partner",
                    "email": "VIKRAM@CLOUDAGENCY.IN",
                    "phone": "9876543210",
                    "countryCode": "+91",
                    "company": "Cloud & Scale",
                    "partnerType": "IT Consulting Agency",
                }
            )

        self.assertEqual(res, {"success": True, "skipped": False, "error": None})
        mock_server.send_message.assert_called_once()
        sent_msg = mock_server.send_message.call_args.args[0]
        self.assertEqual(sent_msg["To"], "vikram@cloudagency.in")
        self.assertEqual(
            sent_msg["Subject"],
            "Thank You for Your Interest: Pegatto Global Implementation Partner Program",
        )
        body = sent_msg.get_content()
        self.assertIn("PARTNER PROGRAM", body)
        self.assertIn("&lt;Vikram&gt; &amp; Partner", body)
        self.assertIn("Cloud &amp; Scale", body)
        self.assertIn("https://pegatto.in/partners", body)

    def test_send_methods_never_raise_when_config_missing_or_smtp_fails(self):
        PegattoEmailConfig.objects.all().delete()
        res1 = send_notification_email(
            "contact",
            {"name": "Sarah", "email": "sarah@test.com", "company": "Acme"},
        )
        self.assertFalse(res1["success"])
        self.assertFalse(res1["skipped"])
        self.assertTrue(res1["error"])

        res2 = send_partner_confirmation_email(
            {"name": "Sarah", "email": "sarah@test.com", "partnerType": "Agency"}
        )
        self.assertFalse(res2["success"])
        self.assertFalse(res2["skipped"])
        self.assertTrue(res2["error"])

        # Re-create config and simulate SMTP error
        PegattoEmailConfig.objects.create(
            name="Failing SMTP",
            is_active=True,
            is_default=True,
            host="smtp.fail.test",
            port=587,
            secure=False,
            user="u",
            password_encrypted=self.encrypted_pw,
            from_email="noreply@pegatto.in",
        )
        with patch(
            "pegatto_cms.services.email_service.smtplib.SMTP",
            side_effect=smtplib.SMTPConnectError(421, b"Service unavailable"),
        ):
            with self.assertLogs("pegatto_cms.services.email_service", level="WARNING"):
                res3 = send_notification_email(
                    "contact",
                    {"name": "Sarah", "email": "sarah@test.com", "company": "Acme"},
                )
            self.assertFalse(res3["success"])
            self.assertIn("Service unavailable", res3["error"])

            with self.assertLogs("pegatto_cms.services.email_service", level="WARNING"):
                res4 = send_partner_confirmation_email(
                    {"name": "Sarah", "email": "sarah@test.com", "partnerType": "Agency"}
                )
            self.assertFalse(res4["success"])
            self.assertIn("Service unavailable", res4["error"])

        # Missing email in partner confirmation never raises
        res_no_email = send_partner_confirmation_email({"name": "No Email", "email": "  "})
        self.assertFalse(res_no_email["success"])
        self.assertFalse(res_no_email["skipped"])
        self.assertTrue(res_no_email["error"])

    def test_visitor_confirmation_email_contact_enquiry_and_assessment_demo(self):
        # Visitor confirmation only checks master switch (enabled), bypassing channel toggles and recipient_emails
        self.settings_obj.enabled = True
        self.settings_obj.notify_contact = False
        self.settings_obj.notify_product_enquiry = False
        self.settings_obj.notify_assessment_demo = False
        self.settings_obj.recipient_emails = []
        self.settings_obj.save()

        with patch.dict(
            os.environ,
            {"PEGATTO_SITE_URL": "https://pegatto.in/"},
            clear=False,
        ):
            # 1. Contact confirmation
            mock_contact_smtp = self._mock_smtp()
            with patch(
                "pegatto_cms.services.email_service.smtplib.SMTP",
                return_value=mock_contact_smtp,
            ), patch("django.core.mail.send_mail") as django_send_mail:
                res_contact = send_visitor_confirmation_email(
                    "contact",
                    {
                        "name": "Asha Rao",
                        "email": "ASHA@School.EDU",
                        "company": "Sunrise Academy",
                        "topic": "Admissions Demo",
                        "message": "Looking for a campus walkthrough.",
                    },
                )
            self.assertEqual(res_contact, {"success": True, "skipped": False, "error": None})
            django_send_mail.assert_not_called()
            contact_msg = mock_contact_smtp.send_message.call_args.args[0]
            self.assertEqual(contact_msg["To"], "asha@school.edu")
            contact_body = contact_msg.get_content()
            self.assertIn("Hi <strong>Asha Rao</strong>", contact_body)
            self.assertIn("Admissions Demo", contact_body)
            self.assertIn("Sunrise Academy", contact_body)
            self.assertIn("Looking for a campus walkthrough.", contact_body)
            self.assertIn("1 business day", contact_body)
            self.assertIn("Visit Pegatto", contact_body)
            self.assertIn("https://pegatto.in", contact_body)
            self.assertIn("Explore Solutions", contact_body)
            self.assertIn("https://pegatto.in/industries", contact_body)

            # 2. Product enquiry confirmation
            mock_enquiry_smtp = self._mock_smtp()
            with patch(
                "pegatto_cms.services.email_service.smtplib.SMTP",
                return_value=mock_enquiry_smtp,
            ):
                res_enquiry = send_visitor_confirmation_email(
                    "product_enquiry",
                    {
                        "name": "Rajesh Sharma",
                        "email": "RAJESH@Retail.IN",
                        "company": "Metro Retail",
                        "teamSize": "50-200",
                        "product": "retail",
                        "message": "Need multi-store POS sync.",
                    },
                )
            self.assertEqual(res_enquiry, {"success": True, "skipped": False, "error": None})
            enquiry_msg = mock_enquiry_smtp.send_message.call_args.args[0]
            self.assertEqual(enquiry_msg["To"], "rajesh@retail.in")
            enquiry_body = enquiry_msg.get_content()
            self.assertIn("Pegatto Retail", enquiry_body)
            self.assertIn("Metro Retail", enquiry_body)
            self.assertIn("50-200", enquiry_body)
            self.assertIn("Need multi-store POS sync.", enquiry_body)
            self.assertIn("Explore Pegatto Retail", enquiry_body)
            self.assertIn("https://pegatto.in/industries/pegatto-retail", enquiry_body)
            self.assertIn("Visit Pegatto", enquiry_body)

            # 3. Assessment demo confirmation
            mock_demo_smtp = self._mock_smtp()
            with patch(
                "pegatto_cms.services.email_service.smtplib.SMTP",
                return_value=mock_demo_smtp,
            ):
                res_demo = send_visitor_confirmation_email(
                    "assessment_demo",
                    {
                        "name": "Principal Davis",
                        "email": "DAVIS@School.EDU",
                        "companyName": "Greenwood High",
                        "productKey": "education",
                        "score": 6,
                        "maxScore": 10,
                        "band": "PARTLY CONNECTED",
                    },
                )
            self.assertEqual(res_demo, {"success": True, "skipped": False, "error": None})
            demo_msg = mock_demo_smtp.send_message.call_args.args[0]
            self.assertEqual(demo_msg["To"], "davis@school.edu")
            demo_body = demo_msg.get_content()
            self.assertIn("Pegatto Education", demo_body)
            self.assertIn("Greenwood High", demo_body)
            self.assertIn("6/10", demo_body)
            self.assertIn("PARTLY CONNECTED", demo_body)
            self.assertIn("product specialist", demo_body.lower())
            self.assertIn("Visit Pegatto", demo_body)
            self.assertIn("https://pegatto.in", demo_body)

    def test_visitor_confirmation_email_gating_validation_escaping_and_fail_safe(self):
        # 1. Unsupported event type
        mock_smtp = self._mock_smtp()
        with patch("pegatto_cms.services.email_service.smtplib.SMTP", return_value=mock_smtp):
            bad_evt = send_visitor_confirmation_email("newsletter", {"email": "a@b.com"})
        self.assertEqual(
            bad_evt,
            {
                "success": False,
                "skipped": False,
                "error": "Unsupported visitor confirmation event type: newsletter",
            },
        )
        mock_smtp.send_message.assert_not_called()

        # 2. Master switch disabled -> skipped
        self.settings_obj.enabled = False
        self.settings_obj.save()
        with patch("pegatto_cms.services.email_service.smtplib.SMTP", return_value=mock_smtp):
            skipped = send_visitor_confirmation_email(
                "contact",
                {"name": "Sarah", "email": "sarah@test.com", "company": "Acme"},
            )
        self.assertEqual(
            skipped,
            {
                "success": True,
                "skipped": True,
                "reason": "Email notifications are disabled globally (master switch).",
                "error": None,
            },
        )
        mock_smtp.send_message.assert_not_called()

        # 3. Missing email -> error
        self.settings_obj.enabled = True
        self.settings_obj.save()
        missing_email = send_visitor_confirmation_email("contact", {"name": "No Email", "email": "   "})
        self.assertEqual(
            missing_email,
            {
                "success": False,
                "skipped": False,
                "error": "Visitor email address is required.",
            },
        )

        # 4. XSS escaping and header sanitization
        mock_xss_smtp = self._mock_smtp()
        with patch("pegatto_cms.services.email_service.smtplib.SMTP", return_value=mock_xss_smtp):
            res_xss = send_visitor_confirmation_email(
                "contact",
                {
                    "name": '<script>alert("xss")</script>',
                    "email": "user@example.com\r\nBcc: evil@attacker.com",
                    "company": "Apex & <Co>",
                    "topic": "Demo\r\nInjected",
                    "message": '<img src=x onerror="alert(1)"> & <script>bad()</script>',
                },
            )
        self.assertTrue(res_xss["success"])
        xss_msg = mock_xss_smtp.send_message.call_args.args[0]
        self.assertNotIn("\r", xss_msg["Subject"])
        self.assertNotIn("\n", xss_msg["Subject"])
        self.assertNotIn("\r", xss_msg["To"])
        self.assertNotIn("\n", xss_msg["To"])
        xss_body = xss_msg.get_content()
        self.assertNotIn("<script>", xss_body)
        self.assertIn("&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;", xss_body)
        self.assertIn("&lt;script&gt;bad()&lt;/script&gt;", xss_body)
        self.assertIn("Apex &amp; &lt;Co&gt;", xss_body)

        # 5. SMTPException fail-safe return + warning log
        with patch(
            "pegatto_cms.services.email_service.smtplib.SMTP",
            side_effect=smtplib.SMTPException("SMTP connection dropped"),
        ):
            with self.assertLogs("pegatto_cms.services.email_service", level="WARNING"):
                res_err = send_visitor_confirmation_email(
                    "contact",
                    {"name": "Sarah", "email": "sarah@test.com", "company": "Acme"},
                )
        self.assertFalse(res_err["success"])
        self.assertFalse(res_err["skipped"])
        self.assertIn("SMTP connection dropped", res_err["error"])

        # 6. Missing active SMTP config -> fail-safe error
        PegattoEmailConfig.objects.all().delete()
        res_no_cfg = send_visitor_confirmation_email(
            "contact",
            {"name": "Sarah", "email": "sarah@test.com", "company": "Acme"},
        )
        self.assertEqual(
            res_no_cfg,
            {
                "success": False,
                "skipped": False,
                "error": "No active PegattoEmailConfig SMTP configuration found.",
            },
        )

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_verify_and_send_test_email_smtp_and_smtp_ssl(self):
        # STARTTLS mode (secure=False)
        mock_smtp = self._mock_smtp()
        with patch(
            "pegatto_cms.services.email_service.smtplib.SMTP",
            return_value=mock_smtp,
        ) as smtp_cls, patch("django.core.mail.send_mail") as django_send_mail:
            res = verify_and_send_test_email(self.smtp_config, "dest@example.com")

        self.assertEqual(res, {"ok": True, "error": None})
        django_send_mail.assert_not_called()
        smtp_cls.assert_called_once_with("smtp.pegatto.test", 587, timeout=10)
        mock_smtp.starttls.assert_called_once()
        mock_smtp.login.assert_called_once_with("mailer@pegatto.in", "smtp-secret-pass")
        mock_smtp.send_message.assert_called_once()

        # SSL mode (secure=True) without user auth
        ssl_config = PegattoEmailConfig(
            name="SSL Relay",
            host="ssl.pegatto.test",
            port=465,
            secure=True,
            user="",
            password_encrypted="",
            from_email="noreply@pegatto.in",
        )
        mock_ssl = self._mock_smtp()
        with patch(
            "pegatto_cms.services.email_service.smtplib.SMTP_SSL",
            return_value=mock_ssl,
        ) as ssl_cls:
            res_ssl = verify_and_send_test_email(ssl_config, "dest@example.com")

        self.assertEqual(res_ssl, {"ok": True, "error": None})
        ssl_cls.assert_called_once_with("ssl.pegatto.test", 465, timeout=10)
        mock_ssl.starttls.assert_not_called()
        mock_ssl.login.assert_not_called()
        mock_ssl.send_message.assert_called_once()

        # Error returns {ok: False, error: ...}
        with patch(
            "pegatto_cms.services.email_service.smtplib.SMTP",
            side_effect=smtplib.SMTPAuthenticationError(535, b"Invalid auth"),
        ):
            res_err = verify_and_send_test_email(self.smtp_config, "dest@example.com")
        self.assertFalse(res_err["ok"])
        self.assertIn("Invalid auth", res_err["error"])


class CrmSyncServiceTest(SimpleTestCase):
    def test_normalize_product_key_and_country_codes(self):
        self.assertEqual(normalize_product_key("education"), "education")
        self.assertEqual(normalize_product_key("IT"), "it")
        self.assertEqual(normalize_product_key("pegatto-retail"), "retail")
        self.assertEqual(normalize_product_key("real-estate"), "real-estate")
        self.assertEqual(normalize_product_key("people"), "people")
        self.assertEqual(normalize_product_key("", interest="IT Consulting"), "it")
        self.assertEqual(normalize_product_key("", topic="Retail POS Demo"), "retail")
        self.assertEqual(normalize_product_key("", topic="Real Estate CRM"), "real-estate")
        self.assertEqual(normalize_product_key("", topic="HR & Payroll"), "people")
        self.assertEqual(normalize_product_key("", topic="General Inquiry"), "education")

        self.assertEqual(to_iso_country_code("+91"), "IN")
        self.assertEqual(to_iso_country_code("+1"), "US")
        self.assertEqual(to_iso_country_code("+44"), "GB")
        self.assertEqual(to_iso_country_code("+971"), "AE")
        self.assertEqual(to_iso_country_code("+65"), "SG")
        self.assertEqual(to_iso_country_code("+61"), "AU")
        self.assertEqual(to_iso_country_code("91"), "IN")
        self.assertEqual(to_iso_country_code("", "sg"), "SG")
        self.assertEqual(to_iso_country_code("+91", "us"), "US")
        self.assertEqual(to_iso_country_code("+999999"), "IN")
        self.assertEqual(to_iso_country_code(""), "IN")

    def test_extract_lead_id_shapes(self):
        self.assertEqual(extract_lead_id({"id": 101, "LeadId": "L-1"}), "101")
        self.assertEqual(extract_lead_id({"LeadId": "LEAD-99"}), "LEAD-99")
        self.assertEqual(extract_lead_id({"Partner": {"Partner_Id": "PAR-501"}}), "PAR-501")
        self.assertEqual(extract_lead_id({"Partner": {"id": 701}}), "701")
        self.assertEqual(extract_lead_id({"Partner_Id": "PAR-999"}), "PAR-999")
        self.assertIsNone(extract_lead_id({}))
        self.assertIsNone(extract_lead_id(None))
        self.assertIsNone(extract_lead_id("bad"))

    def test_build_crm_lead_payload_for_all_lead_kinds(self):
        ts = "2026-12-09T12:00:00Z"

        # 1. Contact lead with single-word name
        contact_payload = build_crm_lead_payload(
            "contact",
            {
                "fullName": "Aristotle",
                "email": "ARISTOTLE@LYCEUM.GR",
                "phone": "9876543210",
                "countryCode": "+91",
                "companyName": "Lyceum",
                "productKey": "education",
                "pageUrl": "/contact",
                "topic": "Book a Demo",
                "teamSize": "50-200",
                "message": "Admissions demo",
            },
            submitted_at=ts,
        )
        self.assertEqual(contact_payload["LeadFirstName"], "Aristotle")
        self.assertIsNone(contact_payload["LeadLastName"])
        self.assertEqual(contact_payload["EmailId"], "aristotle@lyceum.gr")
        self.assertEqual(contact_payload["PhoneNo"], "9876543210")
        self.assertEqual(contact_payload["MobileCountry_Id"], "IN")
        self.assertEqual(contact_payload["LeadSource"], "Website")
        self.assertEqual(contact_payload["Partner_Or_Customer_Leads"], "Lead")
        self.assertEqual(contact_payload["Tags"], ["Customer", "Website"])
        self.assertEqual(contact_payload["Notes"], "Direct customer enquiry")
        self.assertEqual(contact_payload["Source_Details"], "Website enquiry")
        self.assertEqual(contact_payload["LeadMLQuestions"], {})
        self.assertEqual(contact_payload["LeadSLQuestions"], {})
        self.assertIsNone(contact_payload["Lead_Industry"])
        self.assertEqual(
            contact_payload["Lead_Json"],
            {
                "source": "contact_page",
                "product": "education",
                "page_url": "/contact",
                "submitted_at": ts,
                "details": {
                    "topic": "Book a Demo",
                    "team_size": "50-200",
                    "message": "Admissions demo",
                },
            },
        )

        # 2. Product Enquiry & Process Assessment (without demo)
        enquiry_payload = build_crm_lead_payload(
            "product_enquiry",
            {
                "fullName": "Rajesh Sharma",
                "email": "rajesh@retail.in",
                "phone": "9841023456",
                "countryCode": "+91",
                "companyName": "Metro Retail",
                "productKey": "retail",
                "pageUrl": "/industries/pegatto-retail",
                "topic": "Pegatto Retail Enquiry",
                "message": "Need POS sync.",
            },
            submitted_at=ts,
        )
        self.assertEqual(enquiry_payload["LeadFirstName"], "Rajesh")
        self.assertEqual(enquiry_payload["LeadLastName"], "Sharma")
        self.assertEqual(
            enquiry_payload["Lead_Json"],
            {
                "source": "product_enquiry",
                "product": "retail",
                "page_url": "/industries/pegatto-retail",
                "submitted_at": ts,
                "details": {
                    "topic": "Pegatto Retail Enquiry",
                    "message": "Need POS sync.",
                },
            },
        )

        assessment_payload = build_crm_lead_payload(
            "assessment",
            {
                "fullName": "Dr. Aruna Pillai",
                "email": "aruna@school.edu",
                "phone": "9820011223",
                "countryCode": "+91",
                "companyName": "St Marys",
                "productKey": "education",
                "pageUrl": "/industries/pegatto-education",
                "score": 8,
                "maxScore": 10,
                "gapFindings": [],
                "answers": [],
            },
            submitted_at=ts,
        )
        self.assertEqual(assessment_payload["Lead_Json"]["source"], "process_assessment")
        self.assertEqual(assessment_payload["Lead_Json"]["details"]["band"], "WELL CONNECTED")
        self.assertNotIn("requested_demo", assessment_payload["Lead_Json"]["details"])

        # 3. Assessment Demo
        demo_payload = build_crm_lead_payload(
            "assessment_demo",
            {
                "fullName": "Dr. Aruna Pillai",
                "email": "aruna@school.edu",
                "phone": "9820011223",
                "countryCode": "+91",
                "companyName": "St Marys",
                "productKey": "education",
                "pageUrl": "/industries/pegatto-education",
                "score": 6,
                "maxScore": 10,
                "band": "PARTLY CONNECTED",
                "gapFindings": [
                    {"questionText": "Fee calc?", "diagnosis": "Takes hours."}
                ],
                "answers": [
                    {
                        "questionText": "Where do enquiries land?",
                        "selectedOptionText": "All in one list",
                        "score": 2,
                    }
                ],
            },
            submitted_at=ts,
        )
        self.assertEqual(demo_payload["LeadFirstName"], "Dr.")
        self.assertEqual(demo_payload["LeadLastName"], "Aruna Pillai")
        self.assertEqual(demo_payload["Lead_Json"]["source"], "process_assessment")
        self.assertTrue(demo_payload["Lead_Json"]["details"]["requested_demo"])
        self.assertEqual(demo_payload["Lead_Json"]["details"]["demo_requested_at"], ts)
        self.assertEqual(demo_payload["Lead_Json"]["details"]["gap_count"], 1)
        self.assertEqual(
            demo_payload["Lead_Json"]["details"]["gaps"],
            [{"question": "Fee calc?", "diagnosis": "Takes hours."}],
        )

        # 4. Partner Registration without company falls back to partner_type
        partner_payload = build_crm_lead_payload(
            "partner_registration",
            {
                "fullName": "Vikram Mehta",
                "email": "vikram@agency.in",
                "phone": "9876543210",
                "countryCode": "+971",
                "companyName": "",
                "partnerType": "IT Consulting Agency",
                "pageUrl": "/partners/register",
                "agreedToContact": True,
            },
            submitted_at=ts,
        )
        self.assertEqual(partner_payload["Partner_Or_Customer_Leads"], "Partner")
        self.assertEqual(partner_payload["Tags"], [])
        self.assertEqual(partner_payload["CompanyName"], "IT Consulting Agency")
        self.assertEqual(partner_payload["MobileCountry_Id"], "AE")
        self.assertEqual(partner_payload["Notes"], "Partner registration via website")
        self.assertEqual(partner_payload["Source_Details"], "Partner Program Registration")
        self.assertEqual(partner_payload["Lead_Json"]["source"], "partner_registration")
        self.assertTrue(partner_payload["Lead_Json"]["details"]["agreed_to_contact"])

    def test_send_lead_to_crm_success_errors_and_timeouts(self):
        # Success 201 using default endpoint
        ok_resp = MagicMock(
            status_code=201,
            ok=True,
            text='{"id": 101, "LeadId": "LEAD-101"}',
        )
        ok_resp.json.return_value = {"id": 101, "LeadId": "LEAD-101"}

        with patch.dict(os.environ, {"PEGATTO_CRM_API_URL": ""}, clear=False), patch(
            "pegatto_cms.services.crm_sync.requests.post", return_value=ok_resp
        ) as mock_post:
            res = send_lead_to_crm({"LeadFirstName": "Sarah"})

        self.assertEqual(
            res,
            {"success": True, "crm_lead_id": "101", "error": None, "status_code": 201},
        )
        mock_post.assert_called_once_with(
            DEFAULT_CRM_API_URL,
            json={"LeadFirstName": "Sarah"},
            headers={"Content-Type": "application/json"},
            timeout=15,
        )

        # Partner response Partner.Partner_Id extraction
        partner_resp = MagicMock(
            status_code=200,
            ok=True,
            text='{"Partner": {"Partner_Id": "PAR-501"}}',
        )
        partner_resp.json.return_value = {"Partner": {"Partner_Id": "PAR-501"}}
        with patch("pegatto_cms.services.crm_sync.requests.post", return_value=partner_resp):
            res_partner = send_lead_to_crm({"Partner_Or_Customer_Leads": "Partner"})
        self.assertEqual(
            res_partner,
            {"success": True, "crm_lead_id": "PAR-501", "error": None, "status_code": 200},
        )

        # Env override + 400 validation error
        bad_resp = MagicMock(status_code=400, ok=False, text='{"EmailId": ["Already exists"]}')
        bad_resp.json.return_value = {"EmailId": ["Already exists"]}
        with patch.dict(
            os.environ,
            {"PEGATTO_CRM_API_URL": "https://custom-crm.test/LeadsCRUD/"},
            clear=False,
        ), patch("pegatto_cms.services.crm_sync.requests.post", return_value=bad_resp) as mock_post:
            with self.assertLogs("pegatto_cms.services.crm_sync", level="WARNING"):
                res_bad = send_lead_to_crm({"EmailId": "dup@test.com"})

        self.assertFalse(res_bad["success"])
        self.assertIsNone(res_bad["crm_lead_id"])
        self.assertEqual(res_bad["status_code"], 400)
        self.assertIn("EmailId: Already exists", res_bad["error"])
        mock_post.assert_called_once_with(
            "https://custom-crm.test/LeadsCRUD/",
            json={"EmailId": "dup@test.com"},
            headers={"Content-Type": "application/json"},
            timeout=15,
        )

        # 502 HTML response without JSON crash
        html_resp = MagicMock(status_code=502, ok=False, text="<html>502 Bad Gateway</html>")
        html_resp.json.side_effect = ValueError("No JSON")
        with patch("pegatto_cms.services.crm_sync.requests.post", return_value=html_resp):
            with self.assertLogs("pegatto_cms.services.crm_sync", level="WARNING"):
                res_html = send_lead_to_crm({"EmailId": "x@test.com"})
        self.assertFalse(res_html["success"])
        self.assertEqual(res_html["status_code"], 502)
        self.assertIn("502 Bad Gateway", res_html["error"])

        # Timeout never raises
        with patch(
            "pegatto_cms.services.crm_sync.requests.post",
            side_effect=requests.Timeout("CRM timed out"),
        ):
            with self.assertLogs("pegatto_cms.services.crm_sync", level="WARNING"):
                res_timeout = send_lead_to_crm({"EmailId": "x@test.com"})
        self.assertEqual(
            res_timeout,
            {
                "success": False,
                "crm_lead_id": None,
                "error": "CRM timed out",
                "status_code": None,
            },
        )
