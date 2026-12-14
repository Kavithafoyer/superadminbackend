from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import models as m


@override_settings(ROOT_URLCONF='CRMSuperAdmin.urls')
class TaxKpiTests(TestCase):
    def setUp(self):
        notifications = patch('CRMSuperAdmin.signals.EventPublisher.publish')
        notifications.start()
        self.addCleanup(notifications.stop)
        self.client = APIClient()
        user = m.UserAdmin.objects.create_user(username='kpi', email='kpi@example.test')
        self.user = user
        self.client.force_authenticate(user=user)
        self.today = timezone.localdate()
        self.tax = m.TaxMaster.objects.create(Tax_Name='GST')

    def counts(self, resource):
        response = self.client.get('/Tax' + resource + 'KPI/')
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_rates(self):
        self.assertEqual(self.counts('Rate'), dict(total=0, published=0, draft=0, inactive=0, expiring=0))
        for status, days in [('Published', 0), ('Published', 30), ('Published', 31),
                             ('Published', -1), ('Draft', 10), ('Inactive', 20)]:
            m.TaxRate.objects.create(Tax_Id=self.tax, Rate=18, Effective_From=self.today-timedelta(days=10),
                                     Effective_To=self.today+timedelta(days=days), Status=status)
        m.TaxRate.objects.create(Tax_Id=self.tax, Rate=1, Effective_From=self.today, Is_Deleted=True)
        with self.assertNumQueries(1):
            self.assertEqual(self.counts('Rate'), dict(total=6, published=4, draft=1, inactive=1, expiring=2))

    def test_rules(self):
        for status, applies in [('Published', 'Goods'), ('Draft', 'Both'), ('Inactive', 'Services')]:
            m.TaxRule.objects.create(Tax_Id=self.tax, Rule_Name=applies, Applicability=applies,
                                     Status=status, Transaction_Type='Purchase', Effective_From=self.today)
        self.assertEqual(self.counts('Rule'), dict(total=3, active=1, draft=1, product=2, service=2))

    def test_mapping_counts_distinct_targets(self):
        rule = m.TaxRule.objects.create(Tax_Id=self.tax, Rule_Name='Sales', Transaction_Type='Purchase',
                                        Effective_From=self.today)
        product = m.ProductMaster.objects.create(Product_Name='CRM', Product_Code='CRM')
        m.ProductMaster.objects.create(Product_Name='Other', Product_Code='OTHER')
        m.ProductMaster.objects.create(Product_Name='Inactive', Product_Code='OFF', Is_Active=False)
        edition = m.ProductEdition.objects.create(Product_Id=product, Edition_Name='Pro')
        plan = m.Plan.objects.create(Plan_Id='P1', Plan_Name='Plan', Product=product, ProductEdition_id=edition)
        m.Plan.objects.create(Plan_Id='P2', Plan_Name='Unmapped', Product=product, ProductEdition_id=edition)
        for kind in ['Product', 'Product', 'Plan']:
            m.TaxMapping.objects.create(Mapping_Name=kind, Mapping_Type=kind, Product_Id=product,
                Plan_Id=plan if kind == 'Plan' else None, TaxRule_Id=rule, Effective_From=self.today,
                Status='Draft' if kind == 'Plan' else 'Published')
        with self.assertNumQueries(3):
            self.assertEqual(self.counts('Mapping'), dict(total=3, product_mappings=2, plan_mappings=1,
                                                         active_mappings=2, unmapped=2))

        with self.assertNumQueries(2):
            rows = self.client.get('/TaxUnmappedItems/').json()
        self.assertEqual([row['Product_Name'] for row in rows['products']], ['Other'])
        self.assertEqual([row['Plan_Name'] for row in rows['plans']], ['Unmapped'])
        self.assertEqual(rows['plans'][0]['parent_id'], product.pk)
        self.assertEqual(rows['plans'][0]['parent_name'], 'CRM')
        m.TaxMapping.objects.create(Mapping_Name='Second plan', Mapping_Type='Plan', TaxRule_Id=rule,
            Plan_Id_id=rows['plans'][0]['id'], Product_Id=product, Effective_From=self.today)
        self.assertEqual(self.client.get('/TaxUnmappedItems/').json()['plans'], [])
        self.assertEqual(self.counts('Mapping')['unmapped'], 1)

    def test_exemptions(self):
        customer = m.Account.objects.create(Organization_Name='Customer')
        for status, days in [('Pending', 1), ('Approved', 30), ('Approved', 31), ('Rejected', 3), ('Revoked', 4)]:
            m.TaxExemption.objects.create(Customer_Id=customer, Tax_Id=self.tax, Valid_From=self.today,
                Valid_To=self.today+timedelta(days=days), Exemption_Name=status,
                Exemption_Percentage=50, Approval_Status=status)
        self.assertEqual(self.counts('Exemption'), dict(total=5, pending=1, approved=2, rejected=1, expiring=1))

    def test_scope_includes_shared_records_and_excludes_other_organizations(self):
        from CRMUserAdmin.models import Business_Hours
        other = m.Userorganizationmaster.objects.create(
            Organization_Name='Other', Organization_Mail='other@example.test',
            Organization_Contact_Number=[], Business_Hour=Business_Hours.objects.create())
        self.user.Organization_Id = other.pk + 1
        for organization in [None, other]:
            m.TaxRate.objects.create(Organization_Id=organization, Tax_Id=self.tax, Rate=18,
                                     Effective_From=self.today, Status='Published')
        self.assertEqual(self.counts('Rate')['total'], 1)
        self.user.Organization_Id = other.pk
        self.assertEqual(self.counts('Rate')['total'], 2)

    def test_authentication_required(self):
        self.client = APIClient()
        for resource in ['Rate', 'Rule', 'Mapping', 'Exemption']:
            self.assertIn(self.client.get('/Tax' + resource + 'KPI/').status_code, (401, 403))
