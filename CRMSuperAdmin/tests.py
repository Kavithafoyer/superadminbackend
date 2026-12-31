from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase
from django.urls import resolve, reverse
from rest_framework.test import APIRequestFactory, force_authenticate

from CRMSuperAdmin.DashboardService.customer_partner_kpi_service import (
    _build_customer_segmentation,
    _build_top_customers_by_arr,
    _build_top_partners_by_revenue,
)
from CRMSuperAdmin.DashboardService.revenue_subscription_analytics_service import (
    _build_plan_customer_distribution,
    _build_revenue_by_plan,
    _compute_subscription_revenue,
    _filtered_renewals_qs,
)
from CRMSuperAdmin.DashboardService.superadmin_dashboard_service import (
    _apply_account_scope,
    _compute_mrr_arr_from_subs,
    _compute_open_tickets,
    _format_inr,
    parse_dashboard_filters,
)
from CRMSuperAdmin.DashboardService.system_health_service import (
    _build_active_alerts,
    parse_system_health_filters,
)
from CRMSuperAdmin.services.customer_overview_service import (
    _compute_customer_health,
    _compute_usage_and_adoption,
    _compute_usage_trend,
    _count_open_critical_tickets,
    _get_customer_scope,
    parse_positive_int,
)
from CRMSuperAdmin.views import (
    BusinessOverviewDashboardAPI,
    CustomerKpiDashboardAPI,
    CustomerUsageHealthAnalyticsAPI,
    PartnerKpiDashboardAPI,
    Planlistwithoutpaginaton,
    ProductMasterLookupsAPIView,
    ProductPerformanceDashboardAPI,
    RevenueSubscriptionAnalyticsDashboardAPI,
    SystemHealthAlertsDashboardAPI,
    SystemHealthAPI,
)


class CustomerUsageHealthAnalyticsTests(SimpleTestCase):
    """Tests for CustomerUsageHealthAnalyticsAPI and customer_overview_service."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = CustomerUsageHealthAnalyticsAPI.as_view()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_url_resolves(self):
        url = reverse("customer-usage-health-analytics", kwargs={"tenant_name": "default"})
        self.assertEqual(url, "/default/superadmin/CustomerUsageHealthAnalytics/")
        match = resolve(url)
        self.assertEqual(match.func.view_class, CustomerUsageHealthAnalyticsAPI)

    def test_parse_positive_int_rejects_auto_generated_code_and_missing(self):
        with self.assertRaises(ValueError):
            parse_positive_int(None, "customer_id")
        with self.assertRaises(ValueError):
            parse_positive_int("", "customer_id")
        with self.assertRaises(ValueError):
            parse_positive_int("ACC000000001", "customer_id")
        with self.assertRaises(ValueError):
            parse_positive_int("0", "customer_id")
        self.assertEqual(parse_positive_int("42", "customer_id"), 42)

    def test_missing_customer_id_returns_400(self):
        request = self.factory.get("/default/superadmin/CustomerUsageHealthAnalytics/")
        force_authenticate(request, user=self.user)
        response = self.view(request, tenant_name="default")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.data["status"])

    def test_auto_generated_customer_code_rejected_with_400(self):
        request = self.factory.get(
            "/default/superadmin/CustomerUsageHealthAnalytics/",
            {"customer_id": "ACC000000001"},
        )
        force_authenticate(request, user=self.user)
        response = self.view(request, tenant_name="default")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.data["status"])
        self.assertIn("integer primary key", response.data["message"])

    @patch("CRMSuperAdmin.views.resolve_customer_account", return_value=None)
    def test_nonexistent_customer_pk_returns_404(self, mock_resolve):
        request = self.factory.get(
            "/default/superadmin/CustomerUsageHealthAnalytics/",
            {"customer_id": 999},
        )
        force_authenticate(request, user=self.user)
        response = self.view(request, tenant_name="default")
        mock_resolve.assert_called_once_with(999)
        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.data["status"])

    @patch("CRMSuperAdmin.views.build_customer_usage_health_overview")
    @patch("CRMSuperAdmin.views.resolve_customer_account")
    def test_valid_customer_pk_returns_200_payload(self, mock_resolve, mock_build):
        mock_resolve.return_value = SimpleNamespace(id=12, Account_Id="ACC000000012")
        expected_payload = {
            "customer_id": 12,
            "account_code": "ACC000000012",
            "customer_name": "Acme Academy",
            "product_id": None,
            "period_days": 30,
            "usage_and_adoption": {
                "active_users": {"label": "Active Users", "current": 142, "total": 150, "pct": 95},
                "logins": {"label": "Student Logins", "current": 2436, "total": 2800, "pct": 87},
                "key_modules_used": {"label": "Key Modules Used", "current": 6, "total": 10, "pct": 60},
            },
            "customer_health": {
                "score": 92,
                "status": "Healthy",
                "color": "emerald",
                "open_critical_tickets": 0,
                "checklist": [
                    {"key": "high_adoption", "label": "High Adoption", "passed": True},
                    {"key": "no_open_critical_tickets", "label": "No Open Critical Tickets", "passed": True},
                    {"key": "on_time_payments", "label": "On-time Payments", "passed": True},
                    {"key": "renewal_likely", "label": "Renewal Likely", "passed": True},
                ],
            },
            "usage_trend": {
                "title": "Usage Trend – Active Users",
                "growth_pct": 18,
                "direction": "up",
                "growth_label": "+18% vs. previous period",
                "max_val": 150,
                "monthly_data": [],
            },
        }
        mock_build.return_value = expected_payload

        request = self.factory.get(
            "/default/superadmin/CustomerUsageHealthAnalytics/",
            {"customer_id": 12},
        )
        force_authenticate(request, user=self.user)
        response = self.view(request, tenant_name="default")

        mock_resolve.assert_called_once_with(12)
        mock_build.assert_called_once()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["status"])
        self.assertEqual(response.data["data"]["customer_id"], 12)
        self.assertEqual(response.data["data"]["customer_health"]["score"], 92)

    @patch("CRMSuperAdmin.services.customer_overview_service.ModuleMaster")
    @patch("CRMSuperAdmin.services.customer_overview_service.PlanLimit")
    @patch("CRMSuperAdmin.services.customer_overview_service.UserActivity")
    def test_usage_and_adoption_calculations(self, mock_ua, mock_plan_limit, mock_module_master):
        account = SimpleNamespace(
            id=12,
            Product_Id=SimpleNamespace(Product_Code="EDUCATION", Product_Name="Pegatto Education"),
        )
        sub = SimpleNamespace(
            Plan_Id_id=5,
            Product_Id=SimpleNamespace(Product_Code="EDUCATION", Product_Name="Pegatto Education"),
        )
        inst = SimpleNamespace(id=3, product_type="education", Product_Id=sub.Product_Id)

        activity_qs = MagicMock()
        activity_qs.values.return_value.distinct.return_value.count.return_value = 120
        activity_qs.filter.return_value.count.return_value = 2400
        activity_qs.values_list.return_value = [
            ("login", {"module": "attendance"}),
            ("view_dashboard", {"module": "fees"}),
            ("export_report", {"module": "exams"}),
        ]
        mock_ua.objects.filter.return_value = activity_qs

        mock_plan_limit.objects.filter.return_value.filter.return_value.order_by.return_value.first.return_value = SimpleNamespace(
            Limit_Value=2800
        )

        mod_qs = MagicMock()
        matched_qs = MagicMock()
        matched_qs.exists.return_value = True
        matched_qs.count.return_value = 6
        mod_qs.filter.return_value = matched_qs
        mock_module_master.objects.filter.return_value = mod_qs

        result = _compute_usage_and_adoption(
            account=account,
            subscriptions=[sub],
            instances=[inst],
            licensed_seats=150,
            days=30,
        )

        self.assertEqual(result["active_users"], {"label": "Active Users", "current": 120, "total": 150, "pct": 80})
        self.assertEqual(result["logins"], {"label": "Student Logins", "current": 2400, "total": 2800, "pct": 86})
        self.assertEqual(result["key_modules_used"], {"label": "Key Modules Used", "current": 3, "total": 6, "pct": 50})

    @patch("CRMSuperAdmin.services.customer_overview_service.Cancelplans")
    @patch("CRMSuperAdmin.services.customer_overview_service.Payments")
    @patch("CRMSuperAdmin.services.customer_overview_service.Renewal")
    @patch("CRMSuperAdmin.services.customer_overview_service.Invoice")
    @patch("CRMSuperAdmin.services.customer_overview_service._count_open_critical_tickets")
    def test_customer_health_reflects_open_tickets_and_overdue_payments(
        self,
        mock_critical_tickets,
        mock_invoice,
        mock_renewal,
        mock_payments,
        mock_cancel,
    ):
        account = SimpleNamespace(id=12, Organization_Id_id=4, Organization_Name="Example")
        subs = MagicMock()
        subs.filter.return_value.exists.return_value = False
        invoices = mock_invoice.objects.filter.return_value
        invoices.filter.return_value.exists.return_value = False
        renewals = mock_renewal.objects.filter.return_value
        renewals.filter.return_value.exists.return_value = False
        history = renewals.order_by.return_value.values_list
        history.return_value = ["pending", "completed"]
        latest = mock_payments.objects.filter.return_value.order_by.return_value.first
        latest.return_value = SimpleNamespace(status="success")
        mock_cancel.objects.filter.return_value.exists.return_value = False
        mock_critical_tickets.return_value = 0

        def evaluate():
            return _compute_customer_health(account, subs, [object()], [object()])

        self.assertEqual(evaluate()["score"], 100)
        mock_critical_tickets.return_value = 2
        self.assertEqual(evaluate()["score"], 80)
        invoices.filter.return_value.exists.return_value = True
        self.assertEqual(evaluate()["score"], 45)
        self.assertEqual(evaluate()["status"], "At Risk")
        history.return_value = ["overdue"]
        mock_cancel.objects.filter.return_value.exists.return_value = True
        self.assertEqual(evaluate()["score"], 25)
        history.return_value = []
        self.assertEqual(evaluate()["score"], 25)
        latest.return_value = None
        invoices.filter.return_value.exists.return_value = False
        subs.exists.return_value = False
        account.Organization_Name = None
        mock_critical_tickets.return_value = 0
        history.return_value = ["completed"]
        partial = evaluate()
        self.assertEqual(partial["available_weight"], 55)
        self.assertEqual(partial["score"], 55)
        self.assertEqual(partial["status"], "Needs Attention")
        history.return_value = []
        self.assertEqual(_compute_customer_health(account, subs, [object()], [])["score"], 25)
        missing = _compute_customer_health(account, subs, [], [])
        self.assertIsNone(missing["score"])
        self.assertTrue(all(item["passed"] is None for item in missing["checklist"]))

    def test_zero_activity_preserves_business_health(self):
        from CRMSuperAdmin.services import customer_overview_service as service

        account = SimpleNamespace(id=1, Account_Id="A1", Organization_Name="Example")
        scope = dict(all_subscriptions=MagicMock(), active_subscriptions=[], instances=[],
                     licensed_seats=0, licenses=[], profile_assignments=[])
        with patch.object(service, "_get_customer_scope", return_value=scope), \
             patch.object(service, "_compute_usage_and_adoption", return_value={"active_users": {"current": 0}}), \
             patch.object(service, "_compute_usage_trend", return_value={}), \
             patch.object(service, "_compute_customer_health", return_value={"score": 80}) as health:
            result = service.build_customer_usage_health_overview(account)
        self.assertEqual(result["customer_health"]["score"], 80)
        self.assertNotIn("usage_data", health.call_args.kwargs)

    @patch("CRMSuperAdmin.services.customer_overview_service.UserActivity")
    def test_usage_trend_returns_12_months_and_growth(self, mock_ua):
        inst = SimpleNamespace(id=3)
        trend_qs = MagicMock()
        trend_qs.annotate.return_value.values.return_value.annotate.return_value.order_by.return_value = []
        cur_qs = MagicMock()
        cur_qs.values.return_value.distinct.return_value.count.return_value = 118
        prev_qs = MagicMock()
        prev_qs.values.return_value.distinct.return_value.count.return_value = 100
        mock_ua.objects.filter.side_effect = [trend_qs, cur_qs, prev_qs]

        trend = _compute_usage_trend(instances=[inst], licensed_seats=150, days=30, months=12)
        self.assertEqual(len(trend["monthly_data"]), 12)
        self.assertEqual(trend["growth_pct"], 18)
        self.assertEqual(trend["growth_label"], "+18% vs. previous period")
        self.assertEqual(trend["max_val"], 150)

    @patch("CRMSuperAdmin.services.customer_overview_service.TicketManagement")
    def test_open_critical_tickets_uses_icontains_filters(self, mock_ticket_mgmt):
        account = SimpleNamespace(id=12, Organization_Id_id=4)
        inst = SimpleNamespace(id=3, Instance_Request_No="INS-001", Domain_Name="acme.pegatto.com", Database_Name="acme_db")

        ticket_qs = MagicMock()
        ticket_qs.exclude.return_value = ticket_qs
        ticket_qs.count.return_value = 1
        mock_ticket_mgmt.objects.filter.return_value = ticket_qs

        count = _count_open_critical_tickets(account, [inst])
        self.assertEqual(count, 1)
        filter_kwargs = mock_ticket_mgmt.objects.filter.call_args.kwargs
        self.assertEqual(filter_kwargs["Priority__icontains"], "critical")
        exclude_calls = [c.kwargs for c in ticket_qs.exclude.call_args_list]
        self.assertIn({"Ticket_Status__icontains": "fixed"}, exclude_calls)
        self.assertIn({"Ticket_Status__icontains": "closed"}, exclude_calls)
        self.assertIn({"Ticket_Status__icontains": "resolved"}, exclude_calls)

    @patch("CRMSuperAdmin.services.customer_overview_service.Instance_Creation")
    @patch("CRMSuperAdmin.services.customer_overview_service.Subscriptions")
    def test_customer_scope_uses_icontains_and_excludes_inactive(self, mock_subs, mock_inst):
        account = SimpleNamespace(id=12)
        subs_qs = MagicMock()
        active_chain = MagicMock()
        active_chain.exclude.return_value = []
        subs_qs.filter.return_value = active_chain
        subs_qs.__iter__.return_value = iter([])
        mock_subs.objects.select_related.return_value.prefetch_related.return_value.filter.return_value.exclude.return_value = subs_qs
        mock_inst.objects.select_related.return_value.filter.return_value = []

        _get_customer_scope(account)
        active_chain.exclude.assert_called_once_with(status__icontains="inactive")


class SuperAdminDashboardAPITests(SimpleTestCase):
    """Tests for BusinessOverviewDashboardAPI, SystemHealthAPI, and ProductPerformanceDashboardAPI."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_dashboard_urls_resolve(self):
        cases = [
            ("business-overview-dashboard", "/default/superadmin/BusinessOverviewDashboardAPI/", BusinessOverviewDashboardAPI),
            ("system-health-api", "/default/superadmin/SystemHealthAPI/", SystemHealthAPI),
            ("product-performance-dashboard", "/default/superadmin/ProductPerformanceDashboardAPI/", ProductPerformanceDashboardAPI),
        ]
        for name, expected_path, view_cls in cases:
            url = reverse(name, kwargs={"tenant_name": "default"})
            self.assertEqual(url, expected_path)
            self.assertEqual(resolve(url).func.view_class, view_cls)

    def test_parse_dashboard_filters_enforces_pk_ids_and_validates_params(self):
        filters = parse_dashboard_filters(
            {
                "date_range": "last_30_days",
                "product_id": "5",
                "partner_id": "9",
                "country": "India",
                "customer_type": "partner",
            }
        )
        self.assertEqual(filters["product_id"], 5)
        self.assertEqual(filters["partner_id"], 9)
        self.assertEqual(filters["country"], "India")
        self.assertEqual(filters["customer_type"], "partner")

        with self.assertRaises(ValueError):
            parse_dashboard_filters({"product_id": "EDU-001"})
        with self.assertRaises(ValueError):
            parse_dashboard_filters({"partner_id": "PAR000000001"})
        with self.assertRaises(ValueError):
            parse_dashboard_filters({"customer_type": "invalid_type"})

    def test_apply_account_scope_uses_icontains_for_country(self):
        qs = MagicMock()
        qs.filter.return_value = qs
        filters = parse_dashboard_filters({"country": "India", "product_id": "2", "partner_id": "7", "customer_type": "partner"})
        _apply_account_scope(qs, filters)
        filter_calls = [c.kwargs for c in qs.filter.call_args_list]
        self.assertIn({"Product_Id_id": 2}, filter_calls)
        self.assertIn({"Partner_Id_id": 7}, filter_calls)
        self.assertIn({"Country__icontains": "India"}, filter_calls)
        self.assertIn({"Partner_Id__isnull": False}, filter_calls)

    @patch("CRMSuperAdmin.DashboardService.superadmin_dashboard_service.TicketManagement")
    def test_open_tickets_excludes_closed_via_icontains(self, mock_ticket):
        qs = MagicMock()
        qs.exclude.return_value = qs
        qs.count.return_value = 14
        mock_ticket.objects.filter.return_value = qs

        filters = parse_dashboard_filters({})
        self.assertEqual(_compute_open_tickets(filters), 14)
        exclude_calls = [c.kwargs for c in qs.exclude.call_args_list]
        self.assertIn({"Ticket_Status__icontains": "fixed"}, exclude_calls)
        self.assertIn({"Ticket_Status__icontains": "closed"}, exclude_calls)
        self.assertIn({"Ticket_Status__icontains": "resolved"}, exclude_calls)

    def test_mrr_arr_normalizes_monthly_and_yearly_subscriptions(self):
        monthly_sub = SimpleNamespace(SuscriptionAmount=100000, SubscriptionPeriod="monthly", Plan_Id=None)
        yearly_sub = SimpleNamespace(SuscriptionAmount=1200000, SubscriptionPeriod="yearly", Plan_Id=None)
        mrr, arr = _compute_mrr_arr_from_subs([monthly_sub, yearly_sub])
        self.assertEqual(mrr, 200000.0)
        self.assertEqual(arr, 2400000.0)
        self.assertEqual(_format_inr(6680000), "₹ 66.8 L")
        self.assertEqual(_format_inr(80200000), "₹ 8.02 Cr")

    @patch("CRMSuperAdmin.views.build_business_overview_dashboard")
    def test_business_overview_api_returns_200_and_rejects_bad_pk(self, mock_build):
        view = BusinessOverviewDashboardAPI.as_view()
        mock_build.return_value = {"kpis": {"total_registered_tenants": {"value": 10}}}

        bad_req = self.factory.get("/default/superadmin/BusinessOverviewDashboardAPI/", {"product_id": "CRM-01"})
        force_authenticate(bad_req, user=self.user)
        bad_resp = view(bad_req, tenant_name="default")
        self.assertEqual(bad_resp.status_code, 400)
        self.assertFalse(bad_resp.data["status"])

        ok_req = self.factory.get("/default/superadmin/BusinessOverviewDashboardAPI/", {"product_id": 3, "partner_id": 4})
        force_authenticate(ok_req, user=self.user)
        ok_resp = view(ok_req, tenant_name="default")
        self.assertEqual(ok_resp.status_code, 200)
        self.assertTrue(ok_resp.data["status"])
        self.assertEqual(mock_build.call_args[0][0]["product_id"], 3)
        self.assertEqual(mock_build.call_args[0][0]["partner_id"], 4)

    @patch("CRMSuperAdmin.views.build_product_performance_dashboard")
    def test_product_performance_api_returns_200(self, mock_build):
        view = ProductPerformanceDashboardAPI.as_view()
        mock_build.return_value = {"product_summary_table": {"rows": [], "totals": {}}}

        req = self.factory.get("/default/superadmin/ProductPerformanceDashboardAPI/", {"date_range": "last_90_days"})
        force_authenticate(req, user=self.user)
        resp = view(req, tenant_name="default")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data["status"])

    @patch("CRMSuperAdmin.views.get_system_health")
    def test_system_health_api_returns_200(self, mock_health):
        view = SystemHealthAPI.as_view()
        mock_health.return_value = {"last_updated": "2026-11-25T16:00:00Z", "services": []}

        req = self.factory.get("/default/superadmin/SystemHealthAPI/")
        force_authenticate(req, user=self.user)
        resp = view(req, tenant_name="default")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data["status"])


class CustomerAndPartnerKpiAPITests(SimpleTestCase):
    """Tests for CustomerKpiDashboardAPI and PartnerKpiDashboardAPI."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_customer_and_partner_kpi_urls_resolve(self):
        c_url = reverse("customer-kpi-dashboard", kwargs={"tenant_name": "default"})
        p_url = reverse("partner-kpi-dashboard", kwargs={"tenant_name": "default"})
        self.assertEqual(c_url, "/default/superadmin/CustomerKpiDashboardAPI/")
        self.assertEqual(p_url, "/default/superadmin/PartnerKpiDashboardAPI/")
        self.assertEqual(resolve(c_url).func.view_class, CustomerKpiDashboardAPI)
        self.assertEqual(resolve(p_url).func.view_class, PartnerKpiDashboardAPI)

    def test_partner_type_filter_parsed_and_applied_with_icontains(self):
        qs = MagicMock()
        qs.filter.return_value = qs
        filters = parse_dashboard_filters({"partner_type": "Gold", "product_id": 2})
        self.assertEqual(filters["partner_type"], "Gold")
        _apply_account_scope(qs, filters)
        self.assertTrue(qs.filter.called)

    def test_customer_segmentation_percentages_sum_correctly(self):
        core = {
            "total_tenants": 100,
            "free_core_tenants": 60,
            "paying_tenants": 10,
            "trial_tenants": 5,
        }
        seg = _build_customer_segmentation(core)
        self.assertEqual(seg["total_customers"], 100)
        by_key = {s["key"]: s for s in seg["segments"]}
        self.assertEqual(by_key["free_core"]["pct"], 60.0)
        self.assertEqual(by_key["paying"]["pct"], 10.0)
        self.assertEqual(by_key["trial"]["pct"], 5.0)
        self.assertEqual(by_key["inactive"]["count"], 25)
        self.assertEqual(by_key["inactive"]["pct"], 25.0)

    def test_top_customers_by_arr_orders_and_returns_pk(self):
        filters = parse_dashboard_filters({})
        acc1 = SimpleNamespace(id=101, Organization_Name="Euro Textiles", Organization_Id=None, Contact_Name="A", Product_Id=SimpleNamespace(id=1, Product_Name="CRM", Product_Code="CRM"))
        acc2 = SimpleNamespace(id=102, Organization_Name="Knowledge School", Organization_Id=None, Contact_Name="B", Product_Id=SimpleNamespace(id=2, Product_Name="Education", Product_Code="EDU"))
        sub1 = SimpleNamespace(Customer_Id_id=101, Customer_Id=acc1, Product_Id=acc1.Product_Id, Plan_Id=None, SuscriptionAmount=300000, SubscriptionPeriod="monthly", Created_Date=filters["prev_end_dt"])
        sub2 = SimpleNamespace(Customer_Id_id=102, Customer_Id=acc2, Product_Id=acc2.Product_Id, Plan_Id=None, SuscriptionAmount=2800000, SubscriptionPeriod="yearly", Created_Date=filters["end_dt"])

        subs_qs = MagicMock()
        subs_qs.filter.return_value.exclude.return_value.filter.return_value.select_related.return_value = [sub1, sub2]
        rows = _build_top_customers_by_arr({"subs_qs": subs_qs}, filters, limit=5)

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["customer_id"], 101)
        self.assertEqual(rows[0]["arr"], 3600000.0)
        self.assertEqual(rows[0]["arr_formatted"], "₹ 36.0 L")
        self.assertEqual(rows[1]["customer_id"], 102)
        self.assertEqual(rows[1]["growth_yoy_pct"], 100)

    @patch("CRMSuperAdmin.DashboardService.customer_partner_kpi_service.Account")
    def test_top_partners_by_revenue_contribution(self, mock_account):
        filters = parse_dashboard_filters({})
        p1 = SimpleNamespace(id=11, Trade_Name="Vyabi Solutions", Legal_Name="Vyabi", Tier="Gold", Partner_Type="Reseller")
        p2 = SimpleNamespace(id=12, Trade_Name="Calsoft Systems", Legal_Name="Calsoft", Tier="Silver", Partner_Type="Reseller")

        mock_account.objects.filter.return_value.values.return_value.annotate.return_value.values_list.return_value = [
            (11, 46),
            (12, 24),
        ]
        sub1 = SimpleNamespace(Customer_Id=SimpleNamespace(Partner_Id_id=11), SuscriptionAmount=3000000, SubscriptionPeriod="yearly", Plan_Id=None)
        sub2 = SimpleNamespace(Customer_Id=SimpleNamespace(Partner_Id_id=12), SuscriptionAmount=1000000, SubscriptionPeriod="yearly", Plan_Id=None)

        subs_qs = MagicMock()
        subs_qs.filter.return_value.exclude.return_value.filter.return_value.select_related.return_value = [sub1, sub2]

        rows = _build_top_partners_by_revenue([p1, p2], {"subs_qs": subs_qs}, filters, limit=5)
        self.assertEqual(rows[0]["partner_id"], 11)
        self.assertEqual(rows[0]["partner_type"], "Gold")
        self.assertEqual(rows[0]["contribution_pct"], 75.0)
        self.assertEqual(rows[1]["partner_id"], 12)
        self.assertEqual(rows[1]["contribution_pct"], 25.0)

    @patch("CRMSuperAdmin.views.build_partner_kpi_dashboard")
    @patch("CRMSuperAdmin.views.build_customer_kpi_dashboard")
    def test_customer_and_partner_kpi_views_return_200(self, mock_cust, mock_part):
        mock_cust.return_value = {"customer_kpis": {"total_customers": {"value": 100}}}
        mock_part.return_value = {"partner_kpis": {"total_partners": {"value": 25}}}

        c_req = self.factory.get("/default/superadmin/CustomerKpiDashboardAPI/", {"product_id": 1, "partner_type": "Gold"})
        force_authenticate(c_req, user=self.user)
        c_resp = CustomerKpiDashboardAPI.as_view()(c_req, tenant_name="default")
        self.assertEqual(c_resp.status_code, 200)
        self.assertTrue(c_resp.data["status"])

        p_req = self.factory.get("/default/superadmin/PartnerKpiDashboardAPI/", {"partner_type": "Silver"})
        force_authenticate(p_req, user=self.user)
        p_resp = PartnerKpiDashboardAPI.as_view()(p_req, tenant_name="default")
        self.assertEqual(p_resp.status_code, 200)
        self.assertTrue(p_resp.data["status"])


class RevenueSubscriptionAnalyticsAPITests(SimpleTestCase):
    """Tests for RevenueSubscriptionAnalyticsDashboardAPI."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_revenue_subscription_url_resolves(self):
        url = reverse("revenue-subscription-analytics-dashboard", kwargs={"tenant_name": "default"})
        self.assertEqual(url, "/default/superadmin/RevenueSubscriptionAnalyticsDashboardAPI/")
        self.assertEqual(resolve(url).func.view_class, RevenueSubscriptionAnalyticsDashboardAPI)

    @patch("CRMSuperAdmin.DashboardService.revenue_subscription_analytics_service.InvoiceLineItem")
    def test_subscription_revenue_uses_icontains_and_excludes_addon(self, mock_line_item):
        filters = parse_dashboard_filters({"country": "India", "product_id": 2})
        chain = MagicMock()
        chain.exclude.return_value = chain
        chain.filter.return_value = chain
        chain.aggregate.return_value = {"total": 67800000.0}
        mock_line_item.objects.filter.return_value = chain

        total = _compute_subscription_revenue(filters, filters["start_dt"], filters["end_dt"])
        self.assertEqual(total, 67800000.0)
        self.assertEqual(mock_line_item.objects.filter.call_args.kwargs["Invoice_Id__Payment_Status__icontains"], "paid")
        chain.exclude.assert_called_once_with(Item_Type__icontains="addon")

    @patch("CRMSuperAdmin.DashboardService.revenue_subscription_analytics_service.Renewal")
    def test_filtered_renewals_uses_icontains(self, mock_renewal):
        qs = MagicMock()
        qs.filter.return_value = qs
        mock_renewal.objects.filter.return_value = qs
        filters = parse_dashboard_filters({"country": "India", "partner_type": "Gold", "product_id": 4})

        _filtered_renewals_qs(filters)
        calls = [c.kwargs for c in qs.filter.call_args_list]
        self.assertIn({"Product_Id_id": 4}, calls)
        self.assertIn({"Customer_Id__Country__icontains": "India"}, calls)

    def test_revenue_by_subscription_plan_groups_and_calculates_pct(self):
        filters = parse_dashboard_filters({})
        sub_pro = SimpleNamespace(Plan_Id_id=1, Plan_Id=SimpleNamespace(Plan_Name="Professional", billing_cycle="yearly"), Plan_Name="Professional", is_trial=False, SuscriptionAmount=600000, SubscriptionPeriod="yearly")
        sub_basic = SimpleNamespace(Plan_Id_id=2, Plan_Id=SimpleNamespace(Plan_Name="Basic", billing_cycle="yearly"), Plan_Name="Basic", is_trial=False, SuscriptionAmount=400000, SubscriptionPeriod="yearly")
        sub_free = SimpleNamespace(Plan_Id_id=3, Plan_Id=SimpleNamespace(Plan_Name="Free Core (Non-paid)", billing_cycle="monthly"), Plan_Name="Free Core (Non-paid)", is_trial=False, SuscriptionAmount=0, SubscriptionPeriod="monthly")

        subs_qs = MagicMock()
        subs_qs.filter.return_value.exclude.return_value.filter.return_value.select_related.return_value = [sub_pro, sub_basic, sub_free]

        result = _build_revenue_by_plan(subs_qs, filters["end_dt"])
        self.assertEqual(result["total_revenue"], 1000000.0)
        by_name = {s["plan_name"]: s for s in result["segments"]}
        self.assertEqual(by_name["Professional"]["pct"], 60.0)
        self.assertEqual(by_name["Basic"]["pct"], 40.0)
        self.assertEqual(by_name["Free Core (Non-paid)"]["pct"], 0.0)

    @patch("CRMSuperAdmin.views.build_revenue_subscription_analytics_dashboard")
    def test_revenue_subscription_api_view_returns_200_and_validates_pk(self, mock_build):
        view = RevenueSubscriptionAnalyticsDashboardAPI.as_view()
        mock_build.return_value = {"kpis": {"total_revenue": {"value": 80200000.0}}}

        bad_req = self.factory.get("/default/superadmin/RevenueSubscriptionAnalyticsDashboardAPI/", {"product_id": "PRO-01"})
        force_authenticate(bad_req, user=self.user)
        self.assertEqual(view(bad_req, tenant_name="default").status_code, 400)

        ok_req = self.factory.get("/default/superadmin/RevenueSubscriptionAnalyticsDashboardAPI/", {"product_id": 1, "partner_id": 2})
        force_authenticate(ok_req, user=self.user)
        ok_resp = view(ok_req, tenant_name="default")
        self.assertEqual(ok_resp.status_code, 200)
        self.assertTrue(ok_resp.data["status"])

    def test_from_and_to_date_without_date_range_switches_to_custom(self):
        filters = parse_dashboard_filters({"from_date": "2026-11-01", "to_date": "2026-11-26"})
        self.assertEqual(filters["date_range"], "custom")
        self.assertEqual(str(filters["start_date"]), "2026-11-01")
        self.assertEqual(str(filters["end_date"]), "2026-11-26")

    def test_plan_customer_distribution_deduplicates_plan_id(self):
        filters = parse_dashboard_filters({})
        plan_obj = SimpleNamespace(Plan_Name="Premiumlan")
        s1 = SimpleNamespace(Plan_Id_id=2, Plan_Id=plan_obj, Plan_Name="Premiumlan", Customer_Id_id=10)
        s2 = SimpleNamespace(Plan_Id_id=2, Plan_Id=plan_obj, Plan_Name="", Customer_Id_id=11)
        s3 = SimpleNamespace(Plan_Id_id=2, Plan_Id=plan_obj, Plan_Name=None, Customer_Id_id=10)

        subs_qs = MagicMock()
        subs_qs.filter.return_value.exclude.return_value.filter.return_value.select_related.return_value = [s1, s2, s3]

        dist = _build_plan_customer_distribution(subs_qs, filters["end_dt"])
        self.assertEqual(dist["total_active_tenants"], 2)
        self.assertEqual(len(dist["segments"]), 1)
        self.assertEqual(dist["segments"][0]["plan_id"], 2)
        self.assertEqual(dist["segments"][0]["customers_count"], 2)

    @patch("CRMSuperAdmin.views.build_partner_kpi_dashboard")
    @patch("CRMSuperAdmin.views.build_customer_kpi_dashboard")
    @patch("CRMSuperAdmin.views.build_product_performance_dashboard")
    @patch("CRMSuperAdmin.views.build_business_overview_dashboard")
    def test_custom_from_to_date_works_across_all_four_dashboard_apis(
        self, mock_biz, mock_prod, mock_cust, mock_part
    ):
        mock_biz.return_value = {}
        mock_prod.return_value = {}
        mock_cust.return_value = {}
        mock_part.return_value = {}

        params = {
            "date_range": "last_12_months",
            "from_date": "2026-11-01",
            "to_date": "2026-11-26",
        }
        endpoints = [
            ("/default/superadmin/BusinessOverviewDashboardAPI/", BusinessOverviewDashboardAPI.as_view(), mock_biz),
            ("/default/superadmin/ProductPerformanceDashboardAPI/", ProductPerformanceDashboardAPI.as_view(), mock_prod),
            ("/default/superadmin/CustomerKpiDashboardAPI/", CustomerKpiDashboardAPI.as_view(), mock_cust),
            ("/default/superadmin/PartnerKpiDashboardAPI/", PartnerKpiDashboardAPI.as_view(), mock_part),
        ]
        for path, view_fn, mock_builder in endpoints:
            req = self.factory.get(path, params)
            force_authenticate(req, user=self.user)
            resp = view_fn(req, tenant_name="default")
            self.assertEqual(resp.status_code, 200)
            passed_filters = mock_builder.call_args[0][0]
            self.assertEqual(passed_filters["date_range"], "custom")
            self.assertEqual(str(passed_filters["start_date"]), "2026-11-01")
            self.assertEqual(str(passed_filters["end_date"]), "2026-11-26")


class SystemHealthAlertsDashboardAPITests(SimpleTestCase):
    """Tests for SystemHealthAlertsDashboardAPI."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_system_health_alerts_url_resolves(self):
        url = reverse("system-health-alerts-dashboard", kwargs={"tenant_name": "default"})
        self.assertEqual(url, "/default/superadmin/SystemHealthAlertsDashboardAPI/")
        self.assertEqual(resolve(url).func.view_class, SystemHealthAlertsDashboardAPI)

    def test_parse_system_health_filters_defaults_30d_and_accepts_custom_dates(self):
        default_f = parse_system_health_filters({})
        self.assertEqual(default_f["date_range"], "last_30_days")

        custom_f = parse_system_health_filters(
            {"from_date": "2026-11-01", "to_date": "2026-11-26", "service_name": "postgres", "status": "healthy", "severity": "low"}
        )
        self.assertEqual(custom_f["date_range"], "custom")
        self.assertEqual(custom_f["service_name"], "postgres")
        self.assertEqual(custom_f["status"], "healthy")
        self.assertEqual(custom_f["severity"], "low")

    @patch("CRMSuperAdmin.DashboardService.system_health_service.TenantProvisioningJob")
    @patch("CRMSuperAdmin.DashboardService.system_health_service.TicketManagement")
    def test_active_alerts_uses_icontains_and_includes_degraded_services(self, mock_ticket, mock_prov):
        ticket_qs = MagicMock()
        ticket_qs.exclude.return_value = ticket_qs
        ticket_qs.order_by.return_value = []
        mock_ticket.objects.filter.return_value = ticket_qs

        mock_prov.objects.filter.return_value.order_by.return_value = []

        filters = parse_system_health_filters({"service_name": "Email", "severity": "Medium"})
        services = [
            {
                "id": 7,
                "service_name": "Email / Notification Service",
                "status": "Degraded",
                "api_error_rate_pct": 2.4,
                "avg_latency_ms": 415,
                "last_heartbeat": "2026-11-26T10:00:00Z",
                "queue_backlog": None,
            },
            {
                "id": 3,
                "service_name": "Database (PostgreSQL)",
                "status": "Healthy",
                "api_error_rate_pct": 0.0,
                "avg_latency_ms": 12,
                "last_heartbeat": "2026-11-26T10:00:00Z",
                "queue_backlog": 0,
            },
        ]
        alerts = _build_active_alerts(services, filters)
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["service_name"], "Email / Notification Service")
        self.assertEqual(alerts[0]["severity"], "Medium")
        self.assertEqual(mock_ticket.objects.filter.call_args.kwargs["Priority__icontains"], "critical")
        self.assertEqual(mock_prov.objects.filter.call_args.kwargs["status__icontains"], "fail")

    @patch("CRMSuperAdmin.views.build_system_health_alerts_dashboard")
    def test_system_health_alerts_view_returns_200(self, mock_build):
        view = SystemHealthAlertsDashboardAPI.as_view()
        mock_build.return_value = {"kpis": {"total_services": 9}}

        req = self.factory.get(
            "/default/superadmin/SystemHealthAlertsDashboardAPI/",
            {"from_date": "2026-11-01", "to_date": "2026-11-26", "service_name": "Celery"},
        )
        force_authenticate(req, user=self.user)
        resp = view(req, tenant_name="default")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data["status"])
        self.assertEqual(mock_build.call_args[0][0]["date_range"], "custom")
        self.assertEqual(mock_build.call_args[0][0]["service_name"], "Celery")


class PlanByEditionListAPITests(SimpleTestCase):
    """Tests for Planlistwithoutpaginaton API filtering by ProductEdition_id."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_plan_list_without_pagination_url_resolves(self):
        url = reverse("plan-list-without-pagination", kwargs={"tenant_name": "default"})
        self.assertEqual(url, "/default/superadmin/Planlistwithoutpaginaton/")
        self.assertEqual(resolve(url).func.view_class, Planlistwithoutpaginaton)

    @patch("CRMSuperAdmin.views.Planserializer")
    @patch("CRMSuperAdmin.views.filter_by_product", side_effect=lambda qs, req: qs)
    @patch("CRMSuperAdmin.views.Plan")
    def test_filters_by_edition_pk_id_and_icontains_string(self, mock_plan, mock_filter_prod, mock_ser):
        view = Planlistwithoutpaginaton.as_view()
        base_qs = MagicMock()
        base_qs.filter.return_value = base_qs
        base_qs.order_by.return_value = []
        mock_plan.objects.filter.return_value = base_qs
        mock_ser.return_value.data = [{"id": 1, "Plan_Name": "Starter", "ProductEdition_id": 5}]

        # 1. Numeric PK id
        req_pk = self.factory.get("/default/superadmin/Planlistwithoutpaginaton/", {"ProductEdition_id": "5"})
        force_authenticate(req_pk, user=self.user)
        resp_pk = view(req_pk, tenant_name="default")
        self.assertEqual(resp_pk.status_code, 200)
        base_qs.filter.assert_called_with(ProductEdition_id_id=5)

        # 2. String fallback via icontains
        base_qs.filter.reset_mock()
        req_str = self.factory.get("/default/superadmin/Planlistwithoutpaginaton/", {"edition": "Enterprise"})
        force_authenticate(req_str, user=self.user)
        resp_str = view(req_str, tenant_name="default")
        self.assertEqual(resp_str.status_code, 200)
        self.assertTrue(base_qs.filter.called)


class ProductMasterLookupsAPITests(SimpleTestCase):
    """Tests for ProductMasterLookupsAPIView returning ProductCategory name."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    @patch("CRMSuperAdmin.views.ProductMaster")
    def test_lookups_include_category_name_from_product_category(self, mock_pm):
        import json

        cat = SimpleNamespace(id=3, Category_Name="Business Suite")
        p1 = SimpleNamespace(
            id=1,
            Product_Code="CRM",
            Product_Name="Pegatto CRM",
            Category_id_id=3,
            Category_id=cat,
            Category="Legacy",
        )
        p2 = SimpleNamespace(
            id=2,
            Product_Code="EDU",
            Product_Name="Pegatto Education",
            Category_id_id=None,
            Category_id=None,
            Category="Education",
        )
        qs = MagicMock()
        qs.filter.return_value = qs
        qs.order_by.return_value = [p1, p2]
        mock_pm.objects.select_related.return_value = qs

        req = self.factory.get("/default/superadmin/ProductMasterLookups/")
        force_authenticate(req, user=self.user)
        resp = ProductMasterLookupsAPIView.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["count"], 2)
        self.assertEqual(body["results"][0]["Category_id"], 3)
        self.assertEqual(body["results"][0]["Category_Name"], "Business Suite")
        self.assertEqual(body["results"][0]["Category"], "Business Suite")
        self.assertEqual(body["results"][1]["Category_id"], None)
        self.assertEqual(body["results"][1]["Category_Name"], "Education")


class LicenseEntitlementManagementTests(SimpleTestCase):
    """Tests for LicenseMaster, LicenseEntitlement, LicenseAssignment, LicenseRenewal CRUD, Filter, Action & KPI APIs."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_license_urls_resolve(self):
        from CRMSuperAdmin.views import (
            LicenseActionAPI,
            LicenseAssignmentCRUD,
            LicenseEntitlementCRUD,
            LicenseEntitlementKPIAPI,
            LicenseLookupsAPI,
            LicenseMasterCRUD,
            LicenseMasterExportAPI,
            LicenseMasterFilter,
            LicenseMasterKPIAPI,
            LicenseMasterListwithPagination,
            LicenseMasterSearch,
            LicenseMasterlistwithoutpaginaton,
            LicenseRenewalCRUD,
            LicenseUsageComplianceAPI,
        )

        cases = [
            ("license-master-crud", LicenseMasterCRUD),
            ("license-master-list-paginated", LicenseMasterListwithPagination),
            ("license-master-search", LicenseMasterSearch),
            ("license-master-list-without-pagination", LicenseMasterlistwithoutpaginaton),
            ("license-master-filter", LicenseMasterFilter),
            ("license-master-kpi", LicenseMasterKPIAPI),
            ("license-action", LicenseActionAPI),
            ("license-usage-compliance", LicenseUsageComplianceAPI),
            ("license-lookups", LicenseLookupsAPI),
            ("license-master-export", LicenseMasterExportAPI),
            ("license-entitlement-crud", LicenseEntitlementCRUD),
            ("license-entitlement-kpi", LicenseEntitlementKPIAPI),
            ("license-assignment-crud", LicenseAssignmentCRUD),
            ("license-renewal-crud", LicenseRenewalCRUD),
        ]
        for name, view_cls in cases:
            url = reverse(name, kwargs={"tenant_name": "default"})
            self.assertEqual(resolve(url).func.view_class, view_cls)

    def test_apply_license_scope_uses_icontains_not_iexact(self):
        from CRMSuperAdmin.views import _apply_license_scope

        qs = MagicMock()
        qs.filter.return_value = qs

        _apply_license_scope(
            qs,
            {
                "Product": "CRM",
                "Plan_Edition": "Professional",
                "Status": "Active",
                "Customer_Id": "Euro Textiles",
                "License_Type": "Subscription",
                "License_Key": "PGT-CRM",
                "search": "Euro",
            },
        )
        filter_text = " ".join(str(c) for c in qs.filter.call_args_list)
        self.assertIn("icontains", filter_text)
        self.assertNotIn("iexact", filter_text)

    @patch("CRMSuperAdmin.views.LicenseRenewal")
    @patch("CRMSuperAdmin.views.LicenseAssignment")
    @patch("CRMSuperAdmin.views.LicenseEntitlement")
    @patch("CRMSuperAdmin.views.LicenseMaster")
    def test_license_kpi_api_returns_4_cards_and_metrics(
        self, mock_lic, mock_ent, mock_assign, mock_ren
    ):
        import json
        from CRMSuperAdmin.views import LicenseMasterKPIAPI

        base_qs = MagicMock()
        base_qs.filter.return_value = base_qs
        base_qs.distinct.return_value = base_qs
        base_qs.count.side_effect = [10, 1, 1, 2, 1, 7, 3]
        base_qs.aggregate.return_value = {"entitled": 250, "assigned": 180}
        ann_qs = MagicMock()
        ann_qs.__iter__.return_value = iter([])
        ann_qs.order_by.return_value = []
        base_qs.values.return_value.annotate.return_value = ann_qs

        mock_lic.objects.filter.return_value = base_qs
        mock_ent.objects.filter.return_value.count.return_value = 12
        mock_assign.objects.filter.return_value.count.return_value = 5
        mock_ren.objects.filter.return_value.count.return_value = 2

        req = self.factory.get("/default/superadmin/LicenseMasterKPI/")
        force_authenticate(req, user=self.user)
        resp = LicenseMasterKPIAPI.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["total_licenses"], 10)
        self.assertEqual(body["active_licenses"], 7)
        self.assertEqual(body["expiring_30_days"], 3)
        self.assertEqual(body["suspended_revoked"], 2)
        self.assertEqual(len(body["cards"]), 4)
        self.assertEqual(body["seat_utilization_pct"], 72.0)

    def test_license_serializer_resolves_fks_with_icontains(self):
        from CRMSuperAdmin.serializer import _LicenseAuditSerializerMixin

        model_cls = MagicMock()
        model_cls.objects.filter.return_value.order_by.return_value.first.return_value = SimpleNamespace(id=42)

        resolved = _LicenseAuditSerializerMixin._resolve_fk_pk(
            model_cls, "Euro", "Organization_Name", "Contact_Name"
        )
        self.assertEqual(resolved, 42)
        filter_text = str(model_cls.objects.filter.call_args)
        self.assertIn("icontains", filter_text)
        self.assertNotIn("iexact", filter_text)


class TrialConfigurationTests(SimpleTestCase):
    """Tests for single-table TrialConfiguration CRUD, Filter, Search & KPI APIs."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_trial_configuration_urls_resolve(self):
        from CRMSuperAdmin.views import (
            TrialConfigurationCRUD,
            TrialConfigurationFilter,
            TrialConfigurationKPIAPI,
            TrialConfigurationListwithPagination,
            TrialConfigurationSearch,
            TrialConfigurationlistwithoutpaginaton,
        )

        cases = [
            ("trial-configuration-crud", TrialConfigurationCRUD),
            ("trial-configuration-list-paginated", TrialConfigurationListwithPagination),
            ("trial-configuration-search", TrialConfigurationSearch),
            ("trial-configuration-list-without-pagination", TrialConfigurationlistwithoutpaginaton),
            ("trial-configuration-filter", TrialConfigurationFilter),
            ("trial-configuration-kpi", TrialConfigurationKPIAPI),
        ]
        for name, view_cls in cases:
            url = reverse(name, kwargs={"tenant_name": "default"})
            self.assertEqual(resolve(url).func.view_class, view_cls)

    def test_apply_trial_configuration_scope_uses_icontains(self):
        from CRMSuperAdmin.views import _apply_trial_configuration_scope

        qs = MagicMock()
        qs.filter.return_value = qs

        _apply_trial_configuration_scope(
            qs,
            {
                "Trial_Plan_Name": "Custom Product Trial",
                "Product": "CRM",
                "Edition": "Standard",
                "Plan": "Standard",
                "Category": "Business",
                "Status": "Draft",
                "Feature_Scope": "Select Features",
                "search": "Custom",
            },
        )
        filter_text = " ".join(str(c) for c in qs.filter.call_args_list)
        self.assertIn("icontains", filter_text)
        self.assertNotIn("iexact", filter_text)

    @patch("CRMSuperAdmin.views.Subscriptions")
    @patch("CRMSuperAdmin.views.TrialConfiguration")
    def test_trial_configuration_kpi_returns_4_cards(self, mock_tc, mock_subs):
        import json
        from CRMSuperAdmin.views import TrialConfigurationKPIAPI

        tc_qs = MagicMock()
        tc_qs.filter.return_value = tc_qs
        tc_qs.count.side_effect = [7, 6, 1, 0]
        tc_qs.aggregate.return_value = {"avg_days": 14.0}
        ann_qs = MagicMock()
        ann_qs.__iter__.return_value = iter([])
        ann_qs.order_by.return_value = []
        tc_qs.values.return_value.annotate.return_value = ann_qs
        mock_tc.objects.filter.return_value = tc_qs

        sub_qs = MagicMock()
        sub_qs.filter.return_value = sub_qs
        sub_qs.exclude.return_value = sub_qs
        sub_qs.count.side_effect = [1284, 1000, 680]
        mock_subs.objects.filter.return_value = sub_qs

        req = self.factory.get("/default/superadmin/TrialConfigurationKPI/")
        force_authenticate(req, user=self.user)
        resp = TrialConfigurationKPIAPI.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["active_trial_plans"], 6)
        self.assertEqual(body["trials_in_progress"], 1284)
        self.assertEqual(body["trial_conversions_pct"], 68.0)
        self.assertEqual(body["trial_conversions_label"], "68%")
        self.assertEqual(body["average_trial_duration_days"], 14.0)
        self.assertEqual(body["average_trial_duration_label"], "14 Days")
        self.assertEqual(len(body["cards"]), 4)


class ModuleMasterLookupsAPITests(SimpleTestCase):
    """Tests for ModuleMasterLookupsAPIView filtering by Category & Product without pagination."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_module_master_lookups_url_resolves(self):
        from CRMSuperAdmin.views import ModuleMasterLookupsAPIView

        url = reverse("module-master-lookups", kwargs={"tenant_name": "default"})
        self.assertEqual(url, "/default/superadmin/ModuleMasterLookups/")
        self.assertEqual(resolve(url).func.view_class, ModuleMasterLookupsAPIView)

    @patch("CRMSuperAdmin.views.ModuleMaster")
    def test_filters_by_category_and_product_using_icontains_without_pagination(self, mock_mm):
        import json
        from CRMSuperAdmin.views import ModuleMasterLookupsAPIView

        cat = SimpleNamespace(id=3, Category_Name="Business Suite")
        prod = SimpleNamespace(id=5, Product_Code="CRM", Product_Name="Pegatto CRM", Category_id_id=3, Category_id=cat, Category="Business Suite")
        mod = SimpleNamespace(
            id=11,
            ModuleMasterId="MOD000000011",
            Module_Code="LEADS",
            Module_name="Leads Management",
            Module_Type="Core",
            Module_key="leads",
            Description="Lead tracking",
            Status="Active",
            Product_Id_id=5,
            Product_Id=prod,
            ProductCategory_id_id=3,
            ProductCategory_id=cat,
            ProductCategory="Business Suite",
        )
        qs = MagicMock()
        qs.filter.return_value = qs
        qs.distinct.return_value = qs
        qs.order_by.return_value = qs
        qs.__iter__.return_value = iter([mod])
        mock_mm.objects.select_related.return_value = qs

        req = self.factory.get(
            "/default/superadmin/ModuleMasterLookups/",
            {"Category_id": "3", "Category_Name": "Business", "Product_Id": "CRM"},
        )
        force_authenticate(req, user=self.user)
        resp = ModuleMasterLookupsAPIView.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["count"], 1)
        self.assertNotIn("next", body)
        self.assertNotIn("previous", body)
        self.assertEqual(body["results"][0]["Module_Name"], "Leads Management")
        self.assertEqual(body["results"][0]["Product_id"], 5)
        self.assertEqual(body["results"][0]["Category_id"], 3)
        self.assertEqual(body["results"][0]["Category_Name"], "Business Suite")

        filter_text = " ".join(str(c) for c in qs.filter.call_args_list)
        self.assertIn("icontains", filter_text)
        self.assertNotIn("iexact", filter_text)


class EditionAndPlanLookupsAPITests(SimpleTestCase):
    """Tests for ProductEditionLookupsAPIView and PlanLookupsAPIView."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_edition_and_plan_lookup_urls_resolve(self):
        from CRMSuperAdmin.views import PlanLookupsAPIView, ProductEditionLookupsAPIView

        ed_url = reverse("product-edition-lookups", kwargs={"tenant_name": "default"})
        pl_url = reverse("plan-lookups", kwargs={"tenant_name": "default"})
        self.assertEqual(ed_url, "/default/superadmin/ProductEditionLookups/")
        self.assertEqual(pl_url, "/default/superadmin/PlanLookups/")
        self.assertEqual(resolve(ed_url).func.view_class, ProductEditionLookupsAPIView)
        self.assertEqual(resolve(pl_url).func.view_class, PlanLookupsAPIView)

    @patch("CRMSuperAdmin.views.ProductEdition")
    def test_product_edition_lookups_filters_by_product_using_icontains(self, mock_ed):
        import json
        from CRMSuperAdmin.views import ProductEditionLookupsAPIView

        prod = SimpleNamespace(id=5, Product_Code="CRM", Product_Name="Pegatto CRM")
        ed = SimpleNamespace(
            id=10,
            Edition_Id="PED000000010",
            Edition_Code="PRO",
            Edition_Name="Professional",
            Description="Pro edition",
            Product_Id_id=5,
            Product_Id=prod,
        )
        qs = MagicMock()
        qs.filter.return_value = qs
        qs.order_by.return_value = qs
        qs.__iter__.return_value = iter([ed])
        mock_ed.objects.select_related.return_value = qs

        req = self.factory.get("/default/superadmin/ProductEditionLookups/", {"Product_Id": "CRM"})
        force_authenticate(req, user=self.user)
        resp = ProductEditionLookupsAPIView.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["results"][0]["Edition_Name"], "Professional")
        self.assertEqual(body["results"][0]["Product_id"], 5)
        filter_text = " ".join(str(c) for c in qs.filter.call_args_list)
        self.assertIn("icontains", filter_text)
        self.assertNotIn("iexact", filter_text)

    @patch("CRMSuperAdmin.views.Plan")
    def test_plan_lookups_filters_by_edition_using_icontains(self, mock_plan):
        import json
        from CRMSuperAdmin.views import PlanLookupsAPIView

        prod = SimpleNamespace(id=5, Product_Code="CRM", Product_Name="Pegatto CRM")
        ed = SimpleNamespace(
            id=10,
            Edition_Id="PED000000010",
            Edition_Code="PRO",
            Edition_Name="Professional",
            Product_Id_id=5,
            Product_Id=prod,
        )
        plan = SimpleNamespace(
            id=22,
            Plan_Id="PLN000022",
            Plan_Name="CRM Pro Monthly",
            Description="Pro plan",
            Plantype="Paid",
            billing_cycle="monthly",
            Currency_Type="INR",
            UnitPrice=1999.0,
            TotalAmount=2358.82,
            ProductEdition_id_id=10,
            ProductEdition_id=ed,
            ProductEdition_Name="Professional",
            Product_id=5,
            Product=prod,
        )
        qs = MagicMock()
        qs.filter.return_value = qs
        qs.order_by.return_value = qs
        qs.__iter__.return_value = iter([plan])
        mock_plan.objects.select_related.return_value = qs

        req = self.factory.get("/default/superadmin/PlanLookups/", {"ProductEdition_id": "Professional"})
        force_authenticate(req, user=self.user)
        resp = PlanLookupsAPIView.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["results"][0]["Plan_Name"], "CRM Pro Monthly")
        self.assertEqual(body["results"][0]["Edition_Name"], "Professional")
        self.assertEqual(body["results"][0]["ProductEdition_id"], 10)
        filter_text = " ".join(str(c) for c in qs.filter.call_args_list)
        self.assertIn("icontains", filter_text)
        self.assertNotIn("iexact", filter_text)


class PurchaseActivationTests(SimpleTestCase):
    """Tests for PurchaseActivation models, serializer, CRUD/Filter/Action/Tab/KPI APIs."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_purchase_activation_urls_resolve(self):
        from CRMSuperAdmin.views import (
            PurchaseActivationActionAPI,
            PurchaseActivationCRUD,
            PurchaseActivationExportAPI,
            PurchaseActivationFilter,
            PurchaseActivationKPIAPI,
            PurchaseActivationListwithPagination,
            PurchaseActivationLookupsAPI,
            PurchaseActivationSearch,
            PurchaseActivationTabAPI,
            PurchaseActivationlistwithoutpaginaton,
        )

        cases = [
            ("purchase-activation-crud", PurchaseActivationCRUD),
            ("purchase-activation-list-paginated", PurchaseActivationListwithPagination),
            ("purchase-activation-search", PurchaseActivationSearch),
            ("purchase-activation-list-without-pagination", PurchaseActivationlistwithoutpaginaton),
            ("purchase-activation-filter", PurchaseActivationFilter),
            ("purchase-activation-kpi", PurchaseActivationKPIAPI),
            ("purchase-activation-action", PurchaseActivationActionAPI),
            ("purchase-activation-tabs", PurchaseActivationTabAPI),
            ("purchase-activation-lookups", PurchaseActivationLookupsAPI),
            ("purchase-activation-export", PurchaseActivationExportAPI),
        ]
        for name, view_cls in cases:
            url = reverse(name, kwargs={"tenant_name": "default"})
            self.assertEqual(resolve(url).func.view_class, view_cls)

    def test_apply_purchase_activation_scope_uses_icontains(self):
        from CRMSuperAdmin.views import _apply_purchase_activation_scope

        qs = MagicMock()
        qs.filter.return_value = qs

        _apply_purchase_activation_scope(
            qs,
            {
                "Purchase_Id": "PUR-100458",
                "Product": "CRM",
                "Plan_Edition": "Professional",
                "Purchase_Channel": "Direct",
                "Activation_Status": "Activated",
                "Payment_Status": "Paid",
                "Tenant": "Euro",
                "From_Date": "2026-10-01",
                "To_Date": "2026-11-19",
                "search": "Euro",
            },
        )
        filter_text = " ".join(str(c) for c in qs.filter.call_args_list)
        self.assertIn("icontains", filter_text)
        self.assertNotIn("iexact", filter_text)

    @patch("CRMSuperAdmin.views.PurchaseActivation")
    def test_purchase_activation_kpi_returns_5_cards_and_inr(self, mock_pa):
        import json
        from CRMSuperAdmin.views import PurchaseActivationKPIAPI

        base_qs = MagicMock()
        base_qs.filter.return_value = base_qs
        base_qs.count.side_effect = [1248, 1156, 42, 14]
        base_qs.filter.return_value.aggregate.return_value = {"total": 486400}
        ann_qs = MagicMock()
        ann_qs.__iter__.return_value = iter([])
        ann_qs.order_by.return_value = []
        base_qs.values.return_value.annotate.return_value = ann_qs
        mock_pa.objects.filter.return_value = base_qs

        req = self.factory.get("/default/superadmin/PurchaseActivationKPI/")
        force_authenticate(req, user=self.user)
        resp = PurchaseActivationKPIAPI.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["total_purchases"], 1248)
        self.assertEqual(body["activated_count"], 1156)
        self.assertEqual(body["pending_activation_count"], 42)
        self.assertEqual(body["failed_count"], 14)
        self.assertEqual(body["total_revenue"], 486400.0)
        self.assertEqual(body["total_revenue_formatted"], "₹4,86,400")
        self.assertEqual(len(body["cards"]), 5)


class ActivationAndQueueTests(SimpleTestCase):
    """Tests for ActivationRecord and ActivationQueueRequest CRUD, Filter, Search, Action & KPI APIs."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_activation_and_queue_urls_resolve(self):
        from CRMSuperAdmin.views import (
            ActivationQueueActionAPI,
            ActivationQueueExportAPI,
            ActivationQueueRequestCRUD,
            ActivationQueueRequestFilter,
            ActivationQueueRequestKPIAPI,
            ActivationQueueRequestListwithPagination,
            ActivationQueueRequestSearch,
            ActivationQueueRequestlistwithoutpaginaton,
            ActivationRecordActionAPI,
            ActivationRecordCRUD,
            ActivationRecordExportAPI,
            ActivationRecordFilter,
            ActivationRecordKPIAPI,
            ActivationRecordListwithPagination,
            ActivationRecordSearch,
            ActivationRecordlistwithoutpaginaton,
        )

        cases = [
            ("activation-record-crud", ActivationRecordCRUD),
            ("activation-record-list-paginated", ActivationRecordListwithPagination),
            ("activation-record-search", ActivationRecordSearch),
            ("activation-record-list-without-pagination", ActivationRecordlistwithoutpaginaton),
            ("activation-record-filter", ActivationRecordFilter),
            ("activation-record-kpi", ActivationRecordKPIAPI),
            ("activation-record-action", ActivationRecordActionAPI),
            ("activation-record-export", ActivationRecordExportAPI),
            ("activation-queue-crud", ActivationQueueRequestCRUD),
            ("activation-queue-list-paginated", ActivationQueueRequestListwithPagination),
            ("activation-queue-search", ActivationQueueRequestSearch),
            ("activation-queue-list-without-pagination", ActivationQueueRequestlistwithoutpaginaton),
            ("activation-queue-filter", ActivationQueueRequestFilter),
            ("activation-queue-kpi", ActivationQueueRequestKPIAPI),
            ("activation-queue-action", ActivationQueueActionAPI),
            ("activation-queue-export", ActivationQueueExportAPI),
        ]
        for name, view_cls in cases:
            url = reverse(name, kwargs={"tenant_name": "default"})
            self.assertEqual(resolve(url).func.view_class, view_cls)

    def test_scopes_use_icontains_not_iexact(self):
        from CRMSuperAdmin.views import _apply_activation_queue_scope, _apply_activation_record_scope

        qs1 = MagicMock()
        qs1.filter.return_value = qs1
        _apply_activation_record_scope(
            qs1,
            {
                "Activation_Id": "ACT-100458",
                "Product": "CRM",
                "Plan_Edition": "Professional",
                "Tenant": "Euro",
                "Status": "Active",
                "License_Key": "PGT-CRM",
                "search": "Euro",
            },
        )
        t1 = " ".join(str(c) for c in qs1.filter.call_args_list)
        self.assertIn("icontains", t1)
        self.assertNotIn("iexact", t1)

        qs2 = MagicMock()
        qs2.filter.return_value = qs2
        _apply_activation_queue_scope(
            qs2,
            {
                "Request_Id": "AQ-100458",
                "Product": "CRM",
                "Request_Type": "Activation",
                "Tenant": "Euro",
                "Plan_Edition": "Professional",
                "Status": "Pending",
                "Priority": "High",
                "search": "Euro",
            },
        )
        t2 = " ".join(str(c) for c in qs2.filter.call_args_list)
        self.assertIn("icontains", t2)
        self.assertNotIn("iexact", t2)

    @patch("CRMSuperAdmin.views.ActivationRecord")
    def test_activation_record_kpi_returns_6_cards(self, mock_act):
        import json
        from CRMSuperAdmin.views import ActivationRecordKPIAPI

        qs = MagicMock()
        qs.filter.return_value = qs
        qs.count.side_effect = [1156, 1072, 42, 14, 268, 36]
        qs.values.return_value.annotate.return_value = []
        mock_act.objects.filter.return_value = qs

        req = self.factory.get("/default/superadmin/ActivationRecordKPI/")
        force_authenticate(req, user=self.user)
        resp = ActivationRecordKPIAPI.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["total_activations"], 1156)
        self.assertEqual(body["active_count"], 1072)
        self.assertEqual(body["pending_count"], 42)
        self.assertEqual(body["failed_count"], 14)
        self.assertEqual(body["renewed_count"], 268)
        self.assertEqual(body["expiring_30_days_count"], 36)
        self.assertEqual(len(body["cards"]), 6)

    @patch("CRMSuperAdmin.views.ActivationQueueRequest")
    def test_activation_queue_kpi_returns_5_cards_and_tab_counts(self, mock_aq):
        import json
        from CRMSuperAdmin.views import ActivationQueueRequestKPIAPI

        qs = MagicMock()
        qs.filter.return_value = qs
        qs.count.side_effect = [42, 12, 6, 18, 20, 20, 3]
        qs.filter.return_value.aggregate.return_value = {"avg_m": 12.0}
        mock_aq.objects.filter.return_value = qs

        req = self.factory.get("/default/superadmin/ActivationQueueRequestKPI/")
        force_authenticate(req, user=self.user)
        resp = ActivationQueueRequestKPIAPI.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["total_requests"], 42)
        self.assertEqual(body["pending_review_count"], 18)
        self.assertEqual(body["approved_today_count"], 20)
        self.assertEqual(body["rejected_count"], 3)
        self.assertEqual(body["avg_processing_time_mins"], 12)
        self.assertEqual(body["avg_processing_time_label"], "12 mins")
        self.assertEqual(body["tab_counts"]["in_review"], 6)
        self.assertEqual(len(body["cards"]), 5)

    def test_activation_queue_approval_fields_default_and_sync(self):
        from CRMSuperAdmin.models import ActivationQueueRequest

        q_pending = ActivationQueueRequest(Request_Id="AQ-TEST-1", Customer_Name="Acme")
        with patch("django.db.models.Model.save"):
            q_pending.save()
        self.assertEqual(q_pending.Approval_Status, "Pending")
        self.assertFalse(q_pending.Is_Approved)

        q_approved = ActivationQueueRequest(Request_Id="AQ-TEST-2", Status="Approved")
        with patch("django.db.models.Model.save"):
            q_approved.save()
        self.assertEqual(q_approved.Approval_Status, "Approved")
        self.assertTrue(q_approved.Is_Approved)

        q_rejected = ActivationQueueRequest(Request_Id="AQ-TEST-3", Status="Rejected", Is_Approved=True)
        with patch("django.db.models.Model.save"):
            q_rejected.save()
        self.assertEqual(q_rejected.Approval_Status, "Rejected")
        self.assertFalse(q_rejected.Is_Approved)

    def test_activation_queue_scope_filters_approval_fields(self):
        from CRMSuperAdmin.views import _apply_activation_queue_scope

        qs = MagicMock()
        qs.filter.return_value = qs
        _apply_activation_queue_scope(qs, {"Approval_Status": "Pending", "Is_Approved": "false"})
        calls = " ".join(str(c) for c in qs.filter.call_args_list)
        self.assertIn("Approval_Status__icontains", calls)
        self.assertIn("Is_Approved=False", calls)

    @patch("CRMSuperAdmin.models.ensure_activation_queue_for_payment_txn")
    def test_purchase_payment_txn_triggers_auto_queue_on_new_success(self, mock_ensure):
        from CRMSuperAdmin.models import PurchasePaymentTransaction

        def fake_save(instance, *args, **kwargs):
            if instance.pk is None:
                instance.pk = 101

        txn = PurchasePaymentTransaction(Transaction_Id="TXN-9001", Order_Id="ORD-9001", Status="Success")
        with patch("django.db.models.Model.save", autospec=True, side_effect=fake_save):
            txn.save()
        mock_ensure.assert_called_once_with(txn)

        mock_ensure.reset_mock()
        with patch("django.db.models.Model.save", autospec=True, side_effect=fake_save):
            txn.save()
        mock_ensure.assert_not_called()

    @patch("CRMSuperAdmin.models.ensure_activation_queue_for_payment_txn")
    def test_purchase_payment_txn_skips_auto_queue_when_failed(self, mock_ensure):
        from CRMSuperAdmin.models import PurchasePaymentTransaction

        def fake_save(instance, *args, **kwargs):
            if instance.pk is None:
                instance.pk = 102

        txn = PurchasePaymentTransaction(Transaction_Id="TXN-9002", Order_Id="ORD-9002", Status="Failed")
        with patch("django.db.models.Model.save", autospec=True, side_effect=fake_save):
            txn.save()
        mock_ensure.assert_not_called()

    @patch("CRMSuperAdmin.models.ensure_activation_queue_for_legacy_payment")
    def test_legacy_payment_triggers_auto_queue_on_new_paid(self, mock_ensure):
        from CRMSuperAdmin.models import Payments

        def fake_save(instance, *args, **kwargs):
            if instance.pk is None:
                instance.pk = 201

        pay = Payments(Payment_Id="PAY9001", InvoiceFor="Subscription", status="Paid")
        with patch("django.db.models.Model.save", autospec=True, side_effect=fake_save):
            pay.save()
        mock_ensure.assert_called_once_with(pay)

    @patch("CRMSuperAdmin.models.ActivationQueueRequest.objects")
    def test_ensure_activation_queue_creates_pending_record(self, mock_aq_objects):
        from CRMSuperAdmin.models import PurchasePaymentTransaction, ensure_activation_queue_for_payment_txn

        mock_aq_objects.filter.return_value.order_by.return_value.first.return_value = None
        txn = PurchasePaymentTransaction(
            id=55,
            Transaction_Id="TXN-5501",
            Customer_Name="Test Corp",
            Product_Name="Pegatto CRM",
            Plan_Edition_Name="Pro",
            Transaction_Type="Purchase",
            Status="Success",
        )
        ensure_activation_queue_for_payment_txn(txn)
        mock_aq_objects.create.assert_called_once()
        kwargs = mock_aq_objects.create.call_args.kwargs
        self.assertEqual(kwargs["Status"], "Pending")
        self.assertEqual(kwargs["Approval_Status"], "Pending")
        self.assertFalse(kwargs["Is_Approved"])
        self.assertEqual(kwargs["Customer_Name"], "Test Corp")


class PaymentTransactionInvoiceAndFlowTests(SimpleTestCase):
    """Tests for Payment Transactions, Invoices, and 6-step PurchaseActivationFlowAPI."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_payment_invoice_and_flow_urls_resolve(self):
        from CRMSuperAdmin.views import (
            PurchaseActivationFlowAPI,
            PurchaseInvoiceActionAPI,
            PurchaseInvoiceCRUD,
            PurchaseInvoiceExportAPI,
            PurchaseInvoiceFilter,
            PurchaseInvoiceKPIAPI,
            PurchaseInvoiceListwithPagination,
            PurchaseInvoiceSearch,
            PurchaseInvoicelistwithoutpaginaton,
            PurchasePaymentTransactionActionAPI,
            PurchasePaymentTransactionCRUD,
            PurchasePaymentTransactionExportAPI,
            PurchasePaymentTransactionFilter,
            PurchasePaymentTransactionKPIAPI,
            PurchasePaymentTransactionListwithPagination,
            PurchasePaymentTransactionSearch,
            PurchasePaymentTransactionlistwithoutpaginaton,
        )

        cases = [
            ("purchase-payment-transaction-crud", PurchasePaymentTransactionCRUD),
            ("purchase-payment-transaction-list-paginated", PurchasePaymentTransactionListwithPagination),
            ("purchase-payment-transaction-search", PurchasePaymentTransactionSearch),
            ("purchase-payment-transaction-list-without-pagination", PurchasePaymentTransactionlistwithoutpaginaton),
            ("purchase-payment-transaction-filter", PurchasePaymentTransactionFilter),
            ("purchase-payment-transaction-kpi", PurchasePaymentTransactionKPIAPI),
            ("purchase-payment-transaction-action", PurchasePaymentTransactionActionAPI),
            ("purchase-payment-transaction-export", PurchasePaymentTransactionExportAPI),
            ("purchase-invoice-crud", PurchaseInvoiceCRUD),
            ("purchase-invoice-list-paginated", PurchaseInvoiceListwithPagination),
            ("purchase-invoice-search", PurchaseInvoiceSearch),
            ("purchase-invoice-list-without-pagination", PurchaseInvoicelistwithoutpaginaton),
            ("purchase-invoice-filter", PurchaseInvoiceFilter),
            ("purchase-invoice-kpi", PurchaseInvoiceKPIAPI),
            ("purchase-invoice-action", PurchaseInvoiceActionAPI),
            ("purchase-invoice-export", PurchaseInvoiceExportAPI),
            ("purchase-activation-flow", PurchaseActivationFlowAPI),
        ]
        for name, view_cls in cases:
            url = reverse(name, kwargs={"tenant_name": "default"})
            self.assertEqual(resolve(url).func.view_class, view_cls)

    def test_txn_and_invoice_scopes_use_icontains(self):
        from CRMSuperAdmin.views import _apply_purchase_invoice_scope, _apply_purchase_txn_scope

        qs1 = MagicMock()
        qs1.filter.return_value = qs1
        _apply_purchase_txn_scope(
            qs1,
            {
                "Transaction_Id": "TXN-100458",
                "Order_Id": "ORD-78421",
                "Product": "CRM",
                "Transaction_Type": "Purchase",
                "Payment_Method": "UPI",
                "Tenant": "Euro",
                "Status": "Success",
                "search": "Euro",
            },
        )
        t1 = " ".join(str(c) for c in qs1.filter.call_args_list)
        self.assertIn("icontains", t1)
        self.assertNotIn("iexact", t1)

        qs2 = MagicMock()
        qs2.filter.return_value = qs2
        _apply_purchase_invoice_scope(
            qs2,
            {
                "Invoice_No": "INV-100458",
                "Product": "CRM",
                "Plan_Edition": "Professional",
                "Tenant": "Euro",
                "Status": "Paid",
                "search": "Euro",
            },
        )
        t2 = " ".join(str(c) for c in qs2.filter.call_args_list)
        self.assertIn("icontains", t2)
        self.assertNotIn("iexact", t2)

    @patch("CRMSuperAdmin.views.PurchasePaymentTransaction")
    def test_payment_txn_kpi_returns_5_cards_and_net_revenue(self, mock_txn):
        import json
        from CRMSuperAdmin.views import PurchasePaymentTransactionKPIAPI

        qs = MagicMock()
        qs.filter.return_value = qs
        qs.count.side_effect = [1248, 1186, 14, 32, 16]
        qs.aggregate.side_effect = [
            {"total": 486400},
            {"total": 12900, "fallback_amt": 12900},
        ]
        mock_txn.objects.filter.return_value = qs

        req = self.factory.get("/default/superadmin/PurchasePaymentTransactionKPI/")
        force_authenticate(req, user=self.user)
        resp = PurchasePaymentTransactionKPIAPI.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["total_transactions"], 1248)
        self.assertEqual(body["total_received_formatted"], "₹4,86,400")
        self.assertEqual(body["refunded_amount_formatted"], "₹12,900")
        self.assertEqual(body["net_revenue"], 473500.0)
        self.assertEqual(body["net_revenue_formatted"], "₹4,73,500")
        self.assertEqual(body["tab_counts"]["successful"], 1186)
        self.assertEqual(len(body["cards"]), 5)

    @patch("CRMSuperAdmin.views.PurchaseInvoice")
    def test_purchase_invoice_kpi_returns_5_cards_and_6_tabs(self, mock_inv):
        import json
        from CRMSuperAdmin.views import PurchaseInvoiceKPIAPI

        qs = MagicMock()
        qs.filter.return_value = qs
        qs.exclude.return_value = qs
        qs.count.side_effect = [1248, 1186, 32, 14, 6, 10]
        qs.aggregate.return_value = {"total": 486400}
        mock_inv.objects.filter.return_value = qs

        req = self.factory.get("/default/superadmin/PurchaseInvoiceKPI/")
        force_authenticate(req, user=self.user)
        resp = PurchaseInvoiceKPIAPI.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertEqual(body["total_invoices"], 1248)
        self.assertEqual(body["paid_count"], 1186)
        self.assertEqual(body["pending_count"], 32)
        self.assertEqual(body["overdue_count"], 14)
        self.assertEqual(body["total_invoiced_amount_formatted"], "₹4,86,400")
        self.assertEqual(body["tab_counts"]["draft"], 6)
        self.assertEqual(body["tab_counts"]["cancelled"], 10)
        self.assertEqual(len(body["cards"]), 5)

    def test_purchase_invoice_gst_backcalculation_49900(self):
        from decimal import Decimal
        from CRMSuperAdmin.models import PurchaseInvoice

        inv = PurchaseInvoice(
            Invoice_No="INV-100458",
            Customer_Name="Euro Textiles",
            Total_Amount=Decimal("49900"),
            Tax_Percentage=Decimal("18"),
            Status="Paid",
        )
        with patch("django.db.models.Model.save"):
            inv.save()
        self.assertEqual(inv.Amount_Excl_Tax, Decimal("42288.14"))
        self.assertEqual(inv.Tax_Amount, Decimal("7611.86"))
        self.assertEqual(len(inv.Invoice_Timeline), 3)

    def test_purchase_querysets_and_serializers_without_removed_fk_fields(self):
        from rest_framework.request import Request
        from CRMSuperAdmin.models import (
            PurchaseActivation,
            PurchaseInvoice,
            PurchasePaymentTransaction,
        )
        from CRMSuperAdmin.serializer import (
            PurchaseActivationSerializer,
            PurchaseInvoiceSerializer,
            PurchasePaymentTransactionSerializer,
        )
        from CRMSuperAdmin.views import (
            PurchaseActivationListwithPagination,
            PurchaseInvoiceListwithPagination,
            PurchasePaymentTransactionListwithPagination,
            _apply_purchase_activation_scope,
        )

        pur_view = PurchaseActivationListwithPagination()
        pur_view.request = Request(self.factory.get("/default/superadmin/PurchaseActivationListwithPagination/?search=PUR"))
        pur_qs = pur_view.get_queryset()
        self.assertNotIn("Payment_Id", pur_qs.query.select_related)
        self.assertNotIn("Invoice_Id", pur_qs.query.select_related)
        str(pur_qs.query)  # Compiles ORM query without FieldError

        scoped_qs = _apply_purchase_activation_scope(
            PurchaseActivation.objects.filter(Is_Deleted=False),
            {"search": "INV-1001"},
        )
        str(scoped_qs.query)

        txn_view = PurchasePaymentTransactionListwithPagination()
        txn_view.request = Request(self.factory.get("/default/superadmin/PurchasePaymentTransactionListwithPagination/"))
        txn_qs = txn_view.get_queryset()
        self.assertNotIn("invoices", txn_qs._prefetch_related_lookups)
        str(txn_qs.query)

        inv_view = PurchaseInvoiceListwithPagination()
        inv_view.request = Request(self.factory.get("/default/superadmin/PurchaseInvoiceListwithPagination/"))
        inv_qs = inv_view.get_queryset()
        self.assertNotIn("Transaction_Id", inv_qs.query.select_related)
        str(inv_qs.query)

        pur = PurchaseActivation(Purchase_Id="PUR-901", Customer_Name="Acme")
        txn = PurchasePaymentTransaction(Transaction_Id="TXN-901", Purchase_Id=pur)
        inv = PurchaseInvoice(Invoice_No="INV-901", Purchase_Id=pur)
        self.assertIsNone(PurchaseActivationSerializer().get_payment_code(pur))
        self.assertIsNone(PurchaseActivationSerializer().get_invoice_code(pur))
        self.assertIsNone(PurchasePaymentTransactionSerializer().get_invoice_no(txn))
        self.assertIsNone(PurchaseInvoiceSerializer().get_transaction_code(inv))
        self.assertIsNone(PurchaseInvoiceSerializer().get_transaction_ref_no(inv))

    def test_autogenerated_purchase_codes_have_no_hyphen_and_queue_crud_strips_blank_code(self):
        from CRMSuperAdmin.models import (
            ActivationQueueRequest,
            ActivationQueueRequest_I,
            ActivationRecord,
            ActivationRecord_I,
            PurchaseActivation,
            PurchaseActivation_I,
            PurchaseInvoice,
            PurchaseInvoice_I,
            PurchasePaymentTransaction,
            PurchasePaymentTransaction_I,
            _generate_order_id,
        )
        from CRMSuperAdmin.serializer import ActivationQueueRequestSerializer

        cases = [
            (PurchaseActivation, PurchaseActivation_I, "PUR"),
            (ActivationRecord, ActivationRecord_I, "ACT"),
            (ActivationQueueRequest, ActivationQueueRequest_I, "AQ"),
            (PurchasePaymentTransaction, PurchasePaymentTransaction_I, "TXN"),
            (PurchasePaymentTransaction, _generate_order_id, "ORD"),
            (PurchaseInvoice, PurchaseInvoice_I, "INV"),
        ]
        for model_cls, fn, prefix in cases:
            with patch.object(model_cls.objects, "filter") as mock_filter:
                mock_filter.return_value.values_list.return_value = [f"{prefix}-100005"]
                mock_filter.return_value.exists.return_value = False
                self.assertEqual(fn(), f"{prefix}000000001")

                mock_filter.return_value.values_list.return_value = [f"{prefix}-100005", f"{prefix}000000001"]
                mock_filter.return_value.exists.return_value = False
                self.assertEqual(fn(), f"{prefix}000000002")

        with (
            patch("CRMSuperAdmin.serializer.Userorganizationmaster.objects") as mock_org,
            patch("CRMSuperAdmin.serializer.UserAdmin.objects") as mock_user,
            patch("CRMSuperAdmin.models.ActivationQueueRequest.objects") as mock_aq_qs,
        ):
            mock_org.first.return_value = None
            mock_user.first.return_value = None
            mock_aq_qs.filter.return_value.values_list.return_value = []
            mock_aq_qs.filter.return_value.exists.return_value = False
            ser = ActivationQueueRequestSerializer(
                data={
                    "Request_Id": "",
                    "Request_Code": "",
                    "Requested_On": "",
                    "Customer_Name": "Acme Corp",
                    "Product_Name": "Pegatto CRM",
                }
            )
            self.assertTrue(ser.is_valid(), ser.errors)
            self.assertNotIn("Request_Id", ser.validated_data)
            self.assertEqual(ActivationQueueRequest_I(), "AQ000000001")

    def test_product_configuration_crud_get_accepts_product_code(self):
        from CRMSuperAdmin.views import ProductConfigurationCRUD

        fake_product = SimpleNamespace(id=7, Product_Code="IT", Is_Deleted=False)
        with (
            patch("CRMSuperAdmin.views.ProductMaster.objects") as mock_pm_qs,
            patch("CRMSuperAdmin.views.ProductConfiguration.objects") as mock_cfg_qs,
        ):
            filtered = MagicMock()
            filtered.filter.return_value.first.return_value = fake_product
            mock_pm_qs.filter.return_value = filtered
            mock_cfg_qs.filter.return_value.order_by.return_value.first.return_value = None

            req = self.factory.get("/pegatto_superadmin/superadmin/ProductConfigurationCRUD/?Product_Code=IT")
            resp = ProductConfigurationCRUD.as_view()(req, tenant_name="pegatto_superadmin")
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.data, {})

            filtered.filter.return_value.first.return_value = None
            filtered.filter.return_value.order_by.return_value.first.return_value = None
            req_missing = self.factory.get("/pegatto_superadmin/superadmin/ProductConfigurationCRUD/?Product_Code=MISSING")
            resp_missing = ProductConfigurationCRUD.as_view()(req_missing, tenant_name="pegatto_superadmin")
            self.assertEqual(resp_missing.status_code, 404)

class MultiProductPrometheusTests(SimpleTestCase):
    """Tests for ProductPrometheusMiddleware and multi-product Prometheus usage APIs."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.admin_user = SimpleNamespace(
            is_authenticated=True,
            is_staff=True,
            is_superuser=True,
            pk=1,
            id=1,
        )

    def test_middleware_records_counter_and_histogram(self):
        from django.http import HttpResponse
        from django.test import override_settings
        from CRM.prometheus_middleware import (
            API_REQUESTS_TOTAL,
            ProductPrometheusMiddleware,
            metrics_view,
        )

        def fake_view(request):
            request.resolver_match = SimpleNamespace(
                route="<str:tenant_name>/api/courses/<int:id>/",
                kwargs={"tenant_name": "educationtest", "id": 42},
            )
            return HttpResponse("ok", status=201)

        mw = ProductPrometheusMiddleware(fake_view)
        before = API_REQUESTS_TOTAL.labels(
            product="Education",
            method="POST",
            route="educationtest/api/courses/<int:id>/",
            status="201",
        )._value.get()

        with override_settings(PROMETHEUS_PRODUCT_CODE="Education"):
            req = self.factory.post("/educationtest/api/courses/42/")
            resp = mw(req)
            self.assertEqual(resp.status_code, 201)

            # Skip paths like /metrics and /prometheus/metrics
            metrics_req = self.factory.get("/metrics")
            metrics_resp = ProductPrometheusMiddleware(metrics_view)(metrics_req)
            self.assertEqual(metrics_resp.status_code, 200)
            self.assertIn(b"app_api_requests_total", metrics_resp.content)

        after = API_REQUESTS_TOTAL.labels(
            product="Education",
            method="POST",
            route="educationtest/api/courses/<int:id>/",
            status="201",
        )._value.get()
        self.assertEqual(after, before + 1.0)

    def test_get_api_usage_metrics_multi_product_and_crm_fallback(self):
        from CRM.prometheus_service import PrometheusService

        def fake_query(promql):
            if "app_api_requests_total" in promql and "by (product)" in promql:
                if 'status=~"2.."' in promql:
                    return [
                        {"metric": {"product": "Education"}, "value": [0, "95"]},
                        {"metric": {"product": "boltMM"}, "value": [0, "40"]},
                    ]
                if 'status=~"4..|5.."' in promql:
                    return [
                        {"metric": {"product": "Education"}, "value": [0, "5"]},
                    ]
                return [
                    {"metric": {"product": "Education"}, "value": [0, "100"]},
                    {"metric": {"product": "boltMM"}, "value": [0, "50"]},
                ]
            if "app_api_request_duration_seconds_sum" in promql and "by (product)" in promql:
                return [
                    {"metric": {"product": "Education"}, "value": [0, "0.12"]},
                    {"metric": {"product": "boltMM"}, "value": [0, "0.25"]},
                ]
            if "histogram_quantile" in promql and "app_api_request_duration_seconds_bucket" in promql:
                return [
                    {"metric": {"product": "Education"}, "value": [0, "0.35"]},
                    {"metric": {"product": "boltMM"}, "value": [0, "0.60"]},
                ]
            if "count by (job) (app_api_requests_total)" in promql:
                return [
                    {"metric": {"job": "pegatto-local"}, "value": [0, "2"]},
                ]
            if "sum by (job) (increase(crm_api_requests_total" in promql:
                return [
                    {"metric": {"job": "pegatto-local"}, "value": [0, "20"]},
                ]
            if "crm_api_requests_total" in promql:
                if 'status=~"2.."' in promql:
                    return [{"metric": {}, "value": [0, "18"]}]
                if 'status=~"4..|5.."' in promql:
                    return [{"metric": {}, "value": [0, "2"]}]
                if "by (route)" in promql:
                    return [{"metric": {"route": "user/List/"}, "value": [0, "20"]}]
                return [{"metric": {}, "value": [0, "20"]}]
            if "crm_api_request_duration_seconds_sum" in promql:
                return [{"metric": {}, "value": [0, "0.10"]}]
            if "crm_api_request_duration_seconds_bucket" in promql:
                return [{"metric": {}, "value": [0, "0.20"]}]
            if "by (route)" in promql:
                return [{"metric": {"route": "courses/list/"}, "value": [0, "80"]}]
            return []

        with patch.object(PrometheusService, "query", side_effect=fake_query):
            result = PrometheusService.get_api_usage_metrics(duration="24h")

        # pegatto-local already emits app_api_requests_total, so crm_api_requests_total is skipped dynamically
        self.assertNotIn("CRM", result["products"])
        self.assertEqual(result["summary"]["Total_API_Requests"], 150)
        self.assertEqual(result["summary"]["Successful_API_Requests"], 135)
        self.assertEqual(result["summary"]["Failed_API_Requests"], 5)
        self.assertEqual(result["summary"]["Success_Rate"], 90.0)
        self.assertEqual(result["summary"]["Failure_Rate"], 3.33)

        edu = result["products"]["Education"]
        self.assertEqual(edu["Success_Rate"], 95.0)
        self.assertEqual(edu["Failure_Rate"], 5.0)
        self.assertEqual(edu["Average_Response_Time_ms"], 120.0)

        bolt = result["products"]["boltMM"]
        self.assertEqual(bolt["Failed_API_Requests"], 0)
        self.assertEqual(bolt["Success_Rate"], 80.0)
        self.assertEqual(bolt["Failure_Rate"], 0.0)

        # When legacy job (crm-api) has NOT migrated to app_api_requests_total yet, fallback triggers
        def fake_legacy_only(promql):
            if "count by (job) (app_api_requests_total)" in promql:
                return [{"metric": {"job": "bolt-api"}, "value": [0, "1"]}]
            if "sum by (job) (increase(crm_api_requests_total" in promql:
                return [{"metric": {"job": "crm-api"}, "value": [0, "20"]}]
            if "app_api_requests_total" in promql and "by (product)" in promql:
                if 'status=~"2.."' in promql:
                    return [{"metric": {"product": "boltMM"}, "value": [0, "40"]}]
                if 'status=~"4..|5.."' in promql:
                    return []
                return [{"metric": {"product": "boltMM"}, "value": [0, "50"]}]
            return fake_query(promql)

        with patch.object(PrometheusService, "query", side_effect=fake_legacy_only):
            legacy_res = PrometheusService.get_api_usage_metrics(duration="24h")

        crm = legacy_res["products"]["CRM"]
        self.assertEqual(crm["Metric_Source"], "crm_api_requests_total")
        self.assertEqual(crm["Success_Rate"], 90.0)
        self.assertEqual(crm["Failure_Rate"], 10.0)

    def test_api_usage_overview_product_filter_and_validation(self):
        from CRMSuperAdmin.views import APIUsageOverview

        view = APIUsageOverview.as_view()
        req = self.factory.get("/pegatto_superadmin/superadmin/APIUsageOverview/?duration=24h&Product_Id=bad;query")
        force_authenticate(req, user=self.admin_user)
        resp = view(req)
        self.assertEqual(resp.status_code, 400)

        mock_payload = {
            "summary": {
                "Total_API_Requests": 100,
                "Successful_API_Requests": 95,
                "Failed_API_Requests": 5,
                "Success_Rate": 95.0,
                "Failure_Rate": 5.0,
                "Error_Rate": 5.0,
                "Average_Response_Time_ms": 120.0,
                "P95_Response_Time_ms": 350.0,
            },
            "products": {},
            "breakdown": [
                {
                    "Product_Id": "Education",
                    "Metric_Source": "app_api_requests_total",
                    "Total_API_Requests": 100,
                    "Successful_API_Requests": 95,
                    "Failed_API_Requests": 5,
                    "Success_Rate": 95.0,
                    "Failure_Rate": 5.0,
                    "Error_Rate": 5.0,
                    "Average_Response_Time_ms": 120.0,
                    "P95_Response_Time_ms": 350.0,
                }
            ],
            "top_routes": [{"Route": "courses/list/", "Total_Requests": 80}],
        }
        with patch("CRMSuperAdmin.views.PrometheusService.get_api_usage_metrics", return_value=mock_payload):
            req2 = self.factory.get("/pegatto_superadmin/superadmin/APIUsageOverview/?duration=24h&Product_Id=Education")
            force_authenticate(req2, user=self.admin_user)
            resp2 = view(req2)
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(resp2.data["Product_Id"], "Education")
        self.assertEqual(resp2.data["Success_Rate"], 95.0)
        self.assertEqual(resp2.data["Failure_Rate"], 5.0)
        self.assertEqual(len(resp2.data["Product_Breakdown"]), 1)

        with patch("CRMSuperAdmin.views.PrometheusService.get_api_usage_metrics", return_value=mock_payload) as mock_prom:
            req_custom = self.factory.get(
                "/pegatto_superadmin/superadmin/APIUsageOverview/?duration=custom&start_date=2026-12-01&end_date=2026-12-03"
            )
            force_authenticate(req_custom, user=self.admin_user)
            resp_custom = view(req_custom)
        self.assertEqual(resp_custom.status_code, 200)
        self.assertEqual(resp_custom.data["Start_Date"], "2026-12-01")
        self.assertEqual(resp_custom.data["End_Date"], "2026-12-03")
        self.assertIsNotNone(mock_prom.call_args.kwargs.get("eval_time"))

        req_bad_range = self.factory.get(
            "/pegatto_superadmin/superadmin/APIUsageOverview/?duration=custom&start_date=2026-12-03&end_date=2026-12-01"
        )
        force_authenticate(req_bad_range, user=self.admin_user)
        resp_bad = view(req_bad_range)
        self.assertEqual(resp_bad.status_code, 400)




class SubscriptionLifecycleManagementTests(SimpleTestCase):
    """Tests for Subscription Lifecycle filters, KPI, detail, actions, and Celery tasks."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.admin_user = SimpleNamespace(
            is_authenticated=True,
            is_staff=True,
            is_superuser=True,
            pk=1,
            id=1,
            username="superadmin",
            email="superadmin@pegatto.local",
        )

    def test_lifecycle_urls_and_permissions(self):
        from CRMSuperAdmin.views import (
            SubscriptionAutoRenewalUpdate,
            SubscriptionLifecycleDetailAPI,
            SubscriptionLifecycleExportAPI,
            SubscriptionLifecycleFilterAPI,
            SubscriptionLifecycleKPIAPI,
        )

        filter_url = reverse("subscription-lifecycle-filter", kwargs={"tenant_name": "default"})
        kpi_url = reverse("subscription-lifecycle-kpi", kwargs={"tenant_name": "default"})
        export_url = reverse("subscription-lifecycle-export", kwargs={"tenant_name": "default"})
        detail_url = reverse("subscription-lifecycle-detail", kwargs={"tenant_name": "default"})
        detail_pk_url = reverse("subscription-lifecycle-detail-pk", kwargs={"tenant_name": "default", "pk": 42})

        self.assertEqual(resolve(filter_url).func.view_class, SubscriptionLifecycleFilterAPI)
        self.assertEqual(resolve(kpi_url).func.view_class, SubscriptionLifecycleKPIAPI)
        self.assertEqual(resolve(export_url).func.view_class, SubscriptionLifecycleExportAPI)
        self.assertEqual(resolve(detail_url).func.view_class, SubscriptionLifecycleDetailAPI)
        self.assertEqual(resolve(detail_pk_url).func.view_class, SubscriptionLifecycleDetailAPI)

        for view_cls, method in [
            (SubscriptionLifecycleFilterAPI, "post"),
            (SubscriptionLifecycleKPIAPI, "get"),
            (SubscriptionLifecycleExportAPI, "get"),
            (SubscriptionLifecycleDetailAPI, "get"),
            (SubscriptionAutoRenewalUpdate, "post"),
            (SubscriptionAutoRenewalUpdate, "patch"),
        ]:
            req = getattr(self.factory, method)("/default/superadmin/test/")
            resp = view_cls.as_view()(req, tenant_name="default")
            self.assertIn(resp.status_code, (401, 403))

    def test_filter_queryset_compiles_all_statuses_and_sorts(self):
        from CRMSuperAdmin.services.subscription_lifecycle_service import (
            filter_subscription_lifecycle_qs,
        )

        for st in (
            "all",
            "active",
            "trial",
            "expiring",
            "renewal_due",
            "grace_period",
            "pending_payment",
            "suspended",
            "expired",
            "cancelled",
        ):
            qs = filter_subscription_lifecycle_qs({
                "Status": st,
                "Product": "CRM",
                "Plan": "Pro",
                "Billing_Cycle": "Annual",
                "search": "ACME",
                "period_date": "2026-12-02",
                "sort_by": "end_date",
                "sort_dir": "asc",
            })
            self.assertTrue(len(str(qs.query)) > 0)

    def test_status_normalization_and_row_serialization(self):
        from datetime import date, timedelta
        from django.utils import timezone
        from CRMSuperAdmin.services.subscription_lifecycle_service import (
            build_lifecycle_stepper,
            normalize_lifecycle_status,
            serialize_subscription_lifecycle_row,
        )

        today = date(2026, 12, 2)
        active_sub = SimpleNamespace(
            id=11,
            Subscription_Id="SUB-011",
            Subscription_Name="Acme CRM",
            Organization_Id_id=5,
            Organization_Id=SimpleNamespace(Organization_Name="Acme Org"),
            Customer_Id_id=8,
            Customer_Id=SimpleNamespace(Account_Id="ACC-008", Organization_Name="Acme Corp", Contact_Name="Alice"),
            Customer_Name="Acme Corp",
            Product_Id_id=2,
            Product_Id=SimpleNamespace(Product_Name="CRM Pro"),
            Plan_Id_id=3,
            Plan_Id=SimpleNamespace(Plan_Name="Enterprise"),
            Plan_Name="Enterprise",
            SubscriptionPeriod="yearly",
            Base_Users=25,
            Additional_users=5,
            Basestorage_Size=100,
            Additional_storage=50,
            UnitPrice=12000,
            SuscriptionAmount=14160,
            TaxPercentage=18,
            TaxAmount=2160,
            discount=0,
            Currency_Code="INR",
            start_date=today - timedelta(days=20),
            SubscriptionDate=today - timedelta(days=20),
            end_date=today + timedelta(days=60),
            Renewal_Date=None,
            Next_Renewal_Date=today + timedelta(days=60),
            Trial_Start_Date=None,
            Trial_End_Date=None,
            Trial_Converted_Date=None,
            Grace_Period_Days=7,
            Cancelled_Date=None,
            Cancellation_Reason=None,
            Suspended_Date=None,
            Suspension_Reason=None,
            status="active",
            is_trial=False,
            Auto_Renewal_Flag=True,
            Last_Payment_Status="paid",
        )
        self.assertEqual(normalize_lifecycle_status(active_sub, today=today), ("active", "Active"))
        row = serialize_subscription_lifecycle_row(active_sub)
        self.assertEqual(row["Tenant_Code"], "ACC-008")
        self.assertEqual(row["Total_Licensed_Users"], 30)
        self.assertEqual(row["Total_Storage_GB"], 150)
        self.assertEqual(row["Last_Payment_Status"], "Paid")
        self.assertTrue(row["SubInvoicePaidFlag"])

        suspended_sub = SimpleNamespace(**{**active_sub.__dict__, "status": "suspended", "Suspended_Date": timezone.now(), "Suspension_Reason": "Overdue invoice"})
        self.assertEqual(normalize_lifecycle_status(suspended_sub, today=today), ("suspended", "Suspended"))
        steps = build_lifecycle_stepper(suspended_sub)
        self.assertEqual(steps[-1]["label"], "Suspended")
        self.assertEqual(steps[-1]["status"], "suspended")

    def test_auto_renewal_post_and_suspend_updates_fields(self):
        from datetime import date, timedelta
        from CRMSuperAdmin.views import SubscriptionAutoRenewalUpdate, SubscriptionSuspend

        today = date(2026, 12, 2)
        sub_obj = SimpleNamespace(
            id=21,
            Subscription_Id="SUB-021",
            Plan_Id=SimpleNamespace(id=3, Plantype="paid"),
            Plan_Id_id=3,
            Plan_Name="Growth",
            Product_Id_id=1,
            status="active",
            SubscriptionPeriod="monthly",
            UnitPrice=1000,
            SuscriptionAmount=1000,
            Currency_Code="INR",
            Base_Users=10,
            Basestorage_Size=20,
            start_date=today - timedelta(days=5),
            end_date=today + timedelta(days=25),
            Next_Renewal_Date=today + timedelta(days=25),
            Trial_Start_Date=None,
            Trial_End_Date=None,
            Trial_Converted_Date=None,
            Suspended_Date=None,
            Suspension_Reason=None,
            Cancelled_Date=None,
            Cancellation_Reason=None,
            Auto_Renewal_Flag=False,
            Last_Payment_Status="paid",
            is_trial=False,
            Updated_By=None,
            Updated_Date=None,
            save=MagicMock(),
        )

        with (
            patch("CRMSuperAdmin.views.get_admin_user", return_value=self.admin_user),
            patch("CRMSuperAdmin.views.get_subscription", return_value=sub_obj),
            patch("CRMSuperAdmin.views.create_subscription_history") as hist_mock,
            patch("django.db.transaction.Atomic.__enter__", return_value=None),
            patch("django.db.transaction.Atomic.__exit__", return_value=None),
        ):
            req = self.factory.post(
                "/default/superadmin/SubscriptionAutoRenewalUpdate/",
                {"Subscription_Id": 21, "Auto_Renewal_Flag": True},
                format="json",
            )
            force_authenticate(req, user=self.admin_user)
            resp = SubscriptionAutoRenewalUpdate.as_view()(req, tenant_name="default")
            self.assertEqual(resp.status_code, 200)
            self.assertTrue(sub_obj.Auto_Renewal_Flag)
            hist_mock.assert_called_once()

            req_susp = self.factory.post(
                "/default/superadmin/SubscriptionSuspend/",
                {"Subscription_Id": 21, "Remarks": "Non-payment"},
                format="json",
            )
            force_authenticate(req_susp, user=self.admin_user)
            resp_susp = SubscriptionSuspend.as_view()(req_susp, tenant_name="default")
            self.assertEqual(resp_susp.status_code, 200)
            self.assertEqual(sub_obj.status, "suspended")
            self.assertEqual(sub_obj.Suspension_Reason, "Non-payment")
            self.assertIsNotNone(sub_obj.Suspended_Date)
            self.assertFalse(sub_obj.Auto_Renewal_Flag)

    def test_celery_lifecycle_transition_task_registered(self):
        from CRMSuperAdmin.tasks import process_subscription_lifecycle_transitions

        self.assertEqual(
            process_subscription_lifecycle_transitions.name,
            "CRMSuperAdmin.tasks.process_subscription_lifecycle_transitions",
        )


class DashboardTenantManagementSourceTests(SimpleTestCase):
    """Verify dashboard APIs read tenant metrics directly from tenant_management models."""

    def test_dashboard_services_import_tenant_management_models(self):
        from tenant_management.models import (
            TenantApplication,
            TenantLifecycleProfile,
        )
        from CRMSuperAdmin.DashboardService import (
            Analytics_Dashboard,
            Instance_Analytics,
            revenue_subscription_analytics_service,
            superadmin_dashboard_service,
        )

        self.assertIs(superadmin_dashboard_service.TenantLifecycleProfile, TenantLifecycleProfile)
        self.assertIs(superadmin_dashboard_service.TenantApplication, TenantApplication)
        self.assertIs(revenue_subscription_analytics_service.TenantLifecycleProfile, TenantLifecycleProfile)
        self.assertIs(Instance_Analytics.TenantLifecycleProfile, TenantLifecycleProfile)
        self.assertIs(Analytics_Dashboard.TenantApplication, TenantApplication)

    def test_filtered_tenant_querysets_compile_sql(self):
        from CRMSuperAdmin.DashboardService.superadmin_dashboard_service import (
            _filtered_instances_qs,
            _filtered_tenant_profiles_qs,
        )

        filters = parse_dashboard_filters(
            {"product_id": "2", "partner_id": "3", "country": "India", "customer_type": "partner"}
        )
        profiles_sql = str(_filtered_tenant_profiles_qs(filters).query)
        instances_sql = str(_filtered_instances_qs(filters).query)
        self.assertIn("tenant_lifecycle_profile", profiles_sql)
        self.assertIn("tenant_lifecycle_profile", instances_sql)

    def test_product_adoption_donut_supports_subscription_product_fallback(self):
        from CRMSuperAdmin.DashboardService.superadmin_dashboard_service import (
            _build_product_adoption_donut,
        )

        prod = SimpleNamespace(id=5, Product_Name="Education CRM", Product_Code="EDU")
        inst1 = SimpleNamespace(id=1, Product_Id=prod, Product_Id_id=5, Subscription_Id_id=None, Subscription_Id=None, product_type="education")
        inst2 = SimpleNamespace(id=2, Product_Id=None, Product_Id_id=None, Subscription_Id_id=10, Subscription_Id=SimpleNamespace(Product_Id=prod), product_type=None)

        qs = MagicMock()
        qs.select_related.return_value = [inst1, inst2]
        res = _build_product_adoption_donut(qs, 2)
        self.assertEqual(res["total_active_tenants"], 2)
        self.assertEqual(len(res["segments"]), 1)
        self.assertEqual(res["segments"][0]["active_tenants"], 2)
        self.assertEqual(res["segments"][0]["pct"], 100.0)

    def test_build_tenant_details_list_reads_from_tenant_management(self):
        from datetime import date, datetime, timezone as dt_tz
        from CRMSuperAdmin.DashboardService.superadmin_dashboard_service import (
            _build_tenant_details_list,
        )

        prod = SimpleNamespace(id=5, Product_Name="Education CRM", Product_Code="EDU")
        inst1 = SimpleNamespace(
            id=11,
            Product_Id=prod,
            Product_Id_id=5,
            status="active",
            Domain_Name="alpha.pegatto.com",
            Database_Name="alpha_db",
            Customer_Name="Alpha School",
            Customer_Email="alpha@alpha.edu",
            Created_Date=datetime(2026, 5, 1, 10, 0, 0, tzinfo=dt_tz.utc),
            Tenent_Id=101,
            product_type="education",
        )
        inst2 = SimpleNamespace(
            id=12,
            Product_Id=None,
            Product_Id_id=None,
            status="active",
            Domain_Name="beta.pegatto.com",
            Database_Name="beta_db",
            Customer_Name="Beta Academy",
            Customer_Email="beta@beta.edu",
            Created_Date=datetime(2026, 6, 1, 10, 0, 0, tzinfo=dt_tz.utc),
            Tenent_Id=102,
            product_type="Pegatto CRM",
        )
        prof1 = SimpleNamespace(
            id=1,
            tenant_code="TEN-101",
            tenant_name="Alpha School",
            product_name="Education CRM",
            plan_name="Base plan",
            status="Active",
            instance=inst1,
            application=None,
            subdomain=None,
            database_name=None,
            since_date=date(2026, 5, 1),
            next_renewal_date=date(2027, 5, 1),
            primary_contact_name="Alice",
            primary_contact_email="alice@alpha.edu",
            primary_contact_phone="9999999999",
        )

        profiles_qs = MagicMock()
        profiles_filtered = MagicMock()
        profiles_filtered.order_by.return_value = [prof1]
        profiles_qs.filter.return_value = profiles_filtered

        instances_qs = MagicMock()
        instances_qs.filter.return_value = [inst1, inst2]

        core = {
            "tenant_profiles_qs": profiles_qs,
            "instances_qs": instances_qs,
        }
        filters = {
            "end_date": date(2026, 12, 2),
            "end_dt": datetime(2026, 12, 2, 23, 59, 59, tzinfo=dt_tz.utc),
        }

        details = _build_tenant_details_list(core, filters)
        self.assertEqual(len(details), 2)
        self.assertEqual(details[0]["source"], "tenant_management")
        self.assertEqual(details[0]["tenant_code"], "TEN-101")
        self.assertEqual(details[0]["tenant_name"], "Alpha School")
        self.assertEqual(details[0]["subdomain"], "alpha.pegatto.com")
        self.assertEqual(details[1]["source"], "tenant_management")
        self.assertEqual(details[1]["tenant_code"], "TEN-102")
        self.assertEqual(details[1]["tenant_name"], "Beta Academy")
        self.assertEqual(details[1]["product_name"], "Pegatto CRM")

    def test_plan_customer_distribution_reads_from_tenant_management(self):
        from datetime import datetime, timezone as dt_tz
        from CRMSuperAdmin.DashboardService.revenue_subscription_analytics_service import (
            _build_plan_customer_distribution,
        )

        plan_prem = SimpleNamespace(Plan_Name="Premium Plan")
        sub1 = SimpleNamespace(id=10, Plan_Id_id=2, Plan_Id=plan_prem, Plan_Name="Premium Plan")
        inst1 = SimpleNamespace(id=1, Subscription_Id_id=10, Subscription_Id=sub1)
        inst2 = SimpleNamespace(id=2, Subscription_Id_id=10, Subscription_Id=sub1)
        inst3 = SimpleNamespace(
            id=3,
            Subscription_Id_id=None,
            Subscription_Id=None,
            lifecycle_profile=SimpleNamespace(plan_name="Standard"),
        )

        active_instances_qs = MagicMock()
        active_instances_qs.filter.return_value = [inst1, inst2, inst3]
        end_dt = datetime(2026, 12, 2, 23, 59, 59, tzinfo=dt_tz.utc)

        dist = _build_plan_customer_distribution(
            MagicMock(),
            end_dt,
            active_instances_qs=active_instances_qs,
            tenant_profiles_qs=MagicMock(),
        )
        self.assertEqual(dist["total_active_tenants"], 3)
        by_name = {s["plan_name"]: s for s in dist["segments"]}
        self.assertEqual(by_name["Premium Plan"]["customers_count"], 2)
        self.assertEqual(by_name["Standard"]["customers_count"], 1)

    @patch("CRMSuperAdmin.DashboardService.Instance_Analytics.Subscriptions")
    @patch("CRMSuperAdmin.DashboardService.Instance_Analytics.Instance_Creation")
    @patch("CRMSuperAdmin.DashboardService.Instance_Analytics.TenantLifecycleProfile")
    def test_instance_analytics_fleet_tenant_details_reads_from_tenant_management(
        self, mock_tlp, mock_ic, mock_subs
    ):
        from datetime import date, datetime, timezone as dt_tz
        from CRMSuperAdmin.DashboardService.Instance_Analytics import (
            get_fleet_tenant_details,
        )

        prod = SimpleNamespace(id=3, Product_Name="Education CRM", Product_Code="EDU")
        plan = SimpleNamespace(Plan_Name="Enterprise", billing_cycle="monthly")
        sub = SimpleNamespace(
            id=50,
            Plan_Id=plan,
            Plan_Name="Enterprise",
            No_Of_Users=25,
            SuscriptionAmount=5000,
            SubscriptionPeriod="monthly",
            is_trial=False,
            Customer_Id_id=9,
            end_date=date(2027, 1, 15),
        )
        inst = SimpleNamespace(
            id=7,
            Product_Id=prod,
            Product_Id_id=3,
            Subscription_Id_id=50,
            Customer_Id_id=9,
            status="active",
            Domain_Name="school.pegatto.com",
            Database_Name="tenant_school",
            Customer_Name="Sunrise School",
            Customer_Email="admin@sunrise.edu",
            Created_Date=datetime(2026, 6, 1, tzinfo=dt_tz.utc),
            Tenent_Id=77,
            product_type="education",
        )
        prof = SimpleNamespace(
            id=1,
            tenant_code="TEN-77",
            tenant_name="Sunrise School",
            product_name="Education CRM",
            plan_name="Standard",
            status="Active",
            instance=inst,
            instance_id=7,
            application=None,
            application_id=None,
            subdomain="school",
            database_name="tenant_school",
            since_date=date(2026, 6, 1),
            next_renewal_date=date(2027, 1, 15),
            primary_contact_name="Principal",
            primary_contact_email="admin@sunrise.edu",
            primary_contact_phone="9999999999",
        )

        mock_tlp.objects.select_related.return_value.order_by.return_value = [prof]
        mock_ic.objects.filter.return_value.select_related.return_value.order_by.return_value = [inst]
        mock_subs.objects.filter.return_value.select_related.return_value = [sub]

        details = get_fleet_tenant_details()
        self.assertEqual(len(details), 1)
        self.assertEqual(details[0]["source"], "tenant_management")
        self.assertEqual(details[0]["tenant_name"], "Sunrise School")
        self.assertEqual(details[0]["plan_name"], "Enterprise")
        self.assertEqual(details[0]["seats"], 25)
        self.assertEqual(details[0]["account_id"], 9)
        self.assertEqual(details[0]["mrr"], 5000.0)


class SubscriptionRenewalManagementTests(SimpleTestCase):
    """Tests for the Renewals & Expiry APIs and 6-step Manual Renewal Workflow."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.admin_user = SimpleNamespace(
            is_authenticated=True,
            is_staff=True,
            is_superuser=True,
            pk=1,
            id=1,
            username="superadmin",
            email="superadmin@pegatto.local",
        )

    def test_renewal_urls_and_permissions(self):
        from CRMSuperAdmin.views import (
            RenewalBatchProcessAPI,
            RenewalDetailAPI,
            RenewalExportAPI,
            RenewalFilterAPI,
            RenewalKPIAPI,
            RenewalModifyTermsAPI,
            RenewalPaymentRecordAPI,
            RenewalPreviewAPI,
            RenewalProcessAPI,
            RenewalQuoteGenerateAPI,
            RenewalReminderSendAPI,
            SubscriptionAutoRenewalUpdate,
        )

        url_cases = [
            ("renewal-filter", {}, RenewalFilterAPI, "post"),
            ("renewal-kpi", {}, RenewalKPIAPI, "get"),
            ("renewal-export", {}, RenewalExportAPI, "get"),
            ("renewal-detail", {}, RenewalDetailAPI, "get"),
            ("renewal-detail-pk", {"pk": 1001}, RenewalDetailAPI, "get"),
            ("renewal-preview", {}, RenewalPreviewAPI, "post"),
            ("renewal-process", {}, RenewalProcessAPI, "post"),
            ("renewal-batch-process", {}, RenewalBatchProcessAPI, "post"),
            ("renewal-modify-terms", {}, RenewalModifyTermsAPI, "patch"),
            ("renewal-quote-generate", {}, RenewalQuoteGenerateAPI, "post"),
            ("renewal-payment-record", {}, RenewalPaymentRecordAPI, "post"),
            ("renewal-reminder-send", {}, RenewalReminderSendAPI, "post"),
            ("SubscriptionAutoRenewUpdate", {}, SubscriptionAutoRenewalUpdate, "patch"),
        ]

        for name, extra_kwargs, view_cls, method in url_cases:
            url = reverse(name, kwargs={"tenant_name": "default", **extra_kwargs})
            self.assertEqual(resolve(url).func.view_class, view_cls)
            req = getattr(self.factory, method)(url)
            resp = view_cls.as_view()(req, tenant_name="default")
            self.assertIn(resp.status_code, (401, 403))

    def test_renewal_filter_queryset_compiles_all_tabs_and_filters(self):
        from CRMSuperAdmin.services.subscription_renewal_service import (
            filter_subscription_renewals_qs,
        )

        for tab in (
            "all",
            "upcoming",
            "due_this_week",
            "auto_renew",
            "manual",
            "grace_overdue",
        ):
            qs = filter_subscription_renewals_qs({
                "tab": tab,
                "Product": "CRM",
                "Plan": "Enterprise",
                "Cycle": "Monthly",
                "search": "Firstsource",
                "sort_by": "renewal_date",
                "sort_dir": "asc",
            })
            self.assertTrue(len(str(qs.query)) > 0)

    def test_renewal_kpi_and_status_classification(self):
        from datetime import timedelta
        from django.utils import timezone
        from CRMSuperAdmin.services.subscription_renewal_service import (
            build_renewal_kpi,
            normalize_renewal_status,
        )

        today = timezone.localdate()
        sub_upcoming = SimpleNamespace(
            status="active",
            is_trial=False,
            Auto_Renewal_Flag=True,
            SuscriptionAmount=200080,
            Grace_Period_Days=7,
            Cancelled_Date=None,
            Suspended_Date=None,
            Trial_End_Date=None,
            end_date=today + timedelta(days=32),
            Next_Renewal_Date=today + timedelta(days=32),
        )
        sub_due = SimpleNamespace(**{
            **sub_upcoming.__dict__,
            "Auto_Renewal_Flag": False,
            "SuscriptionAmount": 50000,
            "end_date": today + timedelta(days=3),
            "Next_Renewal_Date": today + timedelta(days=3),
        })
        sub_overdue = SimpleNamespace(**{
            **sub_upcoming.__dict__,
            "status": "grace_period",
            "Auto_Renewal_Flag": False,
            "SuscriptionAmount": 25000,
            "end_date": today - timedelta(days=2),
            "Next_Renewal_Date": today - timedelta(days=2),
        })

        self.assertEqual(normalize_renewal_status(sub_upcoming, today=today), ("upcoming", "Upcoming"))
        self.assertEqual(normalize_renewal_status(sub_due, today=today), ("due_this_week", "Due This Week"))
        self.assertEqual(normalize_renewal_status(sub_overdue, today=today), ("grace_period", "Grace Period"))

        with patch(
            "CRMSuperAdmin.services.subscription_renewal_service.filter_subscription_renewals_qs",
            return_value=[sub_upcoming, sub_due, sub_overdue],
        ):
            kpi = build_renewal_kpi({})
            self.assertEqual(kpi["tracked_subscriptions"], 3)
            self.assertEqual(kpi["pipeline_amount"], 275080.0)
            self.assertEqual(kpi["auto_renew_enabled_count"], 1)
            self.assertEqual(kpi["auto_renew_pct"], 33.3)
            self.assertEqual(kpi["due_in_7_days_count"], 1)
            self.assertEqual(kpi["overdue_expired_count"], 1)

    def test_manual_renewal_steps_2_and_3_fetch_and_calculate_amount(self):
        from datetime import timedelta
        from django.utils import timezone
        from CRMSuperAdmin.services.subscription_renewal_service import (
            calculate_renewal_amount,
            fetch_subscription_renewal_context,
        )

        today = timezone.localdate()
        addon_qs = MagicMock()
        addon_qs.filter.return_value = [
            SimpleNamespace(
                id=11,
                Addon_Code="ADD-AI",
                Addon_Name="AI Copilot",
                Billing_Cycle="monthly",
                Price=2000,
                TaxPercentage=18,
                TotalAmount=2360,
                Currency_code="INR",
            )
        ]
        user_pack_qs = MagicMock()
        user_pack_qs.filter.return_value = [
            SimpleNamespace(
                id=21,
                AdditionalUser_Id="AUS001",
                No_Of_Users=5,
                Amount_Per_User=500,
                Total_Amount=2500,
            )
        ]
        storage_qs = MagicMock()
        storage_qs.filter.return_value = [
            SimpleNamespace(
                id=31,
                Storage_Id="STR001",
                Name="50 GB Extra",
                Storage_Size=50,
                Price=1000,
                TotalAmount=1180,
            )
        ]

        plan = SimpleNamespace(
            id=4,
            Plan_Id="PLN004",
            Plan_Name="CRM Education Enterprise Plan",
            billing_cycle="Monthly",
            Plantype="Paid",
            UnitPrice=10000,
            Planmonth_price=10000,
            Planyear_price=100000,
            TotalAmount=11800,
            TaxPercentage=18,
            No_Of_Users=20,
            AllocatedStorage=100,
            Currency_Type="INR",
        )
        sub_1001 = SimpleNamespace(
            id=1001,
            Subscription_Id="SUB1001",
            Subscription_Name="Firstsource CRM",
            Organization_Id=SimpleNamespace(id=1, Organization_Name="Pegatto Org"),
            Organization_Id_id=1,
            Customer_Id=SimpleNamespace(id=45, Account_Id="TEN-45", Organization_Name="Firstsource", Contact_Name="Ravi", Mail="billing@firstsource.test", Phone_No="9999999999"),
            Customer_Id_id=45,
            Customer_Name="Firstsource",
            Product_Id=SimpleNamespace(id=2, Product_Name="CRM", Product_Code="CRM"),
            Product_Id_id=2,
            Plan_Id=plan,
            Plan_Id_id=4,
            Scheduled_Plan_Id=None,
            Scheduled_Plan_Id_id=None,
            Plan_Name="CRM Education Enterprise Plan",
            SubscriptionPeriod="Monthly",
            Base_Users=20,
            Additional_users=5,
            Basestorage_Size=100,
            Additional_storage=50,
            UnitPrice=10000,
            SuscriptionAmount=18290,
            discount=0,
            TaxPercentage=18,
            TaxAmount=2790,
            Currency_Code="INR",
            start_date=today - timedelta(days=20),
            end_date=today + timedelta(days=10),
            Renewal_Date=None,
            Next_Renewal_Date=today + timedelta(days=10),
            Trial_Start_Date=None,
            Trial_End_Date=None,
            Grace_Period_Days=7,
            status="active",
            is_trial=False,
            Auto_Renewal_Flag=True,
            previous_subscription_id=None,
            Renewal_Remarks="",
            AllocatedAddons=addon_qs,
            Addtionaluser_Id=user_pack_qs,
            Storage_Id=storage_qs,
        )

        ctx = fetch_subscription_renewal_context(sub_1001)
        self.assertEqual(ctx["subscription"]["Subscription_Id"], "SUB1001")
        self.assertEqual(ctx["customer"]["Customer_Name"], "Firstsource")
        self.assertEqual(ctx["users"]["Total_Licensed_Users"], 25)
        self.assertEqual(ctx["storage"]["Total_Storage_GB"], 150)
        self.assertEqual(len(ctx["addons"]), 1)

        calc = calculate_renewal_amount(sub_1001, {"Discount_Amount": 500})
        # Plan (10000) + Addon (2000) + Users (2500) + Storage (1000) = 15500
        # Less 500 discount = 15000 taxable; + 18% GST (2700) = 17700
        self.assertEqual(calc["plan_base_amount"], 10000.0)
        self.assertEqual(calc["addons_amount"], 2000.0)
        self.assertEqual(calc["users_amount"], 2500.0)
        self.assertEqual(calc["storage_amount"], 1000.0)
        self.assertEqual(calc["subtotal"], 15500.0)
        self.assertEqual(calc["discount_amount"], 500.0)
        self.assertEqual(calc["taxable_amount"], 15000.0)
        self.assertEqual(calc["tax_amount"], 2700.0)
        self.assertEqual(calc["net_amount"], 17700.0)
        self.assertEqual(calc["_start_date_obj"], sub_1001.end_date + timedelta(days=1))

    def test_manual_renewal_steps_4_5_6_creates_sub1002_linked_to_sub1001(self):
        from datetime import timedelta
        from django.utils import timezone
        from CRMSuperAdmin.services.subscription_renewal_service import (
            process_manual_renewal,
        )

        today = timezone.localdate()
        end_dt = today + timedelta(days=5)
        plan = SimpleNamespace(
            id=4,
            Plan_Id="PLN004",
            Plan_Name="CRM Enterprise",
            billing_cycle="Monthly",
            Plantype="Paid",
            UnitPrice=10000,
            Planmonth_price=10000,
            Planyear_price=100000,
            TotalAmount=11800,
            TaxPercentage=18,
            No_Of_Users=20,
            AllocatedStorage=100,
            Currency_Type="INR",
        )
        cust = SimpleNamespace(
            id=45,
            Account_Id="TEN-45",
            Organization_Name="Firstsource",
            Contact_Name="Ravi",
            Mail="billing@firstsource.test",
            Phone_No="9999999999",
            Next_Renewal=None,
            Subscribed_Plan=None,
            Account_Status=None,
            save=MagicMock(),
        )
        m2m_empty = MagicMock()
        m2m_empty.filter.return_value = []
        m2m_empty.all.return_value = []

        sub_1001 = SimpleNamespace(
            id=1001,
            Subscription_Id="SUB1001",
            Subscription_Name="Firstsource CRM",
            Organization_Id=SimpleNamespace(id=1, Organization_Name="Pegatto Org"),
            Organization_Id_id=1,
            Customer_Id=cust,
            Customer_Id_id=45,
            Customer_Name="Firstsource",
            Product_Id=SimpleNamespace(id=2, Product_Name="CRM", Product_Code="CRM"),
            Product_Id_id=2,
            Plan_Id=plan,
            Plan_Id_id=4,
            Scheduled_Plan_Id=None,
            Scheduled_Plan_Id_id=None,
            Plan_Name="CRM Enterprise",
            SubscriptionPeriod="Monthly",
            Base_Users=20,
            Additional_users=0,
            Basestorage_Size=100,
            Additional_storage=0,
            Additional_Addon=None,
            UnitPrice=10000,
            SuscriptionAmount=11800,
            discount=0,
            TaxPercentage=18,
            TaxAmount=1800,
            Server_cost=0,
            Operation_cost=0,
            Currency_Code="INR",
            start_date=today - timedelta(days=25),
            end_date=end_dt,
            Renewal_Date=None,
            Next_Renewal_Date=end_dt,
            Trial_Start_Date=None,
            Trial_End_Date=None,
            Grace_Period_Days=7,
            status="active",
            is_trial=False,
            Is_Archived=False,
            Auto_Renewal_Flag=True,
            previous_subscription_id=None,
            Renewal_Remarks="",
            AllocatedAddons=m2m_empty,
            Addtionaluser_Id=m2m_empty,
            Storage_Id=m2m_empty,
            tenant_applications=MagicMock(),
            save=MagicMock(),
        )

        created_new_sub = SimpleNamespace(
            id=1002,
            Subscription_Id="SUB1002",
            previous_subscription=sub_1001,
            previous_subscription_id=1001,
            Plan_Id=plan,
            Plan_Id_id=4,
            Plan_Name="CRM Enterprise",
            status="active",
            start_date=end_dt + timedelta(days=1),
            end_date=end_dt + timedelta(days=31),
            Next_Renewal_Date=end_dt + timedelta(days=32),
            Last_Payment_Status="paid",
            Auto_Renewal_Flag=True,
            SubscriptionPeriod="Monthly",
            SuscriptionAmount=11800.0,
            Additional_users=0,
            AllocatedAddons=MagicMock(),
            Storage_Id=MagicMock(),
            Addtionaluser_Id=MagicMock(),
        )

        mock_subs_qs = MagicMock()
        mock_subs_qs.filter.return_value.first.return_value = None

        mock_invoice = SimpleNamespace(id=501, Invoice_Id="INV000000501", NetAmount=11800.0, Payment_Status="Paid", items=MagicMock(), save=MagicMock())
        mock_payment = SimpleNamespace(id=601, Payment_Id="PAY000000601", paid_amount=11800.0, Payment_Mode="UPI", status="success", save=MagicMock())
        mock_renewal = SimpleNamespace(id=701, Renewal_Id="REN000000701", Renewal_Status="completed", Payment_Status="paid")

        def _next_id(model_cls, field_name, prefix, width=9):
            return {"SUB": "SUB1002", "INV": "INV000000501", "PAY": "PAY000000601", "REN": "REN000000701"}[prefix]

        with (
            patch("django.db.transaction.Atomic.__enter__", return_value=None),
            patch("django.db.transaction.Atomic.__exit__", return_value=None),
            patch("CRMSuperAdmin.services.subscription_renewal_service.resolve_subscription", return_value=sub_1001),
            patch("CRMSuperAdmin.services.subscription_renewal_service.Subscriptions.objects", mock_subs_qs),
            patch("CRMSuperAdmin.services.subscription_renewal_service._next_prefixed_id", side_effect=_next_id),
            patch("CRMSuperAdmin.services.subscription_renewal_service.Invoice.objects.create", return_value=mock_invoice),
            patch("CRMSuperAdmin.services.subscription_renewal_service.InvoiceLineItem.objects.create"),
            patch("CRMSuperAdmin.services.subscription_renewal_service.Payments.objects.create", return_value=mock_payment),
            patch("CRMSuperAdmin.services.subscription_renewal_service.Renewal.objects.create", return_value=mock_renewal) as ren_create,
            patch("CRMSuperAdmin.services.subscription_renewal_service._record_history") as hist_mock,
        ):
            mock_subs_qs.create.return_value = created_new_sub
            res = process_manual_renewal("SUB1001", self.admin_user, {"Payment_Mode": "UPI", "Transaction_No": "UTR123"})

            self.assertEqual(res["mode"], "completed")
            create_kwargs = mock_subs_qs.create.call_args.kwargs
            self.assertEqual(create_kwargs["Subscription_Id"], "SUB1002")
            self.assertIs(create_kwargs["previous_subscription"], sub_1001)
            self.assertEqual(create_kwargs["status"], "active")
            self.assertEqual(create_kwargs["start_date"], end_dt + timedelta(days=1))
            self.assertEqual(create_kwargs["Last_Payment_Status"], "paid")
            self.assertTrue(sub_1001.Is_Archived)
            self.assertFalse(sub_1001.Auto_Renewal_Flag)
            ren_kwargs = ren_create.call_args.kwargs
            self.assertIs(ren_kwargs["old_Subscription_id"], sub_1001)
            self.assertIs(ren_kwargs["new_Subscription_id"], created_new_sub)
            self.assertEqual(hist_mock.call_count, 2)

    def test_scheduled_renewal_reminder_task_registered(self):
        from CRMSuperAdmin.tasks import send_scheduled_renewal_reminders

        self.assertEqual(
            send_scheduled_renewal_reminders.name,
            "CRMSuperAdmin.tasks.send_scheduled_renewal_reminders",
        )

    def test_customer_pays_path_creates_pending_invoice_without_activating_sub1002(self):
        from datetime import timedelta
        from django.utils import timezone
        from CRMSuperAdmin.services.subscription_renewal_service import (
            process_manual_renewal,
        )

        today = timezone.localdate()
        plan = SimpleNamespace(
            id=4,
            Plan_Id="PLN004",
            Plan_Name="CRM Enterprise",
            billing_cycle="Monthly",
            Plantype="Paid",
            UnitPrice=10000,
            Planmonth_price=10000,
            Planyear_price=100000,
            TotalAmount=11800,
            TaxPercentage=18,
            No_Of_Users=20,
            AllocatedStorage=100,
            Currency_Type="INR",
        )
        m2m_empty = MagicMock()
        m2m_empty.filter.return_value = []
        sub_1001 = SimpleNamespace(
            id=1001,
            Subscription_Id="SUB1001",
            Subscription_Name="Firstsource CRM",
            Organization_Id=SimpleNamespace(id=1, Organization_Name="Pegatto Org"),
            Organization_Id_id=1,
            Customer_Id=SimpleNamespace(id=45, Account_Id="TEN-45", Organization_Name="Firstsource", Contact_Name="Ravi", Mail="billing@firstsource.test", Phone_No="9999999999"),
            Customer_Id_id=45,
            Customer_Name="Firstsource",
            Product_Id=SimpleNamespace(id=2, Product_Name="CRM", Product_Code="CRM"),
            Product_Id_id=2,
            Plan_Id=plan,
            Plan_Id_id=4,
            Scheduled_Plan_Id=None,
            Scheduled_Plan_Id_id=None,
            Plan_Name="CRM Enterprise",
            SubscriptionPeriod="Monthly",
            Base_Users=20,
            Additional_users=0,
            Basestorage_Size=100,
            Additional_storage=0,
            UnitPrice=10000,
            SuscriptionAmount=11800,
            discount=0,
            TaxPercentage=18,
            TaxAmount=1800,
            Currency_Code="INR",
            start_date=today - timedelta(days=25),
            end_date=today + timedelta(days=5),
            Renewal_Date=None,
            Next_Renewal_Date=today + timedelta(days=5),
            Trial_Start_Date=None,
            Trial_End_Date=None,
            Grace_Period_Days=7,
            status="active",
            is_trial=False,
            Auto_Renewal_Flag=False,
            previous_subscription_id=None,
            Renewal_Remarks="",
            AllocatedAddons=m2m_empty,
            Addtionaluser_Id=m2m_empty,
            Storage_Id=m2m_empty,
        )
        mock_subs_qs = MagicMock()
        mock_subs_qs.filter.return_value.first.return_value = None
        mock_invoice = SimpleNamespace(id=502, Invoice_Id="INV000000502", NetAmount=11800.0, Payment_Status="Pending")
        mock_pinv = SimpleNamespace(id=802, Invoice_No="INV000000802", Total_Amount=11800.0, Status="Pending")
        mock_ren = SimpleNamespace(id=702, Renewal_Id="REN000000702", Renewal_Status="pending_payment", Payment_Status="pending")

        with (
            patch("django.db.transaction.Atomic.__enter__", return_value=None),
            patch("django.db.transaction.Atomic.__exit__", return_value=None),
            patch("CRMSuperAdmin.services.subscription_renewal_service.resolve_subscription", return_value=sub_1001),
            patch("CRMSuperAdmin.services.subscription_renewal_service.Subscriptions.objects", mock_subs_qs),
            patch("CRMSuperAdmin.services.subscription_renewal_service._next_prefixed_id", side_effect=["INV000000502", "REN000000702"]),
            patch("CRMSuperAdmin.services.subscription_renewal_service.Invoice.objects.create", return_value=mock_invoice),
            patch("CRMSuperAdmin.services.subscription_renewal_service.InvoiceLineItem.objects.create"),
            patch("CRMSuperAdmin.services.subscription_renewal_service.PurchaseActivation.objects.filter") as pa_mock,
            patch("CRMSuperAdmin.services.subscription_renewal_service.PurchaseInvoice.objects.create", return_value=mock_pinv),
            patch("CRMSuperAdmin.services.subscription_renewal_service.Renewal.objects.create", return_value=mock_ren),
            patch("CRMSuperAdmin.services.subscription_renewal_service._record_history"),
        ):
            pa_mock.return_value.order_by.return_value.first.return_value = None
            res = process_manual_renewal("SUB1001", self.admin_user, {"Initiate_Payment_Only": True})
            self.assertEqual(res["mode"], "pending_payment")
            self.assertIsNone(res["new_subscription"])
            self.assertEqual(res["purchase_invoice"].Invoice_No, "INV000000802")
            mock_subs_qs.create.assert_not_called()

    def test_batch_renewals_isolates_failures(self):
        from CRMSuperAdmin.services.subscription_renewal_service import process_batch_renewals

        fake_old = SimpleNamespace(id=1, Subscription_Id="SUB00000001")
        fake_new = SimpleNamespace(id=2, Subscription_Id="SUB00000002")
        fake_ren = SimpleNamespace(Renewal_Id="REN000000001")
        ok_result = {
            "mode": "completed",
            "old_subscription": fake_old,
            "new_subscription": fake_new,
            "renewal": fake_ren,
            "calculation": {"net_amount": 11800.0},
        }

        with (
            patch("django.db.transaction.Atomic.__enter__", return_value=None),
            patch("django.db.transaction.Atomic.__exit__", return_value=None),
            patch(
                "CRMSuperAdmin.services.subscription_renewal_service.process_manual_renewal",
                side_effect=[ok_result, ValueError("Already renewed")],
            ),
        ):
            summary = process_batch_renewals([1, 99], self.admin_user, {"Payment_Mode": "Bank Transfer"})
            self.assertEqual(summary["total"], 2)
            self.assertEqual(summary["succeeded_count"], 1)
            self.assertEqual(summary["failed_count"], 1)
            self.assertEqual(summary["succeeded"][0]["new_subscription_no"], "SUB00000002")
            self.assertIn("Already renewed", summary["failed"][0]["error"])


class GlobalFeatureFlagTests(SimpleTestCase):
    """Tests for Global Feature Flags (ProductCategory URL/view standard, tenant-wise targeting & evaluation)."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.admin_user = SimpleNamespace(
            is_authenticated=True,
            is_staff=True,
            is_superuser=True,
            pk=1,
            id=1,
            username="superadmin",
            email="superadmin@pegatto.local",
        )

    def test_feature_flag_urls_resolve(self):
        from CRMSuperAdmin.views import (
            GlobalFeatureFlagCRUD,
            GlobalFeatureFlagEvaluateAPI,
            GlobalFeatureFlagExportAPI,
            GlobalFeatureFlagFilter,
            GlobalFeatureFlagKPIAPI,
            GlobalFeatureFlagListwithPagination,
            GlobalFeatureFlagLookupsAPI,
            GlobalFeatureFlagSearch,
            GlobalFeatureFlagTenantOverrideCRUD,
            GlobalFeatureFlagToggleAPI,
            GlobalFeatureFlaglistwithoutpaginaton,
        )

        expected = [
            ("global-feature-flag-crud", GlobalFeatureFlagCRUD),
            ("global-feature-flag-list-paginated", GlobalFeatureFlagListwithPagination),
            ("global-feature-flag-search", GlobalFeatureFlagSearch),
            ("global-feature-flag-list-without-pagination", GlobalFeatureFlaglistwithoutpaginaton),
            ("global-feature-flag-filter", GlobalFeatureFlagFilter),
            ("global-feature-flag-kpi", GlobalFeatureFlagKPIAPI),
            ("global-feature-flag-lookups", GlobalFeatureFlagLookupsAPI),
            ("global-feature-flag-export", GlobalFeatureFlagExportAPI),
            ("global-feature-flag-toggle", GlobalFeatureFlagToggleAPI),
            ("global-feature-flag-tenant-override-crud", GlobalFeatureFlagTenantOverrideCRUD),
            ("global-feature-flag-evaluate", GlobalFeatureFlagEvaluateAPI),
        ]
        for route_name, view_cls in expected:
            url = reverse(route_name, kwargs={"tenant_name": "default"})
            self.assertEqual(resolve(url).func.view_class, view_cls)

    def test_serializer_normalizes_wizard_payload_and_validates_dates(self):
        from CRMSuperAdmin.serializer import GlobalFeatureFlagSerializer

        with (
            patch("CRMSuperAdmin.serializer.ProductMaster.objects.filter") as prod_mock,
            patch("CRMSuperAdmin.serializer.ModuleMaster.objects.filter") as mod_mock,
            patch("CRMSuperAdmin.serializer.GlobalFeatureFlag.objects.filter") as dup_mock,
            patch("rest_framework.relations.PrimaryKeyRelatedField.to_internal_value", side_effect=lambda v: v),
        ):
            prod_mock.return_value.first.return_value = SimpleNamespace(pk=3)
            mod_mock.return_value.first.return_value = SimpleNamespace(pk=7)
            dup_mock.return_value.exists.return_value = False
            dup_mock.return_value.filter.return_value.exists.return_value = False

            ser = GlobalFeatureFlagSerializer(data={
                "Flag_Name": "AI_LEAD_SCORING",
                "Display_Name": "AI Lead Scoring",
                "Description": "Enable AI-based lead scoring to prioritize high-potential leads in CRM.",
                "Category": "AI / Analytics",
                "Products": ["CRM", "Education"],
                "Modules": ["Leads", "Analytics"],
                "Flag_Type": "Boolean (On/Off)",
                "Default_Status": True,
                "Default_Value": "On",
                "Key_Code": "ai.lead.scoring",
                "Environments": ["Production", "UAT"],
                "Rollout_Strategy": "Percentage Rollout",
                "Rollout_Percentage": 50,
                "Allow_Tenant_Override": True,
                "Audit_Log_Changes": True,
                "Tenant_Id": 5,
            })
            self.assertTrue(ser.is_valid(), ser.errors)
            self.assertEqual(ser.validated_data["Flag_Key"], "ai.lead.scoring")
            self.assertEqual(ser.validated_data["Flag_Type"], "boolean")
            self.assertEqual(ser.validated_data["Rollout_Strategy"], "percentage")
            self.assertEqual(ser.validated_data["Rollout_Percentage"], 50)
            self.assertEqual(ser.validated_data["Tenant_Id"], 5)
            self.assertEqual(ser.validated_data["Products"], [3])
            self.assertEqual(ser.validated_data["Modules"], [7])
            self.assertEqual(ser.validated_data["Product_Names"], ["CRM", "Education"])
            self.assertEqual(ser.validated_data["Module_Names"], ["Leads", "Analytics"])

            bad_ser = GlobalFeatureFlagSerializer(data={
                "Flag_Name": "TIME_BOUND_FLAG",
                "Display_Name": "Time Bound Flag",
                "Key_Code": "time.bound.flag",
                "Is_Time_Bound": True,
                "Start_Date": "2026-12-25T00:00:00Z",
                "End_Date": "2026-12-20T00:00:00Z",
            })
            self.assertFalse(bad_ser.is_valid())
            self.assertIn("End_Date", bad_ser.errors)

    def test_filter_feature_flags_queryset_compiles_tenant_scopes(self):
        from CRMSuperAdmin.services.feature_flag_service import filter_feature_flags_qs

        with patch(
            "CRMSuperAdmin.services.feature_flag_service.resolve_tenant_from_params",
            return_value=(SimpleNamespace(id=5, tenant_name="Google"), 5),
        ):
            for scope in ("", "global", "tenant"):
                qs, _, tid = filter_feature_flags_qs({
                    "Tenant_Id": 5,
                    "scope": scope,
                    "Category": "AI / Analytics",
                    "Flag_Type": "boolean",
                    "Rollout_Strategy": "percentage",
                    "Status": "Active",
                    "search": "lead",
                })
                self.assertEqual(tid, 5)
                self.assertTrue(len(str(qs.query)) > 0)

    def test_tenant_wise_evaluation_overrides_environments_dependencies_and_rules(self):
        from datetime import timedelta
        from django.utils import timezone
        from CRMSuperAdmin.services.feature_flag_service import evaluate_flag_for_tenant

        tenant_google = SimpleNamespace(id=5, tenant_code="TEN-005", tenant_name="Google", subdomain="google", plan_name="Enterprise")
        tenant_other = SimpleNamespace(id=9, tenant_code="TEN-009", tenant_name="Acme", subdomain="acme", plan_name="Starter")

        empty_m2m = MagicMock()
        empty_m2m.filter.return_value = []
        empty_overrides = MagicMock()
        empty_overrides.filter.return_value.first.return_value = None

        # 1. Environment & selected_tenants targeting
        flag_targeted = SimpleNamespace(
            id=1,
            Flag_Id="FLG000000001",
            Tenant_Id=None,
            Flag_Key="ai.lead.scoring",
            Flag_Name="AI_LEAD_SCORING",
            Display_Name="AI Lead Scoring",
            Flag_Type="boolean",
            Category="AI / Analytics",
            Status="Active",
            Is_Draft=False,
            Is_Active=True,
            Is_Deleted=False,
            Default_Status=True,
            Default_Value="On",
            Config_Value={},
            Environments=["Production", "UAT"],
            Rollout_Strategy="selected_tenants",
            Rollout_Percentage=100,
            Target_Tenants=["Google"],
            Target_Plans=empty_m2m,
            Target_Plan_Names=[],
            Allow_Tenant_Override=True,
            Is_Time_Bound=False,
            Start_Date=None,
            End_Date=None,
            Dependent_Flags=empty_m2m,
            Rules_Config=[],
            tenant_overrides=empty_overrides,
        )

        eval_google_prod = evaluate_flag_for_tenant(flag_targeted, tenant=tenant_google, environment="Production")
        eval_google_staging = evaluate_flag_for_tenant(flag_targeted, tenant=tenant_google, environment="Staging")
        eval_other_prod = evaluate_flag_for_tenant(flag_targeted, tenant=tenant_other, environment="Production")

        self.assertTrue(eval_google_prod["Effective_Enabled"])
        self.assertFalse(eval_google_staging["Effective_Enabled"])
        self.assertEqual(eval_google_staging["Source"], "environment_excluded")
        self.assertFalse(eval_other_prod["Effective_Enabled"])
        self.assertEqual(eval_other_prod["Source"], "not_in_selected_tenants")

        # 2. Tenant-level override wins when Allow_Tenant_Override=True
        override_mock = MagicMock()
        override_mock.filter.return_value.first.return_value = SimpleNamespace(
            id=77,
            Tenant_Id=9,
            Is_Enabled=True,
            Override_Value="Beta-On",
            Config_Value={"threshold": 0.8},
            Environments=[],
            Reason="Early access for Acme",
        )
        flag_targeted.tenant_overrides = override_mock
        eval_other_override = evaluate_flag_for_tenant(flag_targeted, tenant=tenant_other, environment="Production")
        self.assertTrue(eval_other_override["Effective_Enabled"])
        self.assertTrue(eval_other_override["Has_Tenant_Override"])
        self.assertEqual(eval_other_override["Effective_Value"], "Beta-On")
        self.assertEqual(eval_other_override["Source"], "tenant_override")

        # 3. Time-bound expiry blocks evaluation
        flag_targeted.tenant_overrides = empty_overrides
        flag_targeted.Is_Time_Bound = True
        flag_targeted.End_Date = timezone.now() - timedelta(days=1)
        eval_expired = evaluate_flag_for_tenant(flag_targeted, tenant=tenant_google, environment="Production")
        self.assertFalse(eval_expired["Effective_Enabled"])
        self.assertEqual(eval_expired["Source"], "expired_window")

        # 4. Dependency blocking
        disabled_dep = SimpleNamespace(**{**flag_targeted.__dict__, "id": 2, "Flag_Key": "crm.base", "Is_Time_Bound": False, "Default_Status": False})
        deps_mock = MagicMock()
        deps_mock.filter.return_value = [disabled_dep]
        flag_with_dep = SimpleNamespace(**{
            **flag_targeted.__dict__,
            "id": 3,
            "Is_Time_Bound": False,
            "Rollout_Strategy": "all_tenants",
            "Dependent_Flags": deps_mock,
        })
        eval_dep_blocked = evaluate_flag_for_tenant(flag_with_dep, tenant=tenant_google, environment="Production")
        self.assertFalse(eval_dep_blocked["Effective_Enabled"])
        self.assertEqual(eval_dep_blocked["Source"], "blocked_by_dependency:crm.base")

        # 5. Rule evaluation
        flag_rule = SimpleNamespace(**{
            **flag_targeted.__dict__,
            "id": 4,
            "Is_Time_Bound": False,
            "Rollout_Strategy": "all_tenants",
            "Rules_Config": [{"name": "enterprise_v2", "attribute": "plan", "operator": "eq", "value": "Enterprise", "serve_value": "v2.0", "active": True}],
        })
        eval_rule = evaluate_flag_for_tenant(flag_rule, tenant=tenant_google, environment="Production")
        self.assertTrue(eval_rule["Effective_Enabled"])
        self.assertEqual(eval_rule["Effective_Value"], "v2.0")
        self.assertEqual(eval_rule["Source"], "rule:enterprise_v2")


class DataRetentionPolicyTests(SimpleTestCase):
    """Tests for Data Retention Policies (ProductCategory standard, tenant-wise overrides, lifecycle)."""

    def test_retention_policy_urls_resolve(self):
        from CRMSuperAdmin.views import (
            DataRetentionPolicyCRUD,
            DataRetentionPolicyEvaluateAPI,
            DataRetentionPolicyExportAPI,
            DataRetentionPolicyFilter,
            DataRetentionPolicyKPIAPI,
            DataRetentionPolicyListwithPagination,
            DataRetentionPolicyLookupsAPI,
            DataRetentionPolicySearch,
            DataRetentionPolicyToggleAPI,
            DataRetentionPolicylistwithoutpaginaton,
        )

        expected = [
            ("data-retention-policy-crud", DataRetentionPolicyCRUD),
            ("data-retention-policy-list-paginated", DataRetentionPolicyListwithPagination),
            ("data-retention-policy-search", DataRetentionPolicySearch),
            ("data-retention-policy-list-without-pagination", DataRetentionPolicylistwithoutpaginaton),
            ("data-retention-policy-filter", DataRetentionPolicyFilter),
            ("data-retention-policy-kpi", DataRetentionPolicyKPIAPI),
            ("data-retention-policy-lookups", DataRetentionPolicyLookupsAPI),
            ("data-retention-policy-export", DataRetentionPolicyExportAPI),
            ("data-retention-policy-toggle", DataRetentionPolicyToggleAPI),
            ("data-retention-policy-evaluate", DataRetentionPolicyEvaluateAPI),
        ]
        for route_name, view_cls in expected:
            url = reverse(route_name, kwargs={"tenant_name": "default"})
            self.assertEqual(resolve(url).func.view_class, view_cls)

    def test_serializer_normalizes_form_and_builds_lifecycle(self):
        from CRMSuperAdmin.models import DataRetentionPolicy
        from CRMSuperAdmin.serializer import DataRetentionPolicySerializer, build_policy_lifecycle

        with patch("CRMSuperAdmin.serializer.DataRetentionPolicy.objects.filter") as dup_mock:
            dup_mock.return_value.exists.return_value = False
            dup_mock.return_value.filter.return_value.exists.return_value = False

            ser = DataRetentionPolicySerializer(data={
                "Policy_Name": "New Retention Policy",
                "Module": "Platform",
                "Data_Type": "General",
                "Description": "Custom data retention policy.",
                "Scope": ["Student Master (Profile, Enrollment, Status)"],
                "Retention_Period": 3,
                "Retention_Unit": "Years",
                "Keep_Backup_After_Deletion": True,
                "Backup_Period_Days": 30,
                "Post_Action": "Archive (Read-Only)",
                "Tenant_Id": 5,
            })
            self.assertTrue(ser.is_valid(), ser.errors)
            self.assertEqual(ser.validated_data["Module_Name"], "Platform")
            self.assertEqual(ser.validated_data["Post_Action"], "archive_read_only")
            self.assertEqual(ser.validated_data["Scope_Items"], ["Student Master (Profile, Enrollment, Status)"])
            self.assertEqual(ser.validated_data["Tenant_Id"], 5)

        self.assertEqual(DataRetentionPolicy.compute_retention_days(3, "Years"), 1095)
        self.assertEqual(DataRetentionPolicy.compute_retention_days(6, "Months"), 180)
        self.assertEqual(DataRetentionPolicy.compute_retention_days(45, "Days"), 45)

        sample = SimpleNamespace(
            Retention_Period=3,
            Retention_Unit="Years",
            Keep_Backup_After_Deletion=True,
            Backup_Period_Days=30,
            Post_Action="archive_read_only",
        )
        lifecycle = build_policy_lifecycle(sample)
        self.assertEqual([s["label"] for s in lifecycle], ["Active (0-3 Years)", "Archive (30 Days)", "Delete (Permanent)"])

    def test_filter_queryset_compiles_tenant_scopes(self):
        from CRMSuperAdmin.services.data_retention_service import filter_retention_policies_qs

        with patch(
            "CRMSuperAdmin.services.data_retention_service.resolve_tenant_from_params",
            return_value=(SimpleNamespace(id=5, tenant_name="Google"), 5),
        ):
            for scope in ("", "global", "tenant"):
                qs, _, tid = filter_retention_policies_qs({
                    "Tenant_Id": 5,
                    "scope": scope,
                    "Module": "Education",
                    "Status": "Active",
                    "search": "Student",
                })
                self.assertEqual(tid, 5)
                self.assertTrue(len(str(qs.query)) > 0)

    def test_tenant_effective_policy_override_precedence(self):
        from CRMSuperAdmin.services.data_retention_service import resolve_effective_policies_for_tenant

        global_edu = SimpleNamespace(id=1, Tenant_Id=None, Parent_Policy_id=None, Module_Name="Education", Data_Type="Student", Retention_Period=7)
        global_crm = SimpleNamespace(id=2, Tenant_Id=None, Parent_Policy_id=None, Module_Name="CRM", Data_Type="Leads & Activities", Retention_Period=3)
        tenant_edu_ov = SimpleNamespace(id=10, Tenant_Id=5, Parent_Policy_id=1, Module_Name="Education", Data_Type="Student", Retention_Period=5)

        qs_mock = MagicMock()
        qs_mock.filter.return_value = qs_mock
        qs_mock.order_by.return_value = [tenant_edu_ov, global_crm, global_edu]

        with patch("CRMSuperAdmin.services.data_retention_service.DataRetentionPolicy.objects.filter", return_value=qs_mock):
            merged = resolve_effective_policies_for_tenant(tenant_id=5)
            self.assertEqual([p.id for p in merged], [10, 2])


from django.test import SimpleTestCase


class RenewalPaymentUpdateTests(SimpleTestCase):
    def test_renewal_model_has_tenant_subscription_id(self):
        from CRMSuperAdmin.models import Renewal

        field = Renewal._meta.get_field("TenantSubscription_Id")
        self.assertEqual(field.get_internal_type(), "IntegerField")

    def test_sync_tenant_subscription_after_renewal_payload(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch
        from CRMSuperAdmin.views import _sync_tenant_subscription_after_renewal

        product = SimpleNamespace(id=7, Product_Code="ITCRM")
        sub = SimpleNamespace(id=22, Subscription_Id="SUB000000022", Product_Id=product)
        renewal = SimpleNamespace(
            id=11,
            TenantSubscription_Id=99,
            Product_Id=product,
            new_Subscription_id=None,
        )
        fake_resp = MagicMock(status_code=200)

        with patch("CRMSuperAdmin.views._resolve_tenant_domain_for_subscription", return_value="acme"), \
             patch("CRMSuperAdmin.views.requests.patch", return_value=fake_resp) as mock_patch:
            res = _sync_tenant_subscription_after_renewal(renewal, sub)

        self.assertEqual(res, "SUCCESS")
        mock_patch.assert_called_once_with(
            url="https://backend.crmfarm.app/acme/user/TenantSubscriptionCRUD/",
            json={
                "product_id": "ITCRM",
                "subscription_extended": True,
                "subscription_extended_id": "SUB000000022",
                "id": 99,
            },
            timeout=10,
        )

    def test_sync_tenant_subscription_handles_network_error(self):
        import requests as req_lib
        from types import SimpleNamespace
        from unittest.mock import patch
        from CRMSuperAdmin.views import _sync_tenant_subscription_after_renewal

        sub = SimpleNamespace(id=22, Subscription_Id="SUB000000022", Product_Id=None)
        renewal = SimpleNamespace(id=11, TenantSubscription_Id=0, Product_Id=None, new_Subscription_id=None)

        with patch("CRMSuperAdmin.views._resolve_tenant_domain_for_subscription", return_value="acme"), \
             patch("CRMSuperAdmin.views.requests.patch", side_effect=req_lib.RequestException("timeout")):
            res = _sync_tenant_subscription_after_renewal(renewal, sub)

        self.assertEqual(res, "FAILED")

    def test_renewal_payment_update_api_requires_identifier(self):
        from rest_framework.test import APIRequestFactory
        from CRMSuperAdmin.views import RenewalPaymentUpdateAPI

        factory = APIRequestFactory()
        req = factory.post("/RenewalPaymentUpdate/", {}, format="json")
        resp = RenewalPaymentUpdateAPI.as_view()(req)
        self.assertEqual(resp.status_code, 400)

    def test_renewal_payment_update_api_processes_and_returns_200(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from rest_framework.test import APIRequestFactory
        from CRMSuperAdmin.views import RenewalPaymentUpdateAPI

        account = SimpleNamespace(id=5, Organization_Name="Acme Corp")
        proforma = SimpleNamespace(id=15, Customer_Id=account)
        renewal = SimpleNamespace(id=10, proformaInvoice_id_id=15, proformaInvoice_id=proforma, Customer_Id_id=5, Customer_Id=account)

        factory = APIRequestFactory()
        req = factory.post(
            "/RenewalPaymentUpdate/",
            {"renewal_id": 10, "payment_id": "pay_12345"},
            format="json",
        )
        with patch("CRMSuperAdmin.views.Renewal.objects.filter") as mock_ren_filter, \
             patch("CRMSuperAdmin.views._process_proforma_renewal_payment", return_value={
                 "duplicate": False,
                 "payment_id": "pay_12345",
                 "proforma_status": "Paid",
                 "renewal_status": "paid",
                 "tenant_sync": "SUCCESS",
             }) as mock_proc:
            mock_ren_filter.return_value.first.return_value = renewal
            resp = RenewalPaymentUpdateAPI.as_view()(req)

        self.assertEqual(resp.status_code, 200)
        mock_proc.assert_called_once()

    def test_razorpay_webhook_crm_proforma_renewal_flow(self):
        import hashlib
        import hmac
        import json
        from types import SimpleNamespace
        from unittest.mock import patch
        from django.test import RequestFactory
        from CRMSuperAdmin.views import RazorpayWebhookCRM, WEBHOOK_SECRET

        payload = {
            "event": "payment_link.paid",
            "payload": {
                "payment": {"entity": {"id": "pay_wh_001", "amount": 1180000}},
                "payment_link": {
                    "entity": {
                        "id": "plink_wh_001",
                        "notes": {
                            "proforma_invoice_id": "15",
                            "account_id": "5",
                            "renewal_id": "10",
                        },
                    }
                },
            },
        }
        body = json.dumps(payload).encode("utf-8")
        sig = hmac.new(WEBHOOK_SECRET.encode("utf-8"), msg=body, digestmod=hashlib.sha256).hexdigest()

        req = RequestFactory().post(
            "/RazorpayWebhookCRM/",
            data=body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=sig,
        )

        account = SimpleNamespace(id=5, Organization_Name="Acme Corp")
        proforma = SimpleNamespace(id=15, Customer_Id=account)
        renewal = SimpleNamespace(id=10, proformaInvoice_id=proforma)

        with patch("CRMSuperAdmin.views.Account.objects.filter") as mock_acc, \
             patch("CRMSuperAdmin.views.ProformaInvoice.objects.filter") as mock_prof, \
             patch("CRMSuperAdmin.views.Renewal.objects.filter") as mock_ren, \
             patch("CRMSuperAdmin.views._process_proforma_renewal_payment", return_value={
                 "duplicate": False,
                 "payment_id": "pay_wh_001",
                 "renewal_status": "paid",
                 "tenant_sync": "SUCCESS",
             }) as mock_proc:
            mock_acc.return_value.first.return_value = account
            mock_prof.return_value.first.return_value = proforma
            mock_ren.return_value.first.return_value = renewal

            resp = RazorpayWebhookCRM.as_view()(req)

        self.assertEqual(resp.status_code, 200)
        resp_data = json.loads(resp.content)
        self.assertEqual(resp_data["renewal_status"], "paid")
        self.assertEqual(resp_data["tenant_sync"], "SUCCESS")
        mock_proc.assert_called_once()

    def test_sync_tenant_subscription_include_details_matches_user_model(self):
        from datetime import date
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch
        from CRMSuperAdmin.views import _sync_tenant_subscription_after_renewal

        product = SimpleNamespace(id=7, Product_Code="ITCRM")
        plan = SimpleNamespace(id=3, Plan_Id="PLN000000003")
        old_sub = SimpleNamespace(id=21, Subscription_Id="SUB000000021")
        sub = SimpleNamespace(
            id=22,
            Subscription_Id="SUB000000022",
            Product_Id=product,
            Plan_Id=plan,
            Plan_Name="Enterprise Annual Plan Extra Long",
            start_date=date(2026, 12, 30),
            end_date=date(2027, 12, 29),
            Next_Renewal_Date=date(2027, 12, 30),
        )
        renewal = SimpleNamespace(
            id=11,
            TenantSubscription_Id=99,
            Product_Id=product,
            old_Subscription_id=old_sub,
            new_Subscription_id=sub,
            RequestedPlan_Id=plan,
        )
        fake_resp = MagicMock(status_code=200)

        with patch("CRMSuperAdmin.views._resolve_tenant_domain_for_subscription", return_value="acme"), \
             patch("CRMSuperAdmin.views.requests.patch", return_value=fake_resp) as mock_patch:
            res = _sync_tenant_subscription_after_renewal(renewal, sub, include_details=True)

        self.assertEqual(res, "SUCCESS")
        sent_payload = mock_patch.call_args.kwargs["json"]
        self.assertEqual(sent_payload["id"], 99)
        self.assertEqual(sent_payload["Status"], "active")
        self.assertEqual(sent_payload["Last_Payment_Status"], "paid")
        self.assertEqual(sent_payload["Subscription_id"], "SUB000000022")
        self.assertEqual(sent_payload["old_Subscriptionid"], "SUB000000021")
        self.assertEqual(sent_payload["Subscription_date"], "2026-12-30")
        self.assertEqual(sent_payload["Expiry_date"], "2027-12-29")
        self.assertEqual(sent_payload["Next_Renewal_Date"], "2027-12-30")
        self.assertEqual(sent_payload["Plan_name"], "Enterprise Annual Pl")
        self.assertEqual(sent_payload["Plan_Id"], "PLN000000003")
        self.assertTrue(sent_payload["subscription_extended"])

    def test_renewal_payment_update_api_invoice_flow_marks_approved(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from rest_framework.test import APIRequestFactory
        from CRMSuperAdmin.views import RenewalPaymentUpdateAPI

        account = SimpleNamespace(id=44, Organization_Name="Foyer Technology Pvt Ltd")
        invoice = SimpleNamespace(id=80, Invoice_Id="INV000000004", Customer_Id=account)
        renewal = SimpleNamespace(
            id=15,
            proformaInvoice_id_id=None,
            Invoice_id_id=80,
            Invoice_id=invoice,
            Customer_Id_id=44,
            Customer_Id=account,
        )

        req = APIRequestFactory().post(
            "/RenewalPaymentUpdate/",
            {"renewal_id": 15, "invoice_id": 80, "mark_approved": True},
            format="json",
        )
        with patch("CRMSuperAdmin.views.Renewal.objects.filter") as mock_ren_filter, \
             patch("CRMSuperAdmin.views.Invoice.objects.filter") as mock_inv_filter, \
             patch("CRMSuperAdmin.views._process_invoice_renewal_payment", return_value={
                 "duplicate": False,
                 "payment_id": "pay_001",
                 "invoice_status": "Paid",
                 "renewal_status": "Approved",
                 "subscription_status": "active",
                 "tenant_sync": "SUCCESS",
                 "user_renewal_sync": "SKIPPED",
             }) as mock_proc:
            mock_ren_filter.return_value.first.return_value = renewal
            mock_inv_filter.return_value.first.return_value = invoice
            resp = RenewalPaymentUpdateAPI.as_view()(req)

        self.assertEqual(resp.status_code, 200)
        self.assertTrue(mock_proc.call_args.kwargs["mark_approved"])

    def test_renewal_payment_update_api_invoice_not_paid_returns_400(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from rest_framework.test import APIRequestFactory
        from CRMSuperAdmin.views import RenewalPaymentUpdateAPI

        account = SimpleNamespace(id=44, Organization_Name="Foyer Technology Pvt Ltd")
        invoice = SimpleNamespace(id=80, Invoice_Id="INV000000004", Customer_Id=account)
        renewal = SimpleNamespace(
            id=15,
            proformaInvoice_id_id=None,
            Invoice_id_id=80,
            Invoice_id=invoice,
            Customer_Id_id=44,
            Customer_Id=account,
        )

        req = APIRequestFactory().post(
            "/RenewalPaymentUpdate/",
            {"renewal_id": 15, "invoice_id": 80, "mark_approved": True},
            format="json",
        )
        with patch("CRMSuperAdmin.views.Renewal.objects.filter") as mock_ren_filter, \
             patch("CRMSuperAdmin.views.Invoice.objects.filter") as mock_inv_filter, \
             patch("CRMSuperAdmin.views._process_invoice_renewal_payment", return_value={
                 "duplicate": False,
                 "not_paid": True,
                 "invoice_status": "Unpaid",
             }):
            mock_ren_filter.return_value.first.return_value = renewal
            mock_inv_filter.return_value.first.return_value = invoice
            resp = RenewalPaymentUpdateAPI.as_view()(req)

        self.assertEqual(resp.status_code, 400)

    def test_razorpay_webhook_crm_invoice_flow_uses_unified_handler(self):
        import hashlib, hmac, json
        from types import SimpleNamespace
        from unittest.mock import patch
        from django.test import RequestFactory
        from CRMSuperAdmin.views import RazorpayWebhookCRM, WEBHOOK_SECRET

        payload = {
            "event": "payment_link.paid",
            "payload": {
                "payment": {"entity": {"id": "pay_inv_001", "amount": 100}},
                "payment_link": {
                    "entity": {
                        "id": "plink_inv_001",
                        "notes": {"account_id": "44", "invoice_id": "80", "renewal_id": "15"},
                    }
                },
            },
        }
        body = json.dumps(payload).encode("utf-8")
        sig = hmac.new(WEBHOOK_SECRET.encode("utf-8"), msg=body, digestmod=hashlib.sha256).hexdigest()
        req = RequestFactory().post(
            "/RazorpayWebhookCRM/",
            data=body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=sig,
        )

        account = SimpleNamespace(id=44, Organization_Name="Foyer Technology Pvt Ltd")
        invoice = SimpleNamespace(id=80, Invoice_Id="INV000000004")
        renewal = SimpleNamespace(id=15, Invoice_id=invoice)

        with patch("CRMSuperAdmin.views.Account.objects.filter") as mock_acc, \
             patch("CRMSuperAdmin.views.Invoice.objects.filter") as mock_inv, \
             patch("CRMSuperAdmin.views.Renewal.objects.filter") as mock_ren, \
             patch("CRMSuperAdmin.views._process_invoice_renewal_payment", return_value={
                 "duplicate": False,
                 "payment_id": "pay_inv_001",
                 "invoice_status": "Paid",
                 "renewal_status": "pending",
                 "subscription_status": "active",
                 "tenant_sync": "SUCCESS",
                 "user_renewal_sync": "SKIPPED",
             }) as mock_proc:
            mock_acc.return_value.first.return_value = account
            mock_inv.return_value.first.return_value = invoice
            mock_ren.return_value.first.return_value = renewal

            resp = RazorpayWebhookCRM.as_view()(req)

        self.assertEqual(resp.status_code, 200)
        resp_data = json.loads(resp.content)
        self.assertEqual(resp_data["invoice_status"], "Paid")
        self.assertEqual(resp_data["subscription_status"], "active")
        self.assertEqual(resp_data["tenant_sync"], "SUCCESS")
        mock_proc.assert_called_once()

    def test_sync_user_side_renewal_after_payment_patches_renewal_crud(self):
        from datetime import datetime, timezone as dt_tz
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch
        from CRMSuperAdmin.views import _sync_user_side_renewal_after_payment

        old_sub = SimpleNamespace(id=21, Subscription_Id="SUB000000021")
        new_sub = SimpleNamespace(id=22, Subscription_Id="SUB000000022", Plan_Name="ERP Enterprise Plan", Plan_Id=None)
        invoice = SimpleNamespace(id=80, Invoice_Id="INV000000004")
        payment = SimpleNamespace(id=101, Payment_Id="PAY000000101")
        renewal = SimpleNamespace(
            id=15,
            Renewal_Id="REN000000001",
            old_Subscription_id=old_sub,
            new_Subscription_id=new_sub,
            RequestedPlan_Id=None,
            InvoicegenFlag=True,
            proformainvoice_Flag=False,
            Invoiceemail_Sent_Flag=True,
            proformaemail_Sent_Flag=False,
            Payment_Status="Paid",
            Renewal_Status="Approved",
            status="completed",
            Approved_Date=datetime(2026, 12, 31, 5, 30, tzinfo=dt_tz.utc),
            TenantSubscription_Id=99,
        )
        fake_resp = MagicMock(status_code=200)

        with patch("CRMSuperAdmin.views._resolve_tenant_domain_for_subscription", return_value="acme"), \
             patch("CRMSuperAdmin.views.requests.patch", return_value=fake_resp) as mock_patch:
            res = _sync_user_side_renewal_after_payment(
                renewal,
                new_sub,
                invoice=invoice,
                payment_obj=payment,
            )

        self.assertEqual(res, "SUCCESS")
        mock_patch.assert_called_once()
        self.assertEqual(
            mock_patch.call_args.kwargs["url"],
            "https://backend.crmfarm.app/acme/user/renewalCRUD/",
        )
        sent = mock_patch.call_args.kwargs["json"]
        self.assertEqual(sent["Renewal_Id"], "REN000000001")
        self.assertEqual(sent["old_Subscription_id"], "SUB000000021")
        self.assertEqual(sent["new_Subscription_id"], "SUB000000022")
        self.assertEqual(sent["Invoice_id"], "INV000000004")
        self.assertEqual(sent["Payment_id"], "PAY000000101")
        self.assertEqual(sent["Payment_Status"], "Paid")
        self.assertEqual(sent["Renewal_Status"], "Approved")
        self.assertEqual(sent["status"], "completed")
        self.assertEqual(sent["Plan_name"], "ERP Enterprise Plan")
        self.assertEqual(sent["TenantSubscription_Id"], 99)
        self.assertTrue(sent["InvoicegenFlag"])
        self.assertTrue(sent["Invoiceemail_Sent_Flag"])
        self.assertNotIn("proformaInvoice_id", sent)
        self.assertNotIn("id", sent)



class PlanAddonsModulesFeaturesWithoutPaginationTests(SimpleTestCase):
    """Tests for PlanAddonsModulesFeaturesWithoutPagination endpoint."""

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, pk=1, id=1)

    def test_url_resolves(self):
        from CRMSuperAdmin.views import PlanAddonsModulesFeaturesWithoutPagination

        url = reverse("plan-addons-modules-features-without-pagination", kwargs={"tenant_name": "default"})
        self.assertEqual(url, "/default/superadmin/PlanAddonsModulesFeaturesWithoutPagination/")
        self.assertEqual(resolve(url).func.view_class, PlanAddonsModulesFeaturesWithoutPagination)

    def test_requires_plan_id_and_returns_404_when_missing(self):
        import json
        from CRMSuperAdmin.views import PlanAddonsModulesFeaturesWithoutPagination

        view = PlanAddonsModulesFeaturesWithoutPagination.as_view()

        req_empty = self.factory.get("/default/superadmin/PlanAddonsModulesFeaturesWithoutPagination/")
        force_authenticate(req_empty, user=self.user)
        resp_empty = view(req_empty, tenant_name="default")
        self.assertEqual(resp_empty.status_code, 400)
        self.assertFalse(json.loads(resp_empty.content)["status"])

        qs_empty = MagicMock()
        qs_empty.select_related.return_value = qs_empty
        qs_empty.filter.return_value = qs_empty
        qs_empty.first.return_value = None

        with patch("CRMSuperAdmin.views.Plan.objects.filter", return_value=qs_empty):
            req_nf = self.factory.post(
                "/default/superadmin/PlanAddonsModulesFeaturesWithoutPagination/",
                {"Plan_Id": "PLA999999"},
                format="json",
            )
            force_authenticate(req_nf, user=self.user)
            resp_nf = view(req_nf, tenant_name="default")
            self.assertEqual(resp_nf.status_code, 404)
            self.assertFalse(json.loads(resp_nf.content)["status"])

    @patch("CRMSuperAdmin.views.ModuleMaster")
    @patch("CRMSuperAdmin.views.AddonMaster")
    @patch("CRMSuperAdmin.views.ProductFeature")
    @patch("CRMSuperAdmin.views.PlanFeature")
    @patch("CRMSuperAdmin.views.Plan")
    def test_returns_unpaginated_addons_modules_and_features(
        self, mock_plan_cls, mock_pf_cls, mock_feat_cls, mock_addon_cls, mock_mod_cls
    ):
        import json
        from CRMSuperAdmin.views import PlanAddonsModulesFeaturesWithoutPagination

        prod = SimpleNamespace(id=5, Product_Code="CRM", Product_Name="Pegatto CRM")
        edition = SimpleNamespace(id=2, Edition_Name="Enterprise")
        mod1 = SimpleNamespace(
            id=11,
            ModuleMasterId="MOD000000011",
            Module_Code="LEADS",
            Module_name="Leads Management",
            Module_key="leads",
            Module_Type="Core",
            Description="Lead tracking",
            Product_Id_id=5,
            Product_Id=prod,
            ProductCategory_id_id=None,
            ProductCategory_id=None,
            ProductCategory="CRM",
            Route="/leads",
            Icon="users",
            Status="Active",
            Is_active=True,
        )
        feat1 = SimpleNamespace(
            id=101,
            Feature_Id="PFT000000101",
            Feature_Code="LEAD_SCORING",
            Feature_Name="AI Lead Scoring",
            Description="Score leads",
            Module_Id_id=11,
            Module_Id=mod1,
            Product_Id_id=5,
            Is_Active=True,
            Is_Deleted=False,
        )
        pf_row = SimpleNamespace(
            id=201,
            PlanFeature_Id="PFL000000201",
            Feature_Id=feat1,
            Is_Included=True,
            Feature_Price=0,
        )
        m2m_feat_qs = MagicMock()
        m2m_feat_qs.filter.return_value = m2m_feat_qs
        m2m_feat_qs.select_related.return_value = m2m_feat_qs
        m2m_feat_qs.order_by.return_value = []

        plan_obj = SimpleNamespace(
            id=7,
            Plan_Id="PLA00007",
            Plan_Name="CRM Enterprise",
            Plantype="Paid",
            billing_cycle="monthly",
            Product_id=5,
            Product=prod,
            ProductEdition_id_id=2,
            ProductEdition_id=edition,
            ProductEdition_Name="Enterprise",
            No_Of_Users=25,
            AllocatedStorage=100,
            UnitPrice=1999.0,
            TotalAmount=1999.0,
            Currency_Type="INR",
            Is_Active_Flg=True,
            Product_Feature=m2m_feat_qs,
            Plan_price=[{"feature_name": "WhatsApp Alerts", "price": 500}],
        )

        plan_qs = MagicMock()
        plan_qs.select_related.return_value = plan_qs
        plan_qs.filter.return_value = plan_qs
        plan_qs.first.return_value = plan_obj
        mock_plan_cls.objects.filter.return_value = plan_qs

        pf_qs = MagicMock()
        pf_qs.select_related.return_value = pf_qs
        pf_qs.order_by.return_value = [pf_row]
        mock_pf_cls.objects.filter.return_value = pf_qs

        prod_feat_qs = MagicMock()
        prod_feat_qs.select_related.return_value = []
        mock_feat_cls.objects.filter.return_value = prod_feat_qs

        addon_obj = SimpleNamespace(
            id=301,
            AddonMaster_Id="ADD000000301",
            Addon_Code="ADD0301",
            Addon_Name="Extra Storage 100GB",
            Description="Additional storage",
            Addon_Category=SimpleNamespace(Category_Name="Storage"),
            Category="Storage",
            Billing_Cycle="monthly",
            Price=499.0,
            Tax="GST 18%",
            TaxPercentage=18.0,
            TaxAmount=89.82,
            TotalAmount=588.82,
            Currency_code="INR",
            NoofUsers=0,
            Features=["100GB Cloud Storage"],
            License_Model="Per Tenant",
            Status="Published",
            Is_Active=True,
        )
        addon_qs = MagicMock()
        addon_qs.filter.return_value = addon_qs
        addon_qs.select_related.return_value = addon_qs
        addon_qs.distinct.return_value = addon_qs
        addon_qs.order_by.return_value = [addon_obj]
        mock_addon_cls.objects.filter.return_value = addon_qs

        mod_qs = MagicMock()
        mod_qs.select_related.return_value = mod_qs
        mod_qs.distinct.return_value = mod_qs
        mod_qs.order_by.return_value = [mod1]
        mock_mod_cls.objects.filter.return_value = mod_qs

        req = self.factory.get(
            "/default/superadmin/PlanAddonsModulesFeaturesWithoutPagination/",
            {"Plan_Id": "PLA00007"},
        )
        force_authenticate(req, user=self.user)
        resp = PlanAddonsModulesFeaturesWithoutPagination.as_view()(req, tenant_name="default")

        self.assertEqual(resp.status_code, 200)
        body = json.loads(resp.content)
        self.assertTrue(body["status"])
        self.assertNotIn("next", body)
        self.assertNotIn("previous", body)
        self.assertEqual(body["plan"]["Plan_Id"], "PLA00007")
        self.assertEqual(body["addons_count"], 1)
        self.assertEqual(body["addons"][0]["Addon_Name"], "Extra Storage 100GB")
        self.assertEqual(body["modules_count"], 1)
        self.assertEqual(body["modules"][0]["Module_Name"], "Leads Management")
        self.assertEqual(body["features_count"], 2)
        self.assertEqual([f["Feature_Name"] for f in body["features"]], ["AI Lead Scoring", "WhatsApp Alerts"])







class RequestBillingTests(SimpleTestCase):
    def test_normalize_request_type(self):
        from CRMSuperAdmin.request_billing import normalize_request_type

        self.assertEqual(normalize_request_type("license"), "license")
        self.assertEqual(normalize_request_type("additional-licence"), "license")
        self.assertEqual(normalize_request_type("storage"), "storage")
        self.assertEqual(normalize_request_type("Additionalstoragerequest"), "storage")
        self.assertEqual(normalize_request_type("addon"), "addon")
        self.assertEqual(normalize_request_type("additional-subscription"), "addon")
        self.assertIsNone(normalize_request_type("unknown"))

    def test_sync_user_side_license_patches_both_endpoints(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch
        from CRMSuperAdmin.request_billing import _sync_user_side_for_request

        sub = SimpleNamespace(id=10, Subscription_Id="SUB000000010")
        inv = SimpleNamespace(id=55, Invoice_Id="INV000000055")
        req_obj = SimpleNamespace(
            id=7,
            Licensereqid="LIC000000007",
            TenantSubscription_Id=99,
            Requestedusers=5,
            Invoiceflg=True,
            Paymentsflg=True,
            sync_status="Synced",
        )
        fake_resp = MagicMock(status_code=200)
        with patch("CRMSuperAdmin.views._resolve_tenant_domain_for_subscription", return_value="acme"), \
             patch("CRMSuperAdmin.request_billing.requests.patch", return_value=fake_resp) as mock_patch:
            res = _sync_user_side_for_request("license", req_obj, sub, invoice=inv)

        self.assertEqual(res, {"tenant_sync": "SUCCESS", "user_request_sync": "SUCCESS"})
        self.assertEqual(mock_patch.call_count, 2)
        self.assertEqual(
            mock_patch.call_args_list[0].kwargs["url"],
            "https://backend.crmfarm.app/acme/user/TenantSubscriptionCRUD/",
        )
        self.assertEqual(mock_patch.call_args_list[0].kwargs["json"], {"id": 99, "Additional_users": 5})
        self.assertEqual(
            mock_patch.call_args_list[1].kwargs["url"],
            "https://backend.crmfarm.app/acme/user/Additionallicenserequest/",
        )
        self.assertEqual(mock_patch.call_args_list[1].kwargs["json"]["Licensereqid"], "LIC000000007")
        self.assertTrue(mock_patch.call_args_list[1].kwargs["json"]["Paymentsflg"])

    def test_sync_user_side_storage_and_addon_endpoints(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch
        from CRMSuperAdmin.request_billing import _sync_user_side_for_request

        sub = SimpleNamespace(id=10, Subscription_Id="SUB000000010")
        inv = SimpleNamespace(id=56, Invoice_Id="INV000000056")
        storage_req = SimpleNamespace(
            id=8, AddStorageRequestKey="STR000000008", TenantSubscription_Id=99,
            Requestedstorage=50, Invoiceflg=True, Paymentsflg=True, sync_status="Synced",
        )
        addon_req = SimpleNamespace(
            id=9, Addonsubscriptionid="ADD000000009", TenantSubscription_Id=99,
            addonMasterid_id=4, Invoiceflg=True, Paymentsflg=True, sync_status="Synced",
        )
        fake_resp = MagicMock(status_code=200)
        with patch("CRMSuperAdmin.views._resolve_tenant_domain_for_subscription", return_value="acme"), \
             patch("CRMSuperAdmin.request_billing.requests.patch", return_value=fake_resp) as mock_patch:
            r_str = _sync_user_side_for_request("storage", storage_req, sub, invoice=inv)
            r_add = _sync_user_side_for_request("addon", addon_req, sub, invoice=inv)

        self.assertEqual(r_str, {"tenant_sync": "SUCCESS", "user_request_sync": "SUCCESS"})
        self.assertEqual(r_add, {"tenant_sync": "SUCCESS", "user_request_sync": "SUCCESS"})
        urls = [c.kwargs["url"] for c in mock_patch.call_args_list]
        self.assertIn("https://backend.crmfarm.app/acme/user/Additionalstoragerequest/", urls)
        self.assertIn("https://backend.crmfarm.app/acme/user/Addsubscriptionrequest/", urls)
        self.assertEqual(mock_patch.call_args_list[0].kwargs["json"], {"id": 99, "Additionalstorage": 50})
        self.assertEqual(mock_patch.call_args_list[2].kwargs["json"], {"id": 99, "addon_ids": [4]})

    def test_razorpay_webhook_routes_request_type(self):
        import hashlib, hmac, json
        from types import SimpleNamespace
        from unittest.mock import patch
        from django.http import JsonResponse
        from django.test import RequestFactory
        from CRMSuperAdmin.views import RazorpayWebhookCRM, WEBHOOK_SECRET

        payload = {
            "event": "payment_link.paid",
            "payload": {
                "payment": {"entity": {"id": "pay_req_001", "amount": 50000}},
                "payment_link": {
                    "entity": {
                        "id": "plink_req_001",
                        "notes": {
                            "account_id": "44",
                            "invoice_id": "80",
                            "request_type": "license",
                            "request_id": "7",
                        },
                    }
                },
            },
        }
        body = json.dumps(payload).encode("utf-8")
        sig = hmac.new(WEBHOOK_SECRET.encode("utf-8"), msg=body, digestmod=hashlib.sha256).hexdigest()
        req = RequestFactory().post(
            "/RazorpayWebhookCRM/",
            data=body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=sig,
        )
        account = SimpleNamespace(id=44, Organization_Name="Foyer")
        with patch("CRMSuperAdmin.views.Account.objects.filter") as mock_acc, \
             patch("CRMSuperAdmin.request_billing.handle_webhook_request_payment", return_value=JsonResponse({"message": "Payment recorded successfully", "request_type": "license"})) as mock_handler:
            mock_acc.return_value.first.return_value = account
            resp = RazorpayWebhookCRM.as_view()(req)

        self.assertEqual(resp.status_code, 200)
        mock_handler.assert_called_once()

    def test_request_payment_update_api_requires_fields(self):
        from rest_framework.test import APIRequestFactory
        from CRMSuperAdmin.request_billing import RequestPaymentUpdateAPI

        req = APIRequestFactory().post("/RequestPaymentUpdate/", {}, format="json")
        resp = RequestPaymentUpdateAPI.as_view()(req)
        self.assertEqual(resp.status_code, 400)

    def test_request_payment_update_api_unpaid_returns_400(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from rest_framework.test import APIRequestFactory
        from CRMSuperAdmin.request_billing import RequestPaymentUpdateAPI

        account = SimpleNamespace(id=44, Organization_Name="Foyer")
        invoice = SimpleNamespace(id=80, Invoice_Id="INV000000080", Customer_Id=account)
        req_obj = SimpleNamespace(id=7, Invoice_Id_id=80, Invoice_Id=invoice, Customer_Id=account)

        req = APIRequestFactory().post(
            "/RequestPaymentUpdate/",
            {"request_type": "storage", "request_id": 7},
            format="json",
        )
        with patch("CRMSuperAdmin.models.Additionalstoragerequest.objects.filter") as mock_req, \
             patch("CRMSuperAdmin.request_billing.process_request_payment", return_value={"not_paid": True, "invoice_status": "Unpaid"}):
            mock_req.return_value.first.return_value = req_obj
            resp = RequestPaymentUpdateAPI.as_view()(req)

        self.assertEqual(resp.status_code, 400)
