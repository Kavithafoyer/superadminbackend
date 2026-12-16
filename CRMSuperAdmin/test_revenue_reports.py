from decimal import Decimal
from types import SimpleNamespace as Obj
from unittest.mock import patch

from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from . import revenue_reports as reports


class RevenueReportsTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.today = timezone.localdate()
        self.invoice = Obj(
            Invoice_Date=timezone.now(), InvoiceAmount=90, TaxAmount=9, NetAmount=99,
            Customer_Id_id=5, Customer_Id=Obj(Partner_Id_id=6),
            report_lines=[
                Obj(Product_Id=Obj(pk=i, Product_Name=str(i)), Item_Type=kind,
                    TotalAmount=55, TaxAmount=5)
                for i, kind in enumerate(("plan", "addon"), 1)
            ],
        )

    def request(self, view, **query):
        request = self.factory.get("/", query)
        force_authenticate(request, user=Obj(is_authenticated=True, is_superuser=True))
        return view.as_view()(request)

    def test_filters_and_permissions(self):
        for view in (reports.RevenueReportsDashboardAPI, reports.RevenueReportsBreakdownAPI):
            self.assertIn(view.as_view()(self.factory.get("/")).status_code, (401, 403))
            self.assertEqual(self.request(view, start_date="2025-04-02", end_date="2025-04-01").status_code, 400)
        self.assertEqual(self.request(reports.RevenueReportsBreakdownAPI, report_type="bad").status_code, 400)

    def test_rounding(self):
        self.assertEqual(sum(reports.allocate(Decimal("1.00"), [1, 1, 1])), 1)

    def test_dashboard(self):
        with patch.object(reports, "invoices", side_effect=[[self.invoice], []]):
            data = self.request(reports.RevenueReportsDashboardAPI).data["data"]
        self.assertEqual(data["kpis"]["total_revenue"]["amount"], 90)
        self.assertEqual(data["kpis"]["partner_revenue"]["amount"], 90)
        self.assertIsNone(data["kpis"]["total_revenue"]["growth_percentage"])
        self.assertEqual(data["kpis"]["addon_revenue"]["amount"], 45)

    def test_empty(self):
        with patch.object(reports, "invoices", return_value=[]):
            result = self.request(reports.RevenueReportsDashboardAPI)
        self.assertEqual(result.data["data"]["kpis"]["total_revenue"]["amount"], 0)

    def test_collection(self):
        self.invoice.receipts = [Obj(Payment_Date=self.today, paid_amount=30)]
        with patch.object(reports, "invoices", return_value=[self.invoice]):
            data = self.request(reports.RevenueReportsBreakdownAPI,
                                report_type="collection", product_id=2).data["data"]
        row, = data["results"]
        self.assertEqual(row["total"], 45)
        self.assertEqual(row["gross"], Decimal("49.50"))
        self.assertEqual(row["outstanding"], Decimal("34.50"))
        self.assertEqual(row["collected"], 15)

