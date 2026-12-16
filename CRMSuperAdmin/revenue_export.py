"""Server-side file exports for Revenue Reports."""
import csv
from io import BytesIO
from xml.sax.saxutils import escape

from django.http import HttpResponse
from rest_framework import serializers
from rest_framework.negotiation import DefaultContentNegotiation
from rest_framework.views import APIView

from .revenue_reports import Filters, IsSuperAdminPermission, aggregate, recurring


class ExportNegotiation(DefaultContentNegotiation):
    # 'format' selects the download file. Keep validation and auth errors in JSON.
    def select_renderer(self, request, renderers, format_suffix=None):
        return renderers[0], renderers[0].media_type


class ExportFilters(Filters):
    format = serializers.ChoiceField(("csv", "xlsx", "pdf"), default="csv")


def columns(report):
    group = {"partner": "Partner", "tenant": "Tenant"}.get(report, "Product")
    fields = {"name": group}
    if report == "recurring":
        fields.update(mrr="MRR", arr="ARR")
    elif report in ("tax", "collection"):
        fields.update(total="Net billed", tax="Tax", gross="Gross billed")
        if report == "collection":
            fields.update(collected="Collected", outstanding="Outstanding")
    else:
        fields.update(tenants="Tenants", subscription="Subscription", addon="Add-on",
                      implementation="Implementation", other="Other", total="Total", percentage="% of total")
    return fields


def csv_response(fields, rows):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(fields.values())
    for row in rows:
        values = [row[key] for key in fields]
        if (values[0] or "").lstrip().startswith(("=", "+", "-", "@")):
            values[0] = "'" + values[0]
        writer.writerow(values)
    return response


def excel_response(fields, rows):
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.utils import get_column_letter

    response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Revenue (INR)")
    sheet.freeze_panes = "B2"
    for index in range(1, len(fields) + 1):
        sheet.column_dimensions[get_column_letter(index)].width = 36 if index == 1 else 20
    sheet.append(list(fields.values()))
    for row in rows:
        cells = []
        for key in fields:
            cell = WriteOnlyCell(sheet, value=row[key])
            if key == "name":
                cell.data_type = "s"
            elif key != "tenants":
                cell.number_format = "#,##0.00"
            cells.append(cell)
        sheet.append(cells)
    workbook.save(response)
    return response


def pdf_response(fields, rows, params):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), leftMargin=26,
                            rightMargin=26, topMargin=32, bottomMargin=32)
    styles = getSampleStyleSheet()
    label = ParagraphStyle("Label", fontSize=8, leading=10)
    title = f"Revenue report / {params['report_type'].title()} (INR)"
    period = f"{params['start_date']} to {params['end_date']}"
    body = [list(fields.values())]
    for row in rows:
        body.append([Paragraph(escape(row[key] or ""), label) if key == "name"
                     else str(row[key]) if key == "tenants" else f"{row[key]:,.2f}"
                     for key in fields])
    table = LongTable(body, repeatRows=1, colWidths=[174] + [86] * (len(fields) - 1), hAlign="LEFT")
    table.setStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#39206B")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4FA")]),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ])
    doc.build([Paragraph(title, styles["Title"]), Paragraph(period, styles["Heading3"]), table])
    return HttpResponse(buffer.getvalue(), content_type="application/pdf")


class RevenueReportsExportAPI(APIView):
    permission_classes = [IsSuperAdminPermission]
    content_negotiation_class = ExportNegotiation

    def get(self, request, **kwargs):
        serializer = ExportFilters(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data
        report = params["report_type"]
        start, end = params["start_date"], params["end_date"]
        rows = recurring(params) if report == "recurring" else aggregate(params, start, end, report)[1]
        fields = columns(report)
        extension = params["format"]
        if extension == "xlsx":
            response = excel_response(fields, rows)
        elif extension == "pdf":
            response = pdf_response(fields, rows, params)
        else:
            response = csv_response(fields, rows)
        response["Content-Disposition"] = f'attachment; filename="revenue-{report}-{start}-{end}.{extension}"'
        response["Cache-Control"] = "private, no-store"
        return response
