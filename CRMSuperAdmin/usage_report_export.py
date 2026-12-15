"""Export every section of the same report payload returned to the client."""
import csv
from io import BytesIO
from xml.sax.saxutils import escape
from django.http import HttpResponse


def cells(data, prefix=''):
    if isinstance(data, dict):
        for key, value in data.items():
            yield from cells(value, f'{prefix}.{key}' if prefix else str(key))
    elif isinstance(data, (list, tuple)):
        for i, value in enumerate(data, 1):
            yield from cells(value, f'{prefix}[{i}]')
    else:
        yield prefix, data


def safe(value):
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
        return "'" + value
    return value


def download(report, data, fmt):
    fields = ('Section', 'Field', 'Value')
    rows = ((section, path, value) for section, content in data.items()
            for path, value in cells(content))
    if fmt == 'csv':
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response.write('\ufeff')
        writer = csv.writer(response)
        writer.writerow(fields)
        for row in rows:
            writer.writerow(map(safe, row))
    elif fmt == 'xlsx':
        from openpyxl import Workbook
        from openpyxl.cell import WriteOnlyCell
        book = Workbook(write_only=True)
        sheet = book.create_sheet(report)
        for col, width in zip('ABC', (28, 48, 42)):
            sheet.column_dimensions[col].width = width
        sheet.freeze_panes = 'A2'
        sheet.append(fields)
        for row in rows:
            out = []
            for value in row:
                cell = WriteOnlyCell(sheet, value=value)
                if isinstance(value, str):
                    cell.data_type = 's'
                out.append(cell)
            sheet.append(out)
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        book.save(response)
    else:
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate
        buffer = BytesIO()
        styles = getSampleStyleSheet()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), leftMargin=28, rightMargin=28)
        body = [fields]
        for row in rows:
            body.append([Paragraph(escape(str(v)) if v is not None else '-', styles['BodyText']) for v in row])
        table = LongTable(body, colWidths=[175, 315, 270], repeatRows=1, splitInRow=1)
        table.setStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('BACKGROUND', (0, 0), (-1, 0), '#dde7f3')])
        doc.build([Paragraph(report.replace('-', ' ').title(), styles['Title']), table])
        response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{report}.{fmt}"'
    response['Cache-Control'] = 'private, no-store'
    return response
