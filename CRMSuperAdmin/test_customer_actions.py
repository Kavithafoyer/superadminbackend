from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory
from rest_framework.request import Request

from . import views
from .serializer import (
    AccountSerializers, AccountSerializerpartners, DocumentMasterSerializers,
    AdditionallicenserequestSerializers, AddsubscriptionrequestSerializers, Subscriptionserializers,
    AuditHistorySerializers, Invoiceserializers, Renewalserializers,
)


class CustomerActionTests(SimpleTestCase):
    def setUp(self):
        self.account = views.Account(
            id=7, Account_Id='ACC7', Account_Status='Active', Primary_Product='Demo',
            Subscribed_Plan='Gold', Annual_Contract_ARR='1,250.50',
            Licensed_User_Seats='12', Next_Renewal='2027-09-01',
        )
        self.today = date(2026, 12, 1)

    def test_account_without_subscription(self):
        summary = views._derive_account_contract_summary(self.account, {}, {}, self.today)
        self.assertEqual(summary, dict(arr=1250.5, licensed_seats=12, status='Active',
                                      product='Demo', plan='Gold', next_renewal=date(2027, 9, 1)))

    def test_live_subscription_precedence(self):
        sub = SimpleNamespace(
            status='active', SuscriptionAmount=100, is_trial=False, SubscriptionPeriod='quarterly',
            Plan_Id=None, Base_Users=4, Additional_users=2, Addtionaluser_Id=SimpleNamespace(all=list),
            Last_Payment_Status='paid', Next_Renewal_Date=date(2026, 12, 15),
            Product_Id=None, Plan_Name='Silver',
        )
        result = views._derive_account_contract_summary(self.account, {7: [sub]}, {}, self.today)
        self.assertEqual((result['arr'], result['licensed_seats'], result['status']), (400, 6, 'Expiring'))

    def test_nested_customer_fields(self):
        def check_fields(fields):
            for name, field in fields.items():
                self.assertNotIn('password', name.lower())
                check_fields(getattr(getattr(field, 'child', field), 'fields', {}))
        for serializer in (AccountSerializers, AccountSerializerpartners, DocumentMasterSerializers,
                           AdditionallicenserequestSerializers, AddsubscriptionrequestSerializers,
                           Subscriptionserializers, AuditHistorySerializers, Invoiceserializers,
                           Renewalserializers):
            check_fields(serializer().fields)

    def test_audit_json_does_not_return_historical_credentials(self):
        snapshot = {'Created_By': {'password': 'dummy', 'name': 'Jane'},
                    'documents': [{'token': 'dummy', 'id': 4}]}
        audit = views.AuditHistory(Old_Data=snapshot, New_Data=snapshot)
        result = AuditHistorySerializers(audit).data
        for key in ('Old_Data', 'New_Data'):
            self.assertEqual(result[key], {'Created_By': {'name': 'Jane'}, 'documents': [{'id': 4}]})
        self.assertIn('password', snapshot['Created_By'])

    def test_renewal_list_read_does_not_create_records(self):
        view = views.renewallist()
        view.request = Request(APIRequestFactory().get('/', {'customer_id': 'ACC7'}))
        with patch.object(views.Account.objects, 'filter') as accounts, \
             patch.object(views.Renewal.objects, 'create') as create:
            self.assertIn('ACC7', str(view.get_queryset().query))
            accounts.assert_not_called()
            create.assert_not_called()

    def test_unknown_overview_id_never_uses_another_customer(self):
        request = Request(APIRequestFactory().get('/', {'customer_id': 'not-found'}))
        with patch.object(views.Account.objects, 'filter', return_value=views.Account.objects.none()):
            self.assertEqual(views.CustomerOverviewAnalyticsAPI().get(request).status_code, 404)

    def test_customer_date_filters_are_optional_and_inclusive(self):
        rows = views.AccountMeeting.objects.all()
        self.assertIs(views._customer_date_range(rows, {}, 'Created_Date__date'), rows)
        query = views._customer_date_range(
            rows, {'fromdate': '2026-12-01', 'todate': '2026-12-01'}, 'Created_Date__date'
        ).query
        self.assertEqual([item.lookup_name for item in query.where.children], ['gte', 'lte'])

    def test_inactive_customer_is_not_expiring(self):
        self.account.Account_Status = 'Inactive'
        self.account.Next_Renewal = '2026-12-15'
        summary = views._derive_account_contract_summary(self.account, {}, {}, self.today)
        self.assertEqual(summary['status'], 'Inactive')

    def test_customer_ticket_requires_linked_tenant(self):
        from .customer_tickets import TicketActions
        from rest_framework.test import force_authenticate
        request = APIRequestFactory().post('/', {
            'Account_Id': 7, 'Ticket_Name': 'Demo', 'Tenant_Id': 42,
        }, format='json')
        force_authenticate(request, user=SimpleNamespace(is_staff=True, Organization_Id=1))
        with patch('CRMSuperAdmin.customer_tickets.TicketManagement_I', return_value='TKM1'), \
             patch('CRMSuperAdmin.customer_tickets.linked_tenants') as linked:
            from tenant_management.models import TenantLifecycleProfile
            linked.return_value = TenantLifecycleProfile.objects.none()
            self.assertEqual(TicketActions.as_view()(request).status_code, 404)

    def test_missing_city(self):
        request = Request(APIRequestFactory().get('/'))
        self.assertEqual(views.AccountLocationByValue().get(request).status_code, 400)

    def test_filter_and_search(self):
        for view, params in [(views.AccountFilter, {'Industry': 'Retail'}),
                             (views.AccountSearch, {'search': 'Demo'})]:
            request = Request(APIRequestFactory().get('/', params))
            with patch.object(views, 'AccountSerializer') as serializer:
                serializer.return_value.data = []
                self.assertEqual(view().get(request).status_code, 200)
                query = str(serializer.call_args.args[0].query)
                self.assertIn('Is_Deleted', query)
                self.assertIn(next(iter(params.values())), query)

    def test_anonymous_requests_rejected(self):
        for view in (views.AccountLookupsAPI, views.CustomerAccountCRUD,
                     views.CustomerAccountSearch, views.PartnerCustomerAccountListWithPagination):
            response = view.as_view()(APIRequestFactory().get('/'))
            self.assertIn(response.status_code, (401, 403))

    def test_reminder_delivery_results(self):
        from .services import subscription_renewal_service as service
        sub = SimpleNamespace(Customer_Id=SimpleNamespace(Mail='test@example.com'),
                              Subscription_Id='SUB7', Organization_Id_id=None)
        with patch.object(service, 'resolve_subscription', return_value=sub), \
             patch.object(service, 'resolve_effective_renewal_date', return_value=self.today), \
             patch.object(service, 'EmailMultiAlternatives') as email, \
             patch.object(service.RenewalReminderLog.objects, 'create') as log:
            for channel, expected in [('email', 'sent'), ('both', 'partial'), ('in_app', 'failed')]:
                service.send_renewal_reminder(7, channel=channel, custom_body='Reminder')
                self.assertEqual(log.call_args.kwargs['Status'], expected)
            email.return_value.send.side_effect = ValueError('Offline')
            service.send_renewal_reminder(7, channel='both', custom_body='Reminder')
            self.assertEqual(log.call_args.kwargs['Status'], 'failed')
