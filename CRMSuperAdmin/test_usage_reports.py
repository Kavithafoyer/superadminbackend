from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import resolve
from openpyxl import load_workbook
from rest_framework.test import APIRequestFactory, force_authenticate

from . import usage_reports as reports


class AnalyticsReportTests(SimpleTestCase):
    def request(self, report, operation='', role='admin', **params):
        url = f'/test/superadmin/reports/{report}/{operation}'
        match = resolve(url)
        request = APIRequestFactory().get(url, params)
        if role:
            user = SimpleNamespace(is_authenticated=True, is_staff=False, is_superuser=role == 'admin')
            force_authenticate(request, user=user)
        return match.func(request, **match.kwargs)

    def test_permissions(self):
        for report in reports.REPORTS:
            for op in ('', 'filters/', 'export/'):
                self.assertIn(self.request(report, op, None).status_code, (401, 403))
                self.assertEqual(self.request(report, op, 'customer').status_code, 403)

    def test_validation(self):
        for params in (dict(from_date='2026-01-01'), dict(date_range='custom'),
                       dict(from_date='2026-02-01', to_date='2026-01-01'),
                       dict(date_range='invalid'), dict(product_id=-1), dict(format='exe'),
                       dict(unknown=1), dict(plan_id=1)):
            self.assertEqual(self.request('executive-dashboard', 'export/', **params).status_code, 400)

    @patch.object(reports, 'build')
    def test_subscription_customer_filter(self, build):
        build.return_value = dict(kpis=dict(active_subscriptions=1))
        for op in ('', 'export/'):
            response = self.request('subscription-revenue', op, customer_id='7', product_id='2', plan_id='3')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(build.call_args.args[1]['customer_id'], 7)
        self.assertEqual(self.request('subscription-revenue', customer_id='0').status_code, 400)
        self.assertEqual(self.request('product-wise-reports', customer_id='7').status_code, 400)

    @patch.object(reports, 'build')
    def test_report_dimensions(self, build):
        build.return_value = dict(kpis=dict(total=1))
        for report, key in [('product-wise-reports', 'plan_id'), ('addon-sales', 'customer_id'),
                            ('customer-growth-retention', 'customer_id')]:
            for op in ('', 'export/'):
                result = self.request(report, op, **{key: '7'})
                self.assertEqual(result.status_code, 200)
                self.assertEqual(build.call_args.args[1][key], 7)

    def test_ranges(self):
        today = date(2024, 2, 29)
        ranges = reports.periods(today)
        self.assertEqual(ranges['last_30_days'], today - timedelta(days=29))
        self.assertEqual(ranges['last_12_months'], date(2023, 3, 1))
        self.assertEqual(len(list(reports.months(ranges['last_12_months'], today))), 12)

    @patch.object(reports, 'filters')
    @patch.object(reports, 'build')
    def test_all_reports_and_downloads(self, build, filters):
        filters.return_value = dict(partners=[])
        build.return_value = dict(kpis=dict(amount=Decimal('12.50')), rows=[dict(name='=formula')])
        params = dict(from_date='2026-01-01', to_date='2026-01-31', partner_id='2')
        for report in reports.REPORTS:
            self.assertEqual(self.request(report, 'filters/').data['data'], filters.return_value)
            filters.assert_called_with(report)
            result = self.request(report, **params)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.data['data']['filters_applied']['partner_id'], 2)
            args = build.call_args
            for fmt, signature in [('csv', b'\xef\xbb\xbf'), ('xlsx', b'PK'), ('pdf', b'%PDF')]:
                response = self.request(report, 'export/', format=fmt, **params)
                self.assertEqual(build.call_args, args)
                self.assertTrue(response.content.startswith(signature))
                self.assertIn(report + '.' + fmt, response['Content-Disposition'])
                if fmt == 'csv':
                    self.assertIn(b"'=formula", response.content)
                if fmt == 'xlsx':
                    book = load_workbook(BytesIO(response.content))
                    field = next(row[2] for row in book.active.rows if row[0].value == 'rows')
                    self.assertEqual(field.data_type, 's')
                    self.assertEqual(field.value, '=formula')
                    book.close()

    def test_growth_and_renewals(self):
        start, end = date(2026, 1, 1), date(2026, 1, 31)
        p = dict(from_date=start, to_date=end)
        base = dict(customer=1, start=start-timedelta(days=10), end=start,
                    name='Product', plan='Plan', mrr=Decimal('10'), currency='INR',
                    trial=False, renewal=None)
        subs = [dict(base, id=1), dict(base, id=2, customer=2),
                dict(base, id=3, start=start+timedelta(days=1), end=None, renewal=1),
                dict(base, id=4, customer=3, start=end, end=None)]
        result = reports.growth(p, subs, [])
        self.assertEqual(result['kpis']['retention_rate'], 50)
        self.assertEqual(result['kpis']['new_customers'], 1)
        self.assertEqual(result['kpis']['churned_customers'], 1)
        self.assertEqual(result['cohorts'][0]['retention']['2026-01'], 100)
        summary = reports.subscription_summary(subs, start, end)
        self.assertEqual(summary['renewal_rate'], 50)
        self.assertEqual(summary['arr'], 240)
        self.assertIsNone(reports.subscription_summary([], start, end)['renewal_rate'])

    def test_billing_terms(self):
        for term, months in [('12 Months', 12), ('6 months', 6), ('1 Year', 12),
                             ('Monthly', 1), ('Quarterly', 3), ('Annual', 12), (None, 12)]:
            self.assertEqual(reports.billing_months(term, 'Annual'), months)

    def test_renewal_is_booked_before_coverage_starts(self):
        booked = date(2026, 12, 8)
        begins = date(2027, 1, 5)
        sub = dict(id=53, customer=45, product=9, name='Product', customer_name='Customer',
                   plan='Plan', start=begins, end=None, mrr=Decimal(120), trial=False,
                   renewal=51, booked=booked, next_renewal=None, transaction_type='Renewal',
                   amount=Decimal(120), currency='INR', status='active')
        for at, count, mrr in [(booked, 1, 0), (booked + timedelta(days=1), 0, 0), (begins, 0, 120)]:
            data = reports.subscription(dict(from_date=at, to_date=at), [sub], [])
            self.assertEqual(data['kpis']['renewals'], count)
            self.assertEqual(data['trend'][0]['renewals'], count)
            self.assertEqual(len(data['recent_subscriptions']), count)
            self.assertEqual(data['kpis']['mrr'], mrr)
