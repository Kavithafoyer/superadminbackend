"""Lightweight master lists shared by all revenue reports."""
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from partner.models import Partner
from sa_notifications.views import IsSuperAdminPermission
from .models import Account, ProductMaster
from .revenue_reports import TYPES


class OptionFilters(serializers.Serializer):
    partner_id = serializers.IntegerField(min_value=1, required=False)


def options(queryset, label, *fields):
    rows = queryset.exclude(Is_Deleted=True).values_list("pk", *fields)
    choices = [
        {"id": pk, "name": next((v.strip() for v in names if v and v.strip()), f"{label} #{pk}")}
        for pk, *names in rows
    ]
    return sorted(choices, key=lambda item: (item["name"].casefold(), item["id"]))


class RevenueReportsFiltersAPI(APIView):
    permission_classes = [IsSuperAdminPermission]

    def get(self, request, **kwargs):
        filters = OptionFilters(data=request.query_params)
        filters.is_valid(raise_exception=True)
        accounts = Account.objects.all()
        partner = filters.validated_data.get("partner_id")
        if partner:
            accounts = accounts.filter(Partner_Id_id=partner)
        data = {
            "products": options(ProductMaster.objects.all(), "Product", "Product_Name"),
            "partners": options(Partner.objects.all(), "Partner", "Trade_Name", "Legal_Name"),
            "tenants": options(accounts, "Tenant", "Organization_Name", "Contact_Name"),
            "revenue_types": [
                {"id": key, "name": "Add-on / Extension" if key == "addon" else key.title()}
                for key in TYPES
            ],
        }
        return Response({"status": True, "message": "Revenue filters retrieved", "data": data})
