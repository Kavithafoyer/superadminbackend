from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import resolve
from openpyxl import load_workbook
from rest_framework.test import APIRequestFactory, force_authenticate

from . import views


class IncidentManagementIntegrationTests(SimpleTestCase):
    def request(self, action="Export", authenticated=True, **params):
        path = f"/test/superadmin/IncidentManagement{action}API/"
        match = resolve(path)
        request = APIRequestFactory().get(path, params)
        if authenticated:
            user = SimpleNamespace(is_authenticated=True, is_active=True, is_superuser=True)
            force_authenticate(request, user=user)
        return match.func(request, **match.kwargs)

    def test_access_and_validation(self):
        for action in ("Filters", "Export"):
            self.assertIn(self.request(action, False).status_code, (401, 403))
        self.assertEqual(self.request(format="html").status_code, 400)
        self.assertEqual(self.request(From_Date="2026-05-02", To_Date="2026-05-01").status_code, 400)

    @patch.object(views, "_incident_scope")
    @patch.object(views, "_incident_filters")
    def test_filtered_files(self, filters, scope):
        rows = filters.return_value.order_by.return_value.select_related.return_value
        rows.iterator.return_value = [SimpleNamespace(
            Incident_Id=f"INC-{n}", Incident_Title="=1+1",
            Priority_Id=SimpleNamespace(Configuration_Name="High"),
            Status="Open", Allocated_To=None, Created_Date=None,
            Product_Id=SimpleNamespace(Product_Name="Cloud")) for n in range(12)]
        for fmt in ("csv", "xlsx", "pdf"):
            response = self.request(format=fmt, Search="Cloud", Priority_Id=2, Status="Open", page_size=1)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(filters.call_args.args[0], scope.return_value)
            self.assertEqual(filters.call_args.args[1]["Priority_Id"], "2")
            self.assertIn("." + fmt, response["Content-Disposition"])
            if fmt == "csv":
                self.assertIn(b"INC-11", response.content)
                self.assertIn(b"'=1+1", response.content)
            elif fmt == "xlsx":
                sheet = load_workbook(BytesIO(response.content)).active
                self.assertEqual(sheet["B2"].data_type, "s")
                self.assertEqual(sheet["A13"].value, "INC-11")
            else:
                self.assertTrue(response.content.startswith(b"%PDF"))
