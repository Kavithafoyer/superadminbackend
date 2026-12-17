from types import SimpleNamespace
from unittest.mock import patch
from datetime import timedelta

from django.test import SimpleTestCase
from django.urls import resolve
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from . import views


class SupportPerformanceTests(SimpleTestCase):
    def request(self, endpoint, auth=True, **params):
        path = f"/test/superadmin/SupportPerformance{endpoint}API/"
        match = resolve(path)
        request = APIRequestFactory().get(path, params)
        if auth:
            force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_superuser=True))
        return match.func(request, **match.kwargs)

    def test_access_and_dates(self):
        for endpoint in ("Dashboard", "Filters", "Export"):
            self.assertIn(self.request(endpoint, False).status_code, (401, 403))
        self.assertEqual(self.request("Dashboard", start_date="2026-02-02", end_date="2026-02-01").status_code, 400)
        self.assertEqual(self.request("Export", format="html").status_code, 400)

    @patch.object(views, "_performance_tickets")
    def test_metrics_and_exports(self, tickets):
        created = timezone.now()
        day = timezone.localdate(created)
        row = dict(Created_Date=created, Allocated_Date=created + timedelta(minutes=15),
                   Assigned_To_id=3, Assigned_To__username="=Agent", Category="Help",
                   Closed_Date=created + timedelta(hours=2), Ticket_Status="Fixed",
                   Due_Date=day + timedelta(days=1))
        current = [row, dict(row, Due_Date=day - timedelta(days=1)), dict(row, Due_Date=None),
                   dict(row, Ticket_Status="In Progress", Closed_Date=None)]
        iterator = tickets.return_value.filter.return_value.values.return_value.iterator
        iterator.side_effect = [current, [row]] * 4
        data = self.request("Dashboard").data["data"]
        self.assertEqual(data["kpis"], dict(total_tickets=4, resolved=3, in_progress=1,
                         avg_assignment_minutes=15, avg_resolution_hours=2, sla_compliance=50))
        self.assertEqual(data["changes"]["sla_compliance"], -50)
        self.assertEqual(data["team_performance"][0]["sla"], 50)
        self.assertEqual(data["ticket_trend"][-1]["created"], 4)
        for fmt, signature in (("csv", b"\xef\xbb\xbf"), ("xlsx", b"PK"), ("pdf", b"%PDF")):
            response = self.request("Export", format=fmt)
            self.assertTrue(response.content.startswith(signature))
            if fmt == "csv":
                self.assertIn(b"'=Agent", response.content)

    @patch.object(views, "_performance_tickets")
    def test_empty(self, tickets):
        tickets.return_value.filter.return_value.values.return_value.iterator.return_value = []
        data = self.request("Dashboard").data["data"]
        self.assertEqual(data["kpis"]["total_tickets"], 0)
        self.assertIsNone(data["kpis"]["sla_compliance"])
        self.assertEqual(data["team_performance"], [])
