from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import Http404
from django.test import SimpleTestCase
from django.urls import resolve
from rest_framework.test import APIRequestFactory, force_authenticate
from .quick_email import DocumentMaster, PurchaseInvoice, install_templates, sender_profile


class CustomerQuickEmailTests(SimpleTestCase):
    def setUp(self):
        self.user = SimpleNamespace(pk=7, is_authenticated=True)
        self.account = SimpleNamespace(pk=42, Account_Id="ACC42", Organization_Id=None, Mail="test@example.com")
        self.data = dict(request_id=str(uuid4()), account_id=42, recipient=self.account.Mail,
                         cc=["copy@example.com"], subject="Hello", message="Customer email")
        self.connection = Mock()
        self.connection.send_messages.return_value = 1
        self.audit = Mock()
        self.lookup = self.enterContext(patch("CRMSuperAdmin.quick_email.get_object_or_404", return_value=self.account))
        self.enterContext(patch("CRMSuperAdmin.quick_email.sender_for", return_value=("admin@example.com", self.connection)))
        self.create = self.enterContext(patch("CRMSuperAdmin.quick_email.AuditHistory.objects.get_or_create",
                                              return_value=(self.audit, True)))

    route = "/pegatto_superadmin/superadmin/CustomerQuickEmail/"

    def dispatch(self, request):
        force_authenticate(request, user=self.user)
        match = resolve(request.path)
        return match.func(request, *match.args, **match.kwargs)

    def submit(self):
        return self.dispatch(APIRequestFactory().post(self.route, self.data, format="multipart"))

    @patch("CRMSuperAdmin.quick_email.sender_profile")
    def test_profile_routes(self, profile):
        profile.return_value = {"sender_name": "Alex"}
        for path in (self.route, "/superadmin/CustomerQuickEmail/"):
            response = self.dispatch(APIRequestFactory().get(path))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["sender_name"], "Alex")

    def test_template_setup_accepts_tenant_route(self):
        from inspect import signature
        match = resolve(self.route + "templates/")
        self.assertEqual(match.kwargs["tenant_name"], "pegatto_superadmin")
        signature(match.func.view_class.post).bind(None, None, **match.kwargs)

    def test_sends_once_and_logs_server_acceptance(self):
        self.assertEqual(self.submit().status_code, 200)
        mail = self.connection.send_messages.call_args.args[0][0]
        self.assertEqual(mail.to, [self.account.Mail])
        self.assertEqual(mail.cc, self.data["cc"])
        self.assertEqual(self.audit.Action_Status, "Accepted")
        self.create.return_value = self.audit, False
        self.assertEqual(self.submit().status_code, 409)
        self.connection.send_messages.assert_called_once()

    def test_changed_recipient_and_invalid_cc(self):
        self.data["recipient"] = "other@example.com"
        self.assertEqual(self.submit().status_code, 409)
        self.data["cc"] = ["invalid"]
        self.assertEqual(self.submit().status_code, 400)
        self.connection.send_messages.assert_not_called()

    def test_other_customer_document_rejected(self):
        self.lookup.side_effect = [self.account, Http404()]
        self.data["document_id"] = 9
        self.assertEqual(self.submit().status_code, 404)
        self.lookup.assert_called_with(DocumentMaster, pk=9, Account_Id=self.account, Is_Deleted=False)
        self.connection.send_messages.assert_not_called()

    def test_invoice_pdf(self):
        self.data.update(invoice_id=8, invoice_pdf=SimpleUploadedFile("invoice.pdf", b"%PDF-test"))
        self.lookup.side_effect = [self.account, SimpleNamespace(Invoice_No="INV8")]
        self.assertEqual(self.submit().status_code, 200)
        self.lookup.assert_called_with(PurchaseInvoice, pk=8, Customer_Id=self.account, Is_Deleted=False)
        mail = self.connection.send_messages.call_args.args[0][0]
        self.assertEqual(tuple(mail.attachments[0]), ("INV8.pdf", b"%PDF-test", "application/pdf"))

    def test_failure_does_not_claim_delivery(self):
        self.connection.send_messages.side_effect = OSError()
        self.assertEqual(self.submit().status_code, 502)
        self.assertEqual(self.audit.Action_Status, "Unconfirmed")

    @patch("CRMSuperAdmin.quick_email.CommunicationTemplate.objects.filter")
    def test_starters_are_scoped_and_do_not_overwrite_existing_templates(self, query):
        org = SimpleNamespace(pk=9)
        scoped = query.return_value
        scoped.filter.return_value.exists.return_value = False
        self.assertEqual(install_templates(org, self.user), 6)
        query.assert_called_with(Organization_Id=org, Module="communication", Channel="Email")
        for call in scoped.create.call_args_list:
            self.assertEqual(call.kwargs["Organization_Id"], org)
            self.assertIn("email_signature", call.kwargs["Dynamic_Variables"])
        scoped.filter.return_value.exists.return_value = True
        self.assertEqual(install_templates(org, self.user), 0)
        self.assertEqual(scoped.create.call_count, 6)

    @patch("CRMSuperAdmin.quick_email.CommunicationTemplate.objects.filter")
    def test_unavailable_template_cannot_be_sent(self, query):
        self.user.Organization_Id = 9
        self.data["template_id"] = 12
        query.return_value.first.return_value = None
        self.assertEqual(self.submit().status_code, 409)
        query.assert_called_with(pk=12, Organization_Id_id=9, Module="communication", Channel="Email",
                                 Approval_Status="Approved", Status="Active", Is_Active=True, Is_Deleted=False)
        self.connection.send_messages.assert_not_called()

    def test_unresolved_template_cannot_be_sent(self):
        self.data["message"] = "Hello {{contact_name}}"
        self.assertEqual(self.submit().status_code, 400)
        self.connection.send_messages.assert_not_called()

    @patch("CRMSuperAdmin.quick_email.Userorganizationmaster.objects.filter")
    def test_signature_uses_sender_and_organization_without_missing_values(self, query):
        user = SimpleNamespace(Organization_Id=9, Designation="Support", email="a@example.com",
                               get_full_name=lambda: "Alex Lee")
        query.return_value.first.return_value = SimpleNamespace(
            Organization_Name="Example", Organization_Mail="a@example.com", Phone=None)
        result = sender_profile(user)
        query.assert_called_with(pk=9)
        self.assertEqual(result["email_signature"].splitlines(), ["Alex Lee", "Support", "a@example.com", "Example"])

    @patch("CRMSuperAdmin.quick_email.CommunicationTemplate.objects.filter")
    def test_select_one_starter_without_writing_on_list(self, query):
        self.user.Organization_Id = 9
        scoped = query.return_value
        scoped.values_list.return_value = [("Welcome", {"quick_email_code": "CUSTOMER_WELCOME"}, False)]
        response = self.dispatch(APIRequestFactory().get(self.route + "templates/"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 5)
        self.assertNotIn("CUSTOMER_WELCOME", [entry["code"] for entry in response.data])
        scoped.create.assert_not_called()
        scoped.filter.return_value.exists.return_value = False
        self.assertEqual(install_templates(self.account, self.user, "SEND_INVOICE"), 1)
        self.assertEqual(scoped.create.call_args.kwargs["Channel_Metadata"]["quick_email_code"], "SEND_INVOICE")
