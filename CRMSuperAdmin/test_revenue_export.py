from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import resolve
from openpyxl import load_workbook
from rest_framework.test import APIRequestFactory, force_authenticate

from .revenue_reports import REPORTS
from . import revenue_export as export


class ExportTests(SimpleTestCase):
    def download(self, authenticated=True, **params):
        path = "/test/superadmin/RevenueReportsExportAPI/"
        match = resolve(path)
        request = APIRequestFactory().get(path, params)
        if authenticated:
            force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_superuser=True))
        return match.func(request, **match.kwargs)

    def test_permissions_and_validation(self):
        self.assertIn(self.download(False).status_code, (401, 403))
        self.assertEqual(self.download(format="html").status_code, 400)
        self.assertEqual(self.download(report_type="invalid").status_code, 400)

    def test_all_formats_and_reports(self):
        for report in REPORTS:
            rows = [dict.fromkeys(export.columns(report), 125) for _ in range(2)]
            rows[0]["name"] = "=1+2"
            rows[1]["name"] = "Sample"
            with patch.object(export, "aggregate", return_value=({}, rows, {})) as billed, \
                    patch.object(export, "recurring", return_value=rows) as recurring:
                for fmt in ("csv", "xlsx", "pdf"):
                    with self.subTest(report=report, fmt=fmt):
                        response = self.download(format=fmt, report_type=report, page_size=1, product_id=4)
                        self.assertEqual(response.status_code, 200)
                        self.assertTrue(response["Content-Disposition"].endswith('.' + fmt + '"'))
                        source = recurring if report == "recurring" else billed
                        self.assertEqual(source.call_args.args[0]["product_id"], 4)
                        if fmt == "csv":
                            self.assertIn(b"'=1+2", response.content)
                            self.assertIn(b"Sample", response.content)
                        elif fmt == "xlsx":
                            sheet = load_workbook(BytesIO(response.content)).active
                            self.assertEqual(sheet["A2"].data_type, "s")
                            self.assertEqual(sheet["A3"].value, "Sample")
                        else:
                            self.assertTrue(response.content.startswith(b"%PDF-"))

    def test_empty_export(self):
        with patch.object(export, "aggregate", return_value=({}, [], {})):
            for fmt in ("csv", "xlsx", "pdf"):
                self.assertEqual(self.download(format=fmt).status_code, 200)
