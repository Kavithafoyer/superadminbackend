"""Billed revenue in INR. Tenant IDs refer to billing accounts (Account.pk)."""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Prefetch, Q
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from sa_notifications.views import IsSuperAdminPermission
from .models import Invoice, InvoiceLineItem, Payments, Subscriptions

TYPES = ("subscription", "addon", "implementation", "other")
REPORTS = ("summary", "product", "tenant", "partner", "recurring", "collection", "tax")
CENT = Decimal("0.01")


class Filters(serializers.Serializer):
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(default=timezone.localdate)
    product_id = serializers.IntegerField(min_value=1, required=False)
    tenant_id = serializers.IntegerField(min_value=1, required=False)
    partner_id = serializers.IntegerField(min_value=1, required=False)
    revenue_type = serializers.ChoiceField(TYPES, required=False)
    report_type = serializers.ChoiceField(REPORTS, default="summary")
    page = serializers.IntegerField(default=1, min_value=1)
    page_size = serializers.IntegerField(default=20, min_value=1, max_value=200)

    def validate(self, attrs):
        end = attrs["end_date"]
        start = attrs.setdefault("start_date", end.replace(day=1))
        if start.year < 1900 or not 0 <= (end - start).days <= 3660:
            raise serializers.ValidationError("Use an ordered date range of up to 3661 days from 1900.")
        return attrs


def money(value):
    return Decimal(str(value or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


def allocate(total, weights):
    """Allocate header discounts and rounding residuals before filtering products."""
    denominator = sum(weights)
    if not denominator:
        weights = [1] * len(weights)
        denominator = len(weights)
    cumulative = previous = 0
    for weight in weights:
        cumulative += weight
        current = money(total * cumulative / denominator)
        yield current - previous
        previous = current


def split_invoice(invoice, filters, paid=0, balance=0):
    lines = invoice.report_lines or [None]
    weights = [max(money(line.TotalAmount) - money(line.TaxAmount), 0)
               if line else 1 for line in lines]
    amounts = allocate(money(invoice.InvoiceAmount), weights)
    taxes = allocate(money(invoice.TaxAmount), weights)
    collections = allocate(money(paid), weights)
    balances = allocate(money(balance), weights)
    for line, amount, tax, collected, outstanding in zip(lines, amounts, taxes, collections, balances):
        product = line.Product_Id if line else invoice.Product_Id
        code = (line.Item_Type if line else invoice.InvoiceFor or "").strip().lower()
        category = {"plan": "subscription", "license": "addon", "storage": "addon"}.get(code, code)
        if category not in TYPES:
            category = "other"
        if filters.get("product_id") and (not product or product.pk != filters["product_id"]):
            continue
        if filters.get("revenue_type") and category != filters["revenue_type"]:
            continue
        yield product, category, amount, tax, collected, outstanding


def customer_filters(params):
    result = {}
    if "tenant_id" in params:
        result["Customer_Id_id"] = params["tenant_id"]
    if "partner_id" in params:
        result["Customer_Id__Partner_Id_id"] = params["partner_id"]
    return result


def invoices(params, start, end, collections=False):
    items = InvoiceLineItem.objects.filter(Is_Deleted=False).select_related("Product_Id").order_by("pk")
    qs = Invoice.objects.filter(
        Is_Archived=False, Is_Deleted=False, **customer_filters(params)
    ).exclude(Q(Payment_Status__iexact="cancelled") | Q(Payment_Status__iexact="canceled")
              | Q(Payment_Status__iexact="void") | Q(Payment_Status__iexact="draft"))
    billed = Q(Invoice_Date__date__range=(start, end))
    if collections:
        paid = Payments.objects.filter(Is_Deleted=False, Is_Archived=False,
                                       status__iexact="success", Payment_Date__lte=end)
        billed |= Q(pk__in=paid.filter(Payment_Date__gte=start).values("Invoice_Id"))
        qs = qs.prefetch_related(Prefetch("payments_set", queryset=paid, to_attr="receipts"))
    return qs.filter(billed).select_related("Product_Id", "Customer_Id__Partner_Id").prefetch_related(
        Prefetch("items", queryset=items, to_attr="report_lines")
    ).order_by("pk").iterator(chunk_size=500)


def group_key(report, invoice, product):
    customer = invoice.Customer_Id
    if report == "tenant":
        return customer.pk, customer.Organization_Name or customer.Contact_Name
    if report == "partner":
        partner = customer.Partner_Id
        return (partner.pk, partner.Trade_Name or partner.Legal_Name) if partner else (None, "Direct")
    return (product.pk, product.Product_Name) if product else (None, "Unassigned")


def aggregate(params, start, end, report="summary"):
    rows = {}
    totals = dict.fromkeys((*TYPES, "total", "partner"), Decimal(0))
    trend = defaultdict(Decimal)
    for invoice in invoices(params, start, end, report == "collection"):
        day = timezone.localtime(invoice.Invoice_Date).date()
        paid = balance = 0
        if report == "collection":
            paid = sum(money(p.paid_amount) for p in invoice.receipts if p.Payment_Date >= start)
            balance = max(0, money(invoice.NetAmount) - sum(money(p.paid_amount) for p in invoice.receipts))
        for product, category, amount, tax, received, outstanding in split_invoice(
                invoice, params, paid, balance):
            key, name = group_key(report, invoice, product)
            if key not in rows:
                rows[key] = dict(id=key, name=name, tenants=set(), total=Decimal(0),
                                 **dict.fromkeys(TYPES, Decimal(0)))
            row = rows[key]
            row["tenants"].add(invoice.Customer_Id_id)
            if report == "collection":
                row["collected"] = row.get("collected", 0) + received
                row["outstanding"] = row.get("outstanding", 0) + outstanding
                if day < start:
                    amount = tax = 0
            if report in ("tax", "collection"):
                row["tax"] = row.get("tax", 0) + tax
                row["gross"] = row.get("gross", 0) + amount + tax
            row[category] += amount
            row["total"] += amount
            totals[category] += amount
            totals["total"] += amount
            if invoice.Customer_Id.Partner_Id_id:
                totals["partner"] += amount
            trend[day.strftime("%Y-%m")] += amount
    for row in rows.values():
        row["tenants"] = len(row["tenants"])
        row["percentage"] = money(row["total"] * 100 / totals["total"]) if totals["total"] else 0
    return totals, sorted(rows.values(), key=lambda row: -row["total"]), trend


def recurring(params):
    end = params["end_date"]
    if params.get("revenue_type", "subscription") != "subscription":
        return []
    qs = Subscriptions.objects.filter(
        Is_Deleted=False, Is_Archived=False, is_trial=False,
        status__in=("active", "grace_period", "expired"), **customer_filters(params)
    ).annotate(begins=Coalesce("start_date", "SubscriptionDate")).filter(
        Q(end_date__gte=end) | Q(end_date=None, status__in=("active", "grace_period")), begins__lte=end
    ).select_related("Product_Id", "Plan_Id")
    if "product_id" in params:
        qs = qs.filter(Product_Id_id=params["product_id"])
    rows = {}
    for sub in qs.order_by("Product_Id_id", "pk").iterator():
        product = sub.Product_Id
        row = rows.setdefault(sub.Product_Id_id, dict(id=sub.Product_Id_id,
            name=product.Product_Name if product else "Unassigned", mrr=Decimal(0)))
        cycle = (sub.SubscriptionPeriod or (sub.Plan_Id and sub.Plan_Id.billing_cycle) or "").lower()
        months = 12 if "annual" in cycle or "year" in cycle else 3 if "quarter" in cycle else 1
        row["mrr"] += money(sub.SuscriptionAmount) / months
    for row in rows.values():
        row["arr"] = money(row["mrr"] * 12)
        row["mrr"] = money(row["mrr"])
    return list(rows.values())


def dashboard(params):
    start, end = params["start_date"], params["end_date"]
    totals, rows, trend = aggregate(params, start, end)
    previous_end = start - timedelta(days=1)
    previous, _, _ = aggregate(params, previous_end - (end - start), previous_end)
    kpis = {}
    for key, value in totals.items():
        base = previous[key]
        kpis[key + "_revenue"] = dict(amount=value, growth_percentage=(
            money((value - base) * 100 / base) if base else None))
    return dict(kpis=kpis, charts=dict(
        revenue_trend=[dict(month=m, revenue=trend[m]) for m in sorted(trend)],
        revenue_by_product=[dict(id=r["id"], name=r["name"], revenue=r["total"]) for r in rows],
        revenue_by_type=[dict(type=k, revenue=totals[k]) for k in TYPES],
    ))


def breakdown(params):
    report = params["report_type"]
    if report == "recurring":
        rows = recurring(params)
    else:
        _, rows, _ = aggregate(params, params["start_date"], params["end_date"], report)
    page, size = params["page"], params["page_size"]
    return dict(report_type=report, count=len(rows), page=page, page_size=size,
                results=rows[(page - 1) * size:page * size])


class RevenueReportsDashboardAPI(APIView):
    permission_classes = [IsSuperAdminPermission]
    build = staticmethod(dashboard)

    def get(self, request, **kwargs):
        serializer = Filters(data=request.query_params)
        if not serializer.is_valid():
            return Response(dict(status=False, message="Invalid filters", errors=serializer.errors, data=None),
                            status=400)
        params = serializer.validated_data
        return Response(dict(status=True, message="Revenue report retrieved",
                             data=dict(filters_applied=params, **self.build(params))))


class RevenueReportsBreakdownAPI(RevenueReportsDashboardAPI):
    build = staticmethod(breakdown)

