from decimal import Decimal
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.models import DecimalField, PROTECT
from django.db.models.deletion import ProtectedError
from django.test import SimpleTestCase, TestCase
from django.urls import resolve, reverse
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate

from CRMUserAdmin.models import Business_Hours
from CRMSuperAdmin.models import (
    Account,
    Invoice,
    InvoiceLineItem,
    InvoiceTaxDetail,
    InvoiceTaxDetail_I,
    Plan,
    ProductMaster,
    PurchaseInvoice,
    TaxExemption,
    TaxExemption_I,
    TaxMapping,
    TaxMapping_I,
    TaxMaster,
    TaxMaster_I,
    TaxRate,
    TaxRate_I,
    TaxRule,
    TaxRule_I,
    Userorganizationmaster,
)
from CRMSuperAdmin.serializer import (
    InvoiceTaxDetailSerializer,
    InvoiceTaxDetailSerializers,
    TaxExemptionSerializer,
    TaxExemptionSerializers,
    TaxMappingSerializer,
    TaxMappingSerializers,
    TaxMasterSerializer,
    TaxMasterSerializers,
    TaxRateSerializer,
    TaxRateSerializers,
    TaxRuleSerializer,
    TaxRuleSerializers,
)
from CRMSuperAdmin.views import (
    InvoiceTaxDetailCRUD,
    InvoiceTaxDetailExportAPI,
    InvoiceTaxDetailFilter,
    InvoiceTaxDetailListwithPagination,
    InvoiceTaxDetailSearch,
    InvoiceTaxDetaillistwithoutpaginaton,
    TaxExemptionCRUD,
    TaxExemptionExportAPI,
    TaxExemptionFilter,
    TaxExemptionListwithPagination,
    TaxExemptionSearch,
    TaxExemptionlistwithoutpaginaton,
    TaxMappingCRUD,
    TaxMappingExportAPI,
    TaxMappingFilter,
    TaxMappingListwithPagination,
    TaxMappingSearch,
    TaxMappinglistwithoutpaginaton,
    TaxMasterCRUD,
    TaxMasterExportAPI,
    TaxMasterFilter,
    TaxMasterListwithPagination,
    TaxMasterSearch,
    TaxMasterlistwithoutpaginaton,
    TaxRateCRUD,
    TaxRateExportAPI,
    TaxRateFilter,
    TaxRateListwithPagination,
    TaxRateSearch,
    TaxRatelistwithoutpaginaton,
    TaxReportExportAPI,
    TaxReportSummaryAPI,
    TaxRuleCRUD,
    TaxRuleExportAPI,
    TaxRuleFilter,
    TaxRuleListwithPagination,
    TaxRuleSearch,
    TaxRulelistwithoutpaginaton,
)

User = get_user_model()


class TaxMastersUnitValidationTests(SimpleTestCase):
    """Schema metadata, serializer format, and URL routing tests for Tax Masters."""

    def test_table_names_decimal_fields_and_protect_policies(self):
        expected = [
            (TaxMaster, 'TaxMaster'),
            (TaxRate, 'TaxRate'),
            (TaxRule, 'TaxRule'),
            (TaxMapping, 'TaxMapping'),
            (TaxExemption, 'TaxExemption'),
            (InvoiceTaxDetail, 'InvoiceTaxDetail'),
        ]
        for model_cls, table_name in expected:
            self.assertEqual(model_cls._meta.db_table, table_name)
            self.assertEqual(model_cls._meta.ordering, ['-id'])

        self.assertIsInstance(TaxRate._meta.get_field('Rate'), DecimalField)
        self.assertIsInstance(TaxExemption._meta.get_field('Exemption_Percentage'), DecimalField)
        for fld in ('Tax_Rate', 'Taxable_Amount', 'Tax_Amount', 'Total_Amount'):
            self.assertIsInstance(InvoiceTaxDetail._meta.get_field(fld), DecimalField)

        self.assertEqual(TaxRate._meta.get_field('Tax_Id').remote_field.on_delete, PROTECT)
        self.assertEqual(TaxRule._meta.get_field('Tax_Id').remote_field.on_delete, PROTECT)
        self.assertEqual(TaxMapping._meta.get_field('TaxRule_Id').remote_field.on_delete, PROTECT)
        self.assertEqual(TaxExemption._meta.get_field('Tax_Id').remote_field.on_delete, PROTECT)
        for fk in ('Invoice_Id', 'InvoiceLineItem_Id', 'PurchaseInvoice_Id', 'Tax_Id', 'TaxRate_Id', 'TaxRule_Id'):
            self.assertEqual(InvoiceTaxDetail._meta.get_field(fk).remote_field.on_delete, PROTECT)

    def test_serializer_pair_conventions(self):
        pairs = [
            (TaxMasterSerializer, TaxMasterSerializers, TaxMaster),
            (TaxRateSerializer, TaxRateSerializers, TaxRate),
            (TaxRuleSerializer, TaxRuleSerializers, TaxRule),
            (TaxMappingSerializer, TaxMappingSerializers, TaxMapping),
            (TaxExemptionSerializer, TaxExemptionSerializers, TaxExemption),
            (InvoiceTaxDetailSerializer, InvoiceTaxDetailSerializers, InvoiceTaxDetail),
        ]
        for ser_cls, depth_ser_cls, model_cls in pairs:
            self.assertEqual(ser_cls.Meta.model, model_cls)
            self.assertEqual(ser_cls.Meta.fields, '__all__')
            self.assertIsNone(getattr(ser_cls.Meta, 'depth', None))
            self.assertEqual(depth_ser_cls.Meta.model, model_cls)
            self.assertEqual(depth_ser_cls.Meta.fields, '__all__')
            self.assertEqual(depth_ser_cls.Meta.depth, 1)

    def test_all_urls_and_invoice_tax_detail_delete_protection(self):
        expected_urls = [
            ('tax-master-crud', TaxMasterCRUD),
            ('tax-master-list-paginated', TaxMasterListwithPagination),
            ('tax-master-search', TaxMasterSearch),
            ('tax-master-list-without-pagination', TaxMasterlistwithoutpaginaton),
            ('tax-master-filter', TaxMasterFilter),
            ('tax-master-export', TaxMasterExportAPI),
            ('tax-rate-crud', TaxRateCRUD),
            ('tax-rate-list-paginated', TaxRateListwithPagination),
            ('tax-rate-search', TaxRateSearch),
            ('tax-rate-list-without-pagination', TaxRatelistwithoutpaginaton),
            ('tax-rate-filter', TaxRateFilter),
            ('tax-rate-export', TaxRateExportAPI),
            ('tax-rule-crud', TaxRuleCRUD),
            ('tax-rule-list-paginated', TaxRuleListwithPagination),
            ('tax-rule-search', TaxRuleSearch),
            ('tax-rule-list-without-pagination', TaxRulelistwithoutpaginaton),
            ('tax-rule-filter', TaxRuleFilter),
            ('tax-rule-export', TaxRuleExportAPI),
            ('tax-mapping-crud', TaxMappingCRUD),
            ('tax-mapping-list-paginated', TaxMappingListwithPagination),
            ('tax-mapping-search', TaxMappingSearch),
            ('tax-mapping-list-without-pagination', TaxMappinglistwithoutpaginaton),
            ('tax-mapping-filter', TaxMappingFilter),
            ('tax-mapping-export', TaxMappingExportAPI),
            ('tax-exemption-crud', TaxExemptionCRUD),
            ('tax-exemption-list-paginated', TaxExemptionListwithPagination),
            ('tax-exemption-search', TaxExemptionSearch),
            ('tax-exemption-list-without-pagination', TaxExemptionlistwithoutpaginaton),
            ('tax-exemption-filter', TaxExemptionFilter),
            ('tax-exemption-export', TaxExemptionExportAPI),
            ('invoice-tax-detail-crud', InvoiceTaxDetailCRUD),
            ('invoice-tax-detail-list-paginated', InvoiceTaxDetailListwithPagination),
            ('invoice-tax-detail-search', InvoiceTaxDetailSearch),
            ('invoice-tax-detail-list-without-pagination', InvoiceTaxDetaillistwithoutpaginaton),
            ('invoice-tax-detail-filter', InvoiceTaxDetailFilter),
            ('invoice-tax-detail-export', InvoiceTaxDetailExportAPI),
            ('tax-report-summary', TaxReportSummaryAPI),
            ('tax-report-export', TaxReportExportAPI),
        ]
        for url_name, view_cls in expected_urls:
            url = reverse(url_name, kwargs={'tenant_name': 'default'})
            self.assertEqual(resolve(url).func.view_class, view_cls)

        factory = APIRequestFactory()
        request = factory.delete('/default/superadmin/InvoiceTaxDetailCRUD/?id=1')
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True, pk=1, id=1))
        response = InvoiceTaxDetailCRUD.as_view()(request, tenant_name='default')
        self.assertEqual(response.status_code, 405)


class TaxMastersSchemaAndDBTests(TestCase):
    """PostgreSQL migration & end-to-end DB tests for Tax Masters APIs."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='tax_admin',
            email='tax_admin@example.com',
            password='Password123',
            UserType='SuperAdmin',
            is_staff=True,
        )
        bh = Business_Hours.objects.create()
        self.org = Userorganizationmaster.objects.create(
            Organization_Name='Tax Test Org',
            Organization_Mail='taxorg@example.com',
            Organization_Contact_Number=[],
            Business_Hour=bh,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_all_six_tax_tables_exist_in_migrated_db(self):
        tables = set(connection.introspection.table_names())
        for table_name in ('TaxMaster', 'TaxRate', 'TaxRule', 'TaxMapping', 'TaxExemption', 'InvoiceTaxDetail'):
            self.assertIn(table_name, tables)

    def test_id_generators_produce_unique_prefixed_codes(self):
        self.assertEqual(TaxMaster_I(), 'TAX000000001')
        self.assertEqual(TaxRate_I(), 'TXR000000001')
        self.assertEqual(TaxRule_I(), 'TXL000000001')
        self.assertEqual(TaxMapping_I(), 'TXM000000001')
        self.assertEqual(TaxExemption_I(), 'TEX000000001')
        self.assertEqual(InvoiceTaxDetail_I(), 'TXD000000001')

    def test_tax_crud_list_search_filter_export_and_reports(self):
        res = self.client.post(
            reverse('tax-master-crud', kwargs={'tenant_name': 'default'}),
            {
                'Organization_Id': self.org.id,
                'Tax_Name': 'India CGST',
                'Tax_Code': 'CGST_9',
                'Tax_Type': 'CGST',
                'Country': 'India',
                'Applicability': 'Both',
                'Created_By': self.user.id,
                'Updated_By': self.user.id,
            },
            format='json',
        )
        self.assertEqual(res.status_code, 200, res.content)
        tax_pk = res.json()['id']
        self.assertEqual(res.json()['Tax_Id'], 'TAX000000001')

        get_res = self.client.get(
            reverse('tax-master-crud', kwargs={'tenant_name': 'default'}),
            {'id': tax_pk},
        )
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.json()['Tax_Name'], 'India CGST')

        patch_res = self.client.patch(
            reverse('tax-master-crud', kwargs={'tenant_name': 'default'}),
            {'id': tax_pk, 'Tax_Category': 'Central Tax'},
            format='json',
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.json()['Tax_Category'], 'Central Tax')

        rate_res = self.client.post(
            reverse('tax-rate-crud', kwargs={'tenant_name': 'default'}),
            {
                'Organization_Id': self.org.id,
                'Tax_Id': tax_pk,
                'Rate': '9.0000',
                'Effective_From': '2026-01-01',
                'Effective_To': '2026-12-31',
                'Version': 1,
                'Status': 'Published',
            },
            format='json',
        )
        self.assertEqual(rate_res.status_code, 200, rate_res.content)
        self.assertEqual(rate_res.json()['TaxRate_Id'], 'TXR000000001')

        rule_res = self.client.post(
            reverse('tax-rule-crud', kwargs={'tenant_name': 'default'}),
            {
                'Organization_Id': self.org.id,
                'Rule_Name': 'CGST Subscription Rule',
                'Rule_Code': 'RULE_CGST',
                'Tax_Id': tax_pk,
                'Transaction_Type': 'Subscription',
                'Applicability': 'Services',
                'Calculation_Method': 'Exclusive',
                'Effective_From': '2026-01-01',
                'Status': 'Published',
            },
            format='json',
        )
        self.assertEqual(rule_res.status_code, 200, rule_res.content)
        self.assertEqual(rule_res.json()['TaxRule_Id'], 'TXL000000001')

        self.assertEqual(
            self.client.get(reverse('tax-master-list-paginated', kwargs={'tenant_name': 'default'})).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse('tax-master-list-without-pagination', kwargs={'tenant_name': 'default'})).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse('tax-master-search', kwargs={'tenant_name': 'default'}), {'search': 'CGST'}).json()['count'],
            1,
        )
        self.assertEqual(
            self.client.post(
                reverse('tax-master-filter', kwargs={'tenant_name': 'default'}),
                {'Tax_Type': 'CGST', 'page': 1},
                format='json',
            ).json()['count'],
            1,
        )
        export_res = self.client.get(reverse('tax-master-export', kwargs={'tenant_name': 'default'}))
        self.assertEqual(export_res.status_code, 200)
        self.assertIn('CGST_9', export_res.content.decode('utf-8'))

        report_res = self.client.get(reverse('tax-report-summary', kwargs={'tenant_name': 'default'}))
        self.assertEqual(report_res.status_code, 200)
        summary = report_res.json()['data']['summary']
        self.assertEqual(summary['active_taxes'], 1)
        self.assertEqual(summary['published_rates'], 1)
        self.assertEqual(summary['published_rules'], 1)

        report_csv = self.client.get(reverse('tax-report-export', kwargs={'tenant_name': 'default'}))
        self.assertEqual(report_csv.status_code, 200)

        tax_obj = TaxMaster.objects.get(pk=tax_pk)
        with self.assertRaises(ProtectedError):
            tax_obj.delete()

        del_res = self.client.delete(
            reverse('tax-master-crud', kwargs={'tenant_name': 'default'}) + f'?id={tax_pk}'
        )
        self.assertEqual(del_res.status_code, 200)
        tax_obj.refresh_from_db()
        self.assertTrue(tax_obj.Is_Deleted)
