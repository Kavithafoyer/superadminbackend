from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from rest_framework.exceptions import ValidationError

from . import models as m
from .views import matches, purchase_quote
from .serializer import Invoiceserializer, PurchaseInvoiceSerializer
from .views import _build_tax_report_data


class InvoiceTaxTests(TestCase):
    def setUp(self):
        notifications = patch('CRMSuperAdmin.signals.EventPublisher.publish')
        notifications.start()
        self.addCleanup(notifications.stop)
        self.day = date(2026, 1, 15)
        self.user = m.UserAdmin.objects.create_user(username='billing-test', email='test@example.com')
        from CRMUserAdmin.models import Business_Hours
        self.org = m.Userorganizationmaster.objects.create(
            Organization_Name='Test', Organization_Mail='test@example.com',
            Organization_Contact_Number=[], Business_Hour=Business_Hours.objects.create())
        self.customer = m.Account.objects.create(Organization_Name='Client', Country='India',
                                                 State='Kerala', Client_Type='Business')
        self.product = m.ProductMaster.objects.create(Product_Name='CRM', Product_Code='CRM')
        self.tax = m.TaxMaster.objects.create(Tax_Name='GST', Tax_Code='GST18', Country='India')
        self.rate = m.TaxRate.objects.create(Tax_Id=self.tax, Rate=18, Status='Published', Effective_From=self.day)
        self.rule = m.TaxRule.objects.create(Tax_Id=self.tax, Rule_Name='Purchase', Transaction_Type='Purchase',
                                             Effective_From=self.day, Status='Published')
        self.mapping = m.TaxMapping.objects.create(Mapping_Name='Product', TaxRule_Id=self.rule,
            Mapping_Type='Product', Product_Id=self.product, Status='Published', Effective_From=self.day)
        self.purchase = m.PurchaseActivation.objects.create(
            Customer_Id=self.customer, Product_Id=self.product, Amount=10000, Organization_Id=self.org)
        self.payload = dict(Purchase_Id=self.purchase.pk, Amount_Excl_Tax='10000', Tax_Percentage='5',
                            Tax_Amount='500', Total_Amount='10500', Invoice_Date=self.day.isoformat())

    def issue(self, **changes):
        serializer = PurchaseInvoiceSerializer(data={**self.payload, **changes})
        serializer.is_valid(raise_exception=True)
        return serializer.save()

    def test_overrides_legacy_tax_and_reports_once(self):
        invoice = self.issue()
        self.assertEqual((invoice.Tax_Amount, invoice.Total_Amount), (1800, 11800))
        self.assertEqual(self.issue().pk, invoice.pk)
        self.assertEqual(invoice.tax_details.get().TaxRule_Id, self.rule)
        totals = _build_tax_report_data({})['summary']
        self.assertEqual(totals['invoice_tax_entries'], 1)
        self.assertEqual(Decimal(totals['total_tax_amount']), 1800)

    def test_approved_partial_exemption_only(self):
        exemption = m.TaxExemption.objects.create(Customer_Id=self.customer, Tax_Id=self.tax,
            Valid_From=self.day, Valid_To=self.day, Exemption_Name='Half', Exemption_Type='Partial',
            Exemption_Percentage=50, Approval_Status='Pending')
        self.assertEqual(purchase_quote(self.purchase, self.day)['Tax_Amount'], 1800)
        exemption.Approval_Status = 'Approved'
        exemption.save()
        invoice = self.issue()
        self.assertEqual((invoice.Tax_Amount, invoice.Total_Amount), (900, 10900))
        self.assertEqual(invoice.tax_details.get().Tax_Rate, 9)
        exemption.Approval_Status = 'Revoked'
        exemption.save()
        self.assertEqual(purchase_quote(self.purchase, self.day)['Tax_Amount'], 1800)
        self.assertEqual(invoice.tax_details.get().Tax_Amount, 900)

    def test_inclusive_and_effective_version(self):
        self.rule.Calculation_Method = 'Inclusive'
        self.rule.save()
        m.TaxRate.objects.create(Tax_Id=self.tax, Rate='12.3456', Version=2, Effective_From=self.day, Status='Published')
        m.TaxRate.objects.create(Tax_Id=self.tax, Rate=30, Version=3, Effective_From=self.day, Status='Draft')
        invoice = self.issue()
        self.assertEqual(invoice.Tax_Percentage, Decimal('12.3456'))
        self.assertEqual(invoice.Total_Amount, 10000)
        self.assertEqual(invoice.Amount_Excl_Tax + invoice.Tax_Amount, 10000)

    def test_conditions_and_scope(self):
        self.rule.Conditions = [{'key':'country','operator':'in','value':'India,UK'},
                                {'key':'min_amount','operator':'>=','value':'10001'}]
        self.rule.save()
        self.assertIsNone(purchase_quote(self.purchase, self.day))
        self.rule.Conditions[1]['value'] = '10000'
        self.rule.save()
        self.assertEqual(purchase_quote(self.purchase, self.day)['Tax_Amount'], 1800)
        self.assertTrue(matches({'customer_type':'Business','currency':'INR','state':'Kerala','max_amount':10000},
                                self.customer, 'INR', Decimal(10000)))
        self.purchase.Organization_Id = None
        self.mapping.Organization_Id = self.org
        self.mapping.save()
        self.assertIsNone(purchase_quote(self.purchase, self.day))

    def test_missing_rate_and_stale_preview_fail_atomically(self):
        with self.assertRaises(ValidationError):
            self.issue(Check_Tax_Preview=True)
        self.rate.Status = 'Inactive'
        self.rate.save()
        with self.assertRaises(ValidationError):
            self.issue()
        self.assertFalse(m.PurchaseInvoice.objects.exists())

    def test_detail_failure_rolls_back(self):
        with patch.object(m.InvoiceTaxDetail.objects, 'create', side_effect=RuntimeError('fail')):
            with self.assertRaises(RuntimeError):
                self.issue()
        self.assertFalse(m.PurchaseInvoice.objects.exists())

    def test_subscription_backed_purchase_removes_previous_tax(self):
        sub = m.Subscriptions.objects.create(Subscription_Id='S01', Customer_Id=self.customer, Created_By=self.user,
                                            Product_Id=self.product, TaxPercentage=5, SuscriptionAmount=10500)
        self.purchase.Subscription_Id = sub
        self.purchase.Amount = 10500
        self.purchase.save()
        invoice = self.issue()
        self.assertEqual((invoice.Amount_Excl_Tax, invoice.Tax_Amount, invoice.Total_Amount), (10000, 1800, 11800))

    def test_subscription_line_item(self):
        self.rule.Transaction_Type = 'Subscription'
        self.rule.save()
        data = dict(Organization_Id=self.org.pk, Customer_Id=self.customer.pk, Created_By=self.user.pk,
                    Updated_By=self.user.pk, Invoice_Id='TEST01', InvoiceFor='Subscription',
                    Invoice_Date='2026-01-16T12:00:00Z',
                    items=[dict(Product_Id=self.product.pk, Quantity=2, UnitPrice=5000, TaxPercentage=5)])
        serializer = Invoiceserializer(data=data)
        serializer.is_valid(raise_exception=True)
        invoice = serializer.save()
        self.assertEqual((invoice.InvoiceAmount, invoice.TaxAmount, invoice.NetAmount), (10000, 1800, 11800))
        self.assertEqual(invoice.tax_details.get().InvoiceLineItem_Id, invoice.items.get())
        self.assertEqual(invoice.items.get().TaxAmount, 1800)

    def test_draft_repriced_once_and_locked_after_issue(self):
        draft = self.issue(Status='Draft')
        self.rate.Rate = 12
        self.rate.save()
        update = PurchaseInvoiceSerializer(draft, data={'Status': 'Pending'}, partial=True)
        update.is_valid(raise_exception=True)
        issued = update.save()
        self.assertEqual(issued.Total_Amount, 11200)
        self.assertEqual(issued.tax_details.get().Tax_Amount, 1200)
        update = PurchaseInvoiceSerializer(issued, data={'Tax_Amount': '1.00'}, partial=True)
        update.is_valid(raise_exception=True)
        with self.assertRaises(ValidationError):
            update.save()

    def test_fully_exempt_invoice_keeps_zero_tax(self):
        m.TaxExemption.objects.create(Customer_Id=self.customer, Tax_Id=self.tax,
            Valid_From=self.day, Exemption_Name='Full', Exemption_Type='Full',
            Exemption_Percentage=100, Approval_Status='Approved')
        invoice = self.issue()
        invoice.refresh_from_db()
        self.assertEqual((invoice.Tax_Amount, invoice.Total_Amount), (0, 10000))
        self.assertEqual(invoice.tax_details.get().Tax_Amount, 0)

    def test_unmapped_purchase_keeps_legacy_total(self):
        self.mapping.Status = 'Draft'
        self.mapping.save()
        invoice = self.issue(Amount_Excl_Tax='9500', Total_Amount='10000')
        self.assertEqual(invoice.Total_Amount, 10000)
        self.assertFalse(invoice.tax_details.exists())

    def test_plan_mapping_precedes_product_default(self):
        edition = m.ProductEdition.objects.create(Product_Id=self.product, Edition_Name='Pro')
        plan = m.Plan.objects.create(Plan_Name='Pro', Product=self.product, ProductEdition_id=edition)
        self.purchase.Plan_Id = plan
        rule = m.TaxRule.objects.create(Tax_Id=self.tax, Rule_Name='Plan rule', Transaction_Type='Purchase',
            Effective_From=self.day, Status='Published', Calculation_Method='Inclusive')
        m.TaxMapping.objects.create(Mapping_Name='Plan', Mapping_Type='Plan', Plan_Id=plan, TaxRule_Id=rule,
                                    Status='Published', Effective_From=self.day)
        result = purchase_quote(self.purchase, self.day)
        self.assertEqual(result['TaxRule_Id'], rule)
        self.assertEqual(result['Total_Amount'], 10000)
        self.assertEqual(result['Tax_Amount'], Decimal('1525.42'))

    def test_preview_and_issue_endpoint_agree(self):
        import json
        from rest_framework.test import APIRequestFactory, force_authenticate
        from .views import PurchaseInvoiceCRUD
        factory = APIRequestFactory()
        view = PurchaseInvoiceCRUD.as_view()
        req = factory.get('/', {'tax_preview': self.purchase.pk, 'Invoice_Date': self.day.isoformat()})
        force_authenticate(req, user=self.user)
        response = view(req)
        self.assertEqual(response.status_code, 200)
        preview = response.data['billing']
        self.assertEqual(preview['Total_Amount'], 11800)
        self.assertFalse(m.InvoiceTaxDetail.objects.exists())
        req = factory.post('/', {**self.payload, **preview, 'Check_Tax_Preview': True}, format='json')
        force_authenticate(req, user=self.user)
        saved = view(req)
        self.assertEqual(saved.status_code, 200, saved.content)
        body = json.loads(saved.content)
        for field, value in preview.items():
            self.assertEqual(Decimal(str(body[field])), value)
        self.assertEqual(m.InvoiceTaxDetail.objects.get().PurchaseInvoice_Id_id, body['id'])

    def test_addon_reference_and_expiration(self):
        from .views import quote
        self.mapping.Mapping_Type = 'Addon'
        self.mapping.Mapping_Reference_Id = '123'
        self.mapping.Product_Id = None
        self.mapping.Effective_To = self.day
        self.mapping.save()
        self.rule.Transaction_Type = 'Addon'
        self.rule.save()
        args = dict(org=self.org.pk, customer=self.customer, product=None, plan=None, kind='Addon',
                    currency='INR', amount=Decimal('100.00'))
        self.assertIsNone(quote(**args, day=self.day, reference='999'))
        self.assertIsNone(quote(**args, day=date(2026, 1, 16), reference='123'))
        self.assertEqual(quote(**args, day=self.day, reference='123')['Tax_Amount'], 18)
