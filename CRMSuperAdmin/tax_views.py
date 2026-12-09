import csv
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from CRMSuperAdmin.models import (
    InvoiceTaxDetail,
    TaxExemption,
    TaxMapping,
    TaxMaster,
    TaxRate,
    TaxRule,
)
from CRMSuperAdmin.serializer import (
    InvoiceTaxDetailSerializer,
    TaxExemptionSerializer,
    TaxMappingSerializer,
    TaxMasterSerializer,
    TaxRateSerializer,
    TaxRuleSerializer,
)


# ==============================================================================
# 1. TaxMaster APIs
# ==============================================================================

class TaxMasterCRUD(APIView):
    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            serialize = TaxMasterSerializer(data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaxMaster.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxMasterSerializer(module)
            output = JSONRenderer().render(serialize.data)
            return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaxMaster.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxMasterSerializer(instance=module, data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaxMaster.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxMasterSerializer(instance=module, data=data, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaxMaster.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxMasterSerializer(module, {"Is_Deleted": True}, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)


class TaxMasterListwithPagination(ListAPIView):
    queryset = TaxMaster.objects.all()
    serializer_class = TaxMasterSerializer

    def get_queryset(self):
        try:
            module = TaxMaster.objects.filter(Q(Is_Deleted=False)).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while fetching TaxMaster: {str(e)}")


class TaxMasterSearch(ListAPIView):
    queryset = TaxMaster.objects.all()
    serializer_class = TaxMasterSerializer

    def get_queryset(self):
        try:
            data = self.request.GET.get('search', '')
            module = TaxMaster.objects.filter(
                (
                    Q(Tax_Name__icontains=data) |
                    Q(Tax_Code__icontains=data) |
                    Q(Tax_Id__icontains=data) |
                    Q(Tax_Type__icontains=data) |
                    Q(Country__icontains=data) |
                    Q(Tax_Category__icontains=data)
                ) & Q(Is_Deleted=False)
            ).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while searching TaxMaster: {str(e)}")


class TaxMasterlistwithoutpaginaton(APIView):
    def get(self, request, *args, **kwargs):
        module = TaxMaster.objects.filter(Is_Deleted=False).order_by('-id')
        serialize = TaxMasterSerializer(module, many=True)
        output = JSONRenderer().render(serialize.data)
        return HttpResponse(output, content_type='application/json', status=status.HTTP_200_OK)


class TaxMasterFilter(ListAPIView):
    queryset = TaxMaster.objects.all()
    serializer_class = TaxMasterSerializer

    def post(self, request, *args, **kwargs):
        try:
            from CRMSuperAdmin.views import requestget

            data = request.data
            filter_data = {"Is_Deleted": False}

            if data.get("Tax_Name"):
                filter_data["Tax_Name__icontains"] = data.get("Tax_Name")
            if data.get("Tax_Code"):
                filter_data["Tax_Code__icontains"] = data.get("Tax_Code")
            if data.get("Tax_Type"):
                filter_data["Tax_Type__icontains"] = data.get("Tax_Type")
            if data.get("Country"):
                filter_data["Country__icontains"] = data.get("Country")
            if data.get("Applicability"):
                filter_data["Applicability__icontains"] = data.get("Applicability")
            if data.get("Is_Active") is not None:
                filter_data["Is_Active"] = data.get("Is_Active")
            if data.get("Organization_Id"):
                filter_data["Organization_Id"] = data.get("Organization_Id")
            if data.get("Created_By"):
                filter_data["Created_By"] = data.get("Created_By")
            if data.get("fromdate") and data.get("todate"):
                filter_data["Created_Date__date__range"] = [data.get("fromdate"), data.get("todate")]

            return requestget(model=TaxMaster, serializer=TaxMasterSerializer, data=filter_data, page=data.get("page", 1), Operator='and')
        except Exception as e:
            return HttpResponse(JSONRenderer().render({"Error": str(e)}), content_type='application/json', status=status.HTTP_400_BAD_REQUEST)


class TaxMasterExportAPI(APIView):
    """Exports filtered TaxMaster rows to CSV."""

    def _export_csv(self, params):
        qs = TaxMaster.objects.filter(Is_Deleted=False).order_by('-id')
        if params.get("Tax_Type"):
            qs = qs.filter(Tax_Type__icontains=str(params.get("Tax_Type")).strip())
        if params.get("Country"):
            qs = qs.filter(Country__icontains=str(params.get("Country")).strip())
        if params.get("Tax_Name"):
            qs = qs.filter(Tax_Name__icontains=str(params.get("Tax_Name")).strip())
        if params.get("search"):
            term = str(params.get("search")).strip()
            qs = qs.filter(
                Q(Tax_Name__icontains=term)
                | Q(Tax_Code__icontains=term)
                | Q(Tax_Id__icontains=term)
                | Q(Tax_Type__icontains=term)
                | Q(Country__icontains=term)
            )

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="tax_masters_export.csv"'
        writer = csv.writer(response)
        writer.writerow(["Tax Id", "Tax Code", "Tax Name", "Tax Type", "Country", "Applicability", "Tax Category", "Status"])
        for obj in qs:
            writer.writerow([
                obj.Tax_Id or "",
                obj.Tax_Code or "",
                obj.Tax_Name or "",
                obj.Tax_Type or "",
                obj.Country or "",
                obj.Applicability or "",
                obj.Tax_Category or "",
                "Active" if obj.Is_Active else "Inactive",
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request.data or {})


# ==============================================================================
# 2. TaxRate APIs
# ==============================================================================

class TaxRateCRUD(APIView):
    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            serialize = TaxRateSerializer(data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaxRate.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxRateSerializer(module)
            output = JSONRenderer().render(serialize.data)
            return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaxRate.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxRateSerializer(instance=module, data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaxRate.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxRateSerializer(instance=module, data=data, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaxRate.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxRateSerializer(module, {"Is_Deleted": True}, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)


class TaxRateListwithPagination(ListAPIView):
    queryset = TaxRate.objects.all()
    serializer_class = TaxRateSerializer

    def get_queryset(self):
        try:
            module = TaxRate.objects.filter(Q(Is_Deleted=False)).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while fetching TaxRate: {str(e)}")


class TaxRateSearch(ListAPIView):
    queryset = TaxRate.objects.all()
    serializer_class = TaxRateSerializer

    def get_queryset(self):
        try:
            data = self.request.GET.get('search', '')
            module = TaxRate.objects.filter(
                (
                    Q(TaxRate_Id__icontains=data) |
                    Q(Status__icontains=data) |
                    Q(Change_Reason__icontains=data) |
                    Q(Tax_Id__Tax_Name__icontains=data) |
                    Q(Tax_Id__Tax_Code__icontains=data)
                ) & Q(Is_Deleted=False)
            ).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while searching TaxRate: {str(e)}")


class TaxRatelistwithoutpaginaton(APIView):
    def get(self, request, *args, **kwargs):
        module = TaxRate.objects.filter(Is_Deleted=False).order_by('-id')
        serialize = TaxRateSerializer(module, many=True)
        output = JSONRenderer().render(serialize.data)
        return HttpResponse(output, content_type='application/json', status=status.HTTP_200_OK)


class TaxRateFilter(ListAPIView):
    queryset = TaxRate.objects.all()
    serializer_class = TaxRateSerializer

    def post(self, request, *args, **kwargs):
        try:
            from CRMSuperAdmin.views import requestget

            data = request.data
            filter_data = {"Is_Deleted": False}

            if data.get("TaxRate_Id"):
                filter_data["TaxRate_Id__icontains"] = data.get("TaxRate_Id")
            if data.get("Status"):
                filter_data["Status__icontains"] = data.get("Status")
            if data.get("Tax_Id"):
                filter_data["Tax_Id"] = data.get("Tax_Id")
            if data.get("Version"):
                filter_data["Version"] = data.get("Version")
            if data.get("Organization_Id"):
                filter_data["Organization_Id"] = data.get("Organization_Id")
            if data.get("Created_By"):
                filter_data["Created_By"] = data.get("Created_By")
            if data.get("fromdate") and data.get("todate"):
                filter_data["Created_Date__date__range"] = [data.get("fromdate"), data.get("todate")]

            return requestget(model=TaxRate, serializer=TaxRateSerializer, data=filter_data, page=data.get("page", 1), Operator='and')
        except Exception as e:
            return HttpResponse(JSONRenderer().render({"Error": str(e)}), content_type='application/json', status=status.HTTP_400_BAD_REQUEST)


class TaxRateExportAPI(APIView):
    """Exports filtered TaxRate rows to CSV."""

    def _export_csv(self, params):
        qs = TaxRate.objects.select_related('Tax_Id').filter(Is_Deleted=False).order_by('-id')
        if params.get("Status"):
            qs = qs.filter(Status__icontains=str(params.get("Status")).strip())
        if params.get("Tax_Id"):
            qs = qs.filter(Tax_Id=params.get("Tax_Id"))
        if params.get("search"):
            term = str(params.get("search")).strip()
            qs = qs.filter(
                Q(TaxRate_Id__icontains=term)
                | Q(Status__icontains=term)
                | Q(Change_Reason__icontains=term)
                | Q(Tax_Id__Tax_Name__icontains=term)
            )

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="tax_rates_export.csv"'
        writer = csv.writer(response)
        writer.writerow(["TaxRate Id", "Tax Code", "Tax Name", "Rate (%)", "Effective From", "Effective To", "Version", "Status"])
        for obj in qs:
            writer.writerow([
                obj.TaxRate_Id or "",
                obj.Tax_Id.Tax_Code if obj.Tax_Id else "",
                obj.Tax_Id.Tax_Name if obj.Tax_Id else "",
                str(obj.Rate),
                obj.Effective_From.isoformat() if obj.Effective_From else "",
                obj.Effective_To.isoformat() if obj.Effective_To else "",
                obj.Version,
                obj.Status or "",
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request.data or {})


# ==============================================================================
# 3. TaxRule APIs
# ==============================================================================

class TaxRuleCRUD(APIView):
    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            serialize = TaxRuleSerializer(data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaxRule.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxRuleSerializer(module)
            output = JSONRenderer().render(serialize.data)
            return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaxRule.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxRuleSerializer(instance=module, data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaxRule.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxRuleSerializer(instance=module, data=data, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaxRule.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxRuleSerializer(module, {"Is_Deleted": True}, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)


class TaxRuleListwithPagination(ListAPIView):
    queryset = TaxRule.objects.all()
    serializer_class = TaxRuleSerializer

    def get_queryset(self):
        try:
            module = TaxRule.objects.filter(Q(Is_Deleted=False)).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while fetching TaxRule: {str(e)}")


class TaxRuleSearch(ListAPIView):
    queryset = TaxRule.objects.all()
    serializer_class = TaxRuleSerializer

    def get_queryset(self):
        try:
            data = self.request.GET.get('search', '')
            module = TaxRule.objects.filter(
                (
                    Q(TaxRule_Id__icontains=data) |
                    Q(Rule_Name__icontains=data) |
                    Q(Rule_Code__icontains=data) |
                    Q(Transaction_Type__icontains=data) |
                    Q(Status__icontains=data) |
                    Q(Tax_Id__Tax_Name__icontains=data)
                ) & Q(Is_Deleted=False)
            ).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while searching TaxRule: {str(e)}")


class TaxRulelistwithoutpaginaton(APIView):
    def get(self, request, *args, **kwargs):
        module = TaxRule.objects.filter(Is_Deleted=False).order_by('-id')
        serialize = TaxRuleSerializer(module, many=True)
        output = JSONRenderer().render(serialize.data)
        return HttpResponse(output, content_type='application/json', status=status.HTTP_200_OK)


class TaxRuleFilter(ListAPIView):
    queryset = TaxRule.objects.all()
    serializer_class = TaxRuleSerializer

    def post(self, request, *args, **kwargs):
        try:
            from CRMSuperAdmin.views import requestget

            data = request.data
            filter_data = {"Is_Deleted": False}

            if data.get("Rule_Name"):
                filter_data["Rule_Name__icontains"] = data.get("Rule_Name")
            if data.get("Rule_Code"):
                filter_data["Rule_Code__icontains"] = data.get("Rule_Code")
            if data.get("Status"):
                filter_data["Status__icontains"] = data.get("Status")
            if data.get("Transaction_Type"):
                filter_data["Transaction_Type__icontains"] = data.get("Transaction_Type")
            if data.get("Tax_Id"):
                filter_data["Tax_Id"] = data.get("Tax_Id")
            if data.get("Organization_Id"):
                filter_data["Organization_Id"] = data.get("Organization_Id")
            if data.get("Created_By"):
                filter_data["Created_By"] = data.get("Created_By")
            if data.get("fromdate") and data.get("todate"):
                filter_data["Created_Date__date__range"] = [data.get("fromdate"), data.get("todate")]

            return requestget(model=TaxRule, serializer=TaxRuleSerializer, data=filter_data, page=data.get("page", 1), Operator='and')
        except Exception as e:
            return HttpResponse(JSONRenderer().render({"Error": str(e)}), content_type='application/json', status=status.HTTP_400_BAD_REQUEST)


class TaxRuleExportAPI(APIView):
    """Exports filtered TaxRule rows to CSV."""

    def _export_csv(self, params):
        qs = TaxRule.objects.select_related('Tax_Id').filter(Is_Deleted=False).order_by('-id')
        if params.get("Status"):
            qs = qs.filter(Status__icontains=str(params.get("Status")).strip())
        if params.get("Transaction_Type"):
            qs = qs.filter(Transaction_Type__icontains=str(params.get("Transaction_Type")).strip())
        if params.get("search"):
            term = str(params.get("search")).strip()
            qs = qs.filter(
                Q(TaxRule_Id__icontains=term)
                | Q(Rule_Name__icontains=term)
                | Q(Rule_Code__icontains=term)
                | Q(Transaction_Type__icontains=term)
                | Q(Status__icontains=term)
            )

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="tax_rules_export.csv"'
        writer = csv.writer(response)
        writer.writerow(["TaxRule Id", "Rule Code", "Rule Name", "Tax", "Transaction Type", "Calculation Method", "Priority", "Status"])
        for obj in qs:
            writer.writerow([
                obj.TaxRule_Id or "",
                obj.Rule_Code or "",
                obj.Rule_Name or "",
                obj.Tax_Id.Tax_Name if obj.Tax_Id else "",
                obj.Transaction_Type or "",
                obj.Calculation_Method or "",
                obj.Priority,
                obj.Status or "",
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request.data or {})


# ==============================================================================
# 4. TaxMapping APIs
# ==============================================================================

class TaxMappingCRUD(APIView):
    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            serialize = TaxMappingSerializer(data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaxMapping.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxMappingSerializer(module)
            output = JSONRenderer().render(serialize.data)
            return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaxMapping.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxMappingSerializer(instance=module, data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaxMapping.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxMappingSerializer(instance=module, data=data, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaxMapping.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxMappingSerializer(module, {"Is_Deleted": True}, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)


class TaxMappingListwithPagination(ListAPIView):
    queryset = TaxMapping.objects.all()
    serializer_class = TaxMappingSerializer

    def get_queryset(self):
        try:
            module = TaxMapping.objects.filter(Q(Is_Deleted=False)).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while fetching TaxMapping: {str(e)}")


class TaxMappingSearch(ListAPIView):
    queryset = TaxMapping.objects.all()
    serializer_class = TaxMappingSerializer

    def get_queryset(self):
        try:
            data = self.request.GET.get('search', '')
            module = TaxMapping.objects.filter(
                (
                    Q(TaxMapping_Id__icontains=data) |
                    Q(Mapping_Name__icontains=data) |
                    Q(Mapping_Type__icontains=data) |
                    Q(Mapping_Reference_Id__icontains=data) |
                    Q(Status__icontains=data)
                ) & Q(Is_Deleted=False)
            ).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while searching TaxMapping: {str(e)}")


class TaxMappinglistwithoutpaginaton(APIView):
    def get(self, request, *args, **kwargs):
        module = TaxMapping.objects.filter(Is_Deleted=False).order_by('-id')
        serialize = TaxMappingSerializer(module, many=True)
        output = JSONRenderer().render(serialize.data)
        return HttpResponse(output, content_type='application/json', status=status.HTTP_200_OK)


class TaxMappingFilter(ListAPIView):
    queryset = TaxMapping.objects.all()
    serializer_class = TaxMappingSerializer

    def post(self, request, *args, **kwargs):
        try:
            from CRMSuperAdmin.views import requestget

            data = request.data
            filter_data = {"Is_Deleted": False}

            if data.get("Mapping_Name"):
                filter_data["Mapping_Name__icontains"] = data.get("Mapping_Name")
            if data.get("Mapping_Type"):
                filter_data["Mapping_Type__icontains"] = data.get("Mapping_Type")
            if data.get("Status"):
                filter_data["Status__icontains"] = data.get("Status")
            if data.get("Product_Id"):
                filter_data["Product_Id"] = data.get("Product_Id")
            if data.get("Plan_Id"):
                filter_data["Plan_Id"] = data.get("Plan_Id")
            if data.get("TaxRule_Id"):
                filter_data["TaxRule_Id"] = data.get("TaxRule_Id")
            if data.get("Organization_Id"):
                filter_data["Organization_Id"] = data.get("Organization_Id")
            if data.get("Created_By"):
                filter_data["Created_By"] = data.get("Created_By")
            if data.get("fromdate") and data.get("todate"):
                filter_data["Created_Date__date__range"] = [data.get("fromdate"), data.get("todate")]

            return requestget(model=TaxMapping, serializer=TaxMappingSerializer, data=filter_data, page=data.get("page", 1), Operator='and')
        except Exception as e:
            return HttpResponse(JSONRenderer().render({"Error": str(e)}), content_type='application/json', status=status.HTTP_400_BAD_REQUEST)


class TaxMappingExportAPI(APIView):
    """Exports filtered TaxMapping rows to CSV."""

    def _export_csv(self, params):
        qs = TaxMapping.objects.select_related('Product_Id', 'Plan_Id', 'TaxRule_Id').filter(Is_Deleted=False).order_by('-id')
        if params.get("Status"):
            qs = qs.filter(Status__icontains=str(params.get("Status")).strip())
        if params.get("Mapping_Type"):
            qs = qs.filter(Mapping_Type__icontains=str(params.get("Mapping_Type")).strip())
        if params.get("search"):
            term = str(params.get("search")).strip()
            qs = qs.filter(
                Q(TaxMapping_Id__icontains=term)
                | Q(Mapping_Name__icontains=term)
                | Q(Mapping_Type__icontains=term)
                | Q(Mapping_Reference_Id__icontains=term)
                | Q(Status__icontains=term)
            )

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="tax_mappings_export.csv"'
        writer = csv.writer(response)
        writer.writerow(["TaxMapping Id", "Mapping Name", "Mapping Type", "Product", "Plan", "Reference Id", "Tax Rule", "Status"])
        for obj in qs:
            writer.writerow([
                obj.TaxMapping_Id or "",
                obj.Mapping_Name or "",
                obj.Mapping_Type or "",
                obj.Product_Id.Product_Name if obj.Product_Id else "",
                obj.Plan_Id.Plan_Name if obj.Plan_Id else "",
                obj.Mapping_Reference_Id or "",
                obj.TaxRule_Id.Rule_Name if obj.TaxRule_Id else "",
                obj.Status or "",
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request.data or {})


# ==============================================================================
# 5. TaxExemption APIs
# ==============================================================================

class TaxExemptionCRUD(APIView):
    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            serialize = TaxExemptionSerializer(data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaxExemption.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxExemptionSerializer(module)
            output = JSONRenderer().render(serialize.data)
            return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaxExemption.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxExemptionSerializer(instance=module, data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaxExemption.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxExemptionSerializer(instance=module, data=data, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaxExemption.objects.get(id=data['id'], Is_Deleted=False)
            serialize = TaxExemptionSerializer(module, {"Is_Deleted": True}, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)


class TaxExemptionListwithPagination(ListAPIView):
    queryset = TaxExemption.objects.all()
    serializer_class = TaxExemptionSerializers

    def get_queryset(self):
        try:
            module = TaxExemption.objects.filter(Q(Is_Deleted=False)).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while fetching TaxExemption: {str(e)}")


class TaxExemptionSearch(ListAPIView):
    queryset = TaxExemption.objects.all()
    serializer_class = TaxExemptionSerializers

    def get_queryset(self):
        try:
            data = self.request.GET.get('search', '')
            module = TaxExemption.objects.filter(
                (
                    Q(Exemption_Id__icontains=data) |
                    Q(Exemption_Name__icontains=data) |
                    Q(Certificate_Number__icontains=data) |
                    Q(Approval_Status__icontains=data)
                ) & Q(Is_Deleted=False)
            ).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while searching TaxExemption: {str(e)}")


class TaxExemptionlistwithoutpaginaton(APIView):
    def get(self, request, *args, **kwargs):
        module = TaxExemption.objects.filter(Is_Deleted=False).order_by('-id')
        serialize = TaxExemptionSerializer(module, many=True)
        output = JSONRenderer().render(serialize.data)
        return HttpResponse(output, content_type='application/json', status=status.HTTP_200_OK)


class TaxExemptionFilter(ListAPIView):
    queryset = TaxExemption.objects.all()
    serializer_class = TaxExemptionSerializers

    def post(self, request, *args, **kwargs):
        try:
            from CRMSuperAdmin.views import requestget

            data = request.data
            filter_data = {"Is_Deleted": False}

            if data.get("Exemption_Name"):
                filter_data["Exemption_Name__icontains"] = data.get("Exemption_Name")
            if data.get("Certificate_Number"):
                filter_data["Certificate_Number__icontains"] = data.get("Certificate_Number")
            if data.get("Approval_Status"):
                filter_data["Approval_Status__icontains"] = data.get("Approval_Status")
            if data.get("Exemption_Type"):
                filter_data["Exemption_Type__icontains"] = data.get("Exemption_Type")
            if data.get("Customer_Id"):
                filter_data["Customer_Id"] = data.get("Customer_Id")
            if data.get("Tax_Id"):
                filter_data["Tax_Id"] = data.get("Tax_Id")
            if data.get("Organization_Id"):
                filter_data["Organization_Id"] = data.get("Organization_Id")
            if data.get("Created_By"):
                filter_data["Created_By"] = data.get("Created_By")
            if data.get("fromdate") and data.get("todate"):
                filter_data["Created_Date__date__range"] = [data.get("fromdate"), data.get("todate")]

            return requestget(model=TaxExemption, serializer=TaxExemptionSerializer, data=filter_data, page=data.get("page", 1), Operator='and')
        except Exception as e:
            return HttpResponse(JSONRenderer().render({"Error": str(e)}), content_type='application/json', status=status.HTTP_400_BAD_REQUEST)


class TaxExemptionExportAPI(APIView):
    """Exports filtered TaxExemption rows to CSV."""

    def _export_csv(self, params):
        qs = TaxExemption.objects.select_related('Customer_Id', 'Tax_Id').filter(Is_Deleted=False).order_by('-id')
        if params.get("Approval_Status"):
            qs = qs.filter(Approval_Status__icontains=str(params.get("Approval_Status")).strip())
        if params.get("Exemption_Type"):
            qs = qs.filter(Exemption_Type__icontains=str(params.get("Exemption_Type")).strip())
        if params.get("search"):
            term = str(params.get("search")).strip()
            qs = qs.filter(
                Q(Exemption_Id__icontains=term)
                | Q(Exemption_Name__icontains=term)
                | Q(Certificate_Number__icontains=term)
                | Q(Approval_Status__icontains=term)
            )

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="tax_exemptions_export.csv"'
        writer = csv.writer(response)
        writer.writerow(["Exemption Id", "Exemption Name", "Customer", "Tax", "Type", "Percentage", "Certificate", "Valid From", "Valid To", "Approval Status"])
        for obj in qs:
            cust_name = (
                (obj.Customer_Id.Organization_Name or obj.Customer_Id.Contact_Name)
                if obj.Customer_Id else ""
            )
            writer.writerow([
                obj.Exemption_Id or "",
                obj.Exemption_Name or "",
                cust_name or "",
                obj.Tax_Id.Tax_Name if obj.Tax_Id else "",
                obj.Exemption_Type or "",
                str(obj.Exemption_Percentage),
                obj.Certificate_Number or "",
                obj.Valid_From.isoformat() if obj.Valid_From else "",
                obj.Valid_To.isoformat() if obj.Valid_To else "",
                obj.Approval_Status or "",
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request.data or {})


# ==============================================================================
# 6. InvoiceTaxDetail APIs
# ==============================================================================

class InvoiceTaxDetailCRUD(APIView):
    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            serialize = InvoiceTaxDetailSerializer(data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = InvoiceTaxDetail.objects.get(id=data['id'])
            serialize = InvoiceTaxDetailSerializer(module)
            output = JSONRenderer().render(serialize.data)
            return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = InvoiceTaxDetail.objects.get(id=data['id'])
            serialize = InvoiceTaxDetailSerializer(instance=module, data=data)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = InvoiceTaxDetail.objects.get(id=data['id'])
            serialize = InvoiceTaxDetailSerializer(instance=module, data=data, partial=True)
            if serialize.is_valid():
                serialize.save()
                output = JSONRenderer().render(serialize.data)
                return HttpResponse(output, content_type="application/json", status=status.HTTP_200_OK)
            return HttpResponse(JSONRenderer().render(serialize.errors), content_type="application/json", status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type="application/json", status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        return Response(
            {"detail": "Historical invoice tax details cannot be deleted."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class InvoiceTaxDetailListwithPagination(ListAPIView):
    queryset = InvoiceTaxDetail.objects.all()
    serializer_class = InvoiceTaxDetailSerializers

    def get_queryset(self):
        try:
            module = InvoiceTaxDetail.objects.all().order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while fetching InvoiceTaxDetail: {str(e)}")


class InvoiceTaxDetailSearch(ListAPIView):
    queryset = InvoiceTaxDetail.objects.all()
    serializer_class = InvoiceTaxDetailSerializers

    def get_queryset(self):
        try:
            data = self.request.GET.get('search', '')
            module = InvoiceTaxDetail.objects.filter(
                Q(InvoiceTaxDetail_Id__icontains=data) |
                Q(Tax_Code__icontains=data) |
                Q(Tax_Name__icontains=data) |
                Q(Calculation_Method__icontains=data)
            ).order_by('-id')
            return module
        except Exception as e:
            raise Exception(f"Error while searching InvoiceTaxDetail: {str(e)}")


class InvoiceTaxDetaillistwithoutpaginaton(APIView):
    def get(self, request, *args, **kwargs):
        module = InvoiceTaxDetail.objects.all().order_by('-id')
        serialize = InvoiceTaxDetailSerializers(module, many=True)
        output = JSONRenderer().render(serialize.data)
        return HttpResponse(output, content_type='application/json', status=status.HTTP_200_OK)


class InvoiceTaxDetailFilter(ListAPIView):
    queryset = InvoiceTaxDetail.objects.all()
    serializer_class = InvoiceTaxDetailSerializer

    def post(self, request, *args, **kwargs):
        try:
            from CRMSuperAdmin.views import requestget

            data = request.data
            filter_data = {}

            if data.get("Tax_Code"):
                filter_data["Tax_Code__icontains"] = data.get("Tax_Code")
            if data.get("Tax_Name"):
                filter_data["Tax_Name__icontains"] = data.get("Tax_Name")
            if data.get("Calculation_Method"):
                filter_data["Calculation_Method__icontains"] = data.get("Calculation_Method")
            if data.get("Invoice_Id"):
                filter_data["Invoice_Id"] = data.get("Invoice_Id")
            if data.get("PurchaseInvoice_Id"):
                filter_data["PurchaseInvoice_Id"] = data.get("PurchaseInvoice_Id")
            if data.get("Tax_Id"):
                filter_data["Tax_Id"] = data.get("Tax_Id")
            if data.get("TaxRate_Id"):
                filter_data["TaxRate_Id"] = data.get("TaxRate_Id")
            if data.get("TaxRule_Id"):
                filter_data["TaxRule_Id"] = data.get("TaxRule_Id")
            if data.get("Organization_Id"):
                filter_data["Organization_Id"] = data.get("Organization_Id")
            if data.get("Created_By"):
                filter_data["Created_By"] = data.get("Created_By")
            if data.get("fromdate") and data.get("todate"):
                filter_data["Created_Date__date__range"] = [data.get("fromdate"), data.get("todate")]

            return requestget(model=InvoiceTaxDetail, serializer=InvoiceTaxDetailSerializer, data=filter_data, page=data.get("page", 1), Operator='and')
        except Exception as e:
            return HttpResponse(JSONRenderer().render({"Error": str(e)}), content_type='application/json', status=status.HTTP_400_BAD_REQUEST)


class InvoiceTaxDetailExportAPI(APIView):
    """Exports filtered InvoiceTaxDetail rows to CSV."""

    def _export_csv(self, params):
        qs = InvoiceTaxDetail.objects.select_related('Invoice_Id', 'PurchaseInvoice_Id').all().order_by('-id')
        if params.get("Tax_Code"):
            qs = qs.filter(Tax_Code__icontains=str(params.get("Tax_Code")).strip())
        if params.get("Calculation_Method"):
            qs = qs.filter(Calculation_Method__icontains=str(params.get("Calculation_Method")).strip())
        if params.get("search"):
            term = str(params.get("search")).strip()
            qs = qs.filter(
                Q(InvoiceTaxDetail_Id__icontains=term)
                | Q(Tax_Code__icontains=term)
                | Q(Tax_Name__icontains=term)
                | Q(Calculation_Method__icontains=term)
            )

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="invoice_tax_details_export.csv"'
        writer = csv.writer(response)
        writer.writerow(["Detail Id", "Invoice", "Purchase Invoice", "Tax Code", "Tax Name", "Tax Rate (%)", "Taxable Amount", "Tax Amount", "Total Amount", "Method"])
        for obj in qs:
            writer.writerow([
                obj.InvoiceTaxDetail_Id or "",
                (obj.Invoice_Id.Invoice_Code or obj.Invoice_Id.Invoice_Id) if obj.Invoice_Id else "",
                obj.PurchaseInvoice_Id.Invoice_No if obj.PurchaseInvoice_Id else "",
                obj.Tax_Code or "",
                obj.Tax_Name or "",
                str(obj.Tax_Rate),
                str(obj.Taxable_Amount),
                str(obj.Tax_Amount),
                str(obj.Total_Amount),
                obj.Calculation_Method or "",
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request.data or {})


# ==============================================================================
# 7. Tax Reports Tab
# ==============================================================================

def _build_tax_report_data(params):
    """Aggregate Tax Masters reporting metrics across the six core tax tables."""
    org_id = params.get("Organization_Id")
    tax_id = params.get("Tax_Id")
    tax_type = params.get("Tax_Type")
    country = params.get("Country")
    from_date = params.get("fromdate")
    to_date = params.get("todate")

    taxes_qs = TaxMaster.objects.filter(Is_Deleted=False)
    rates_qs = TaxRate.objects.filter(Is_Deleted=False)
    rules_qs = TaxRule.objects.filter(Is_Deleted=False)
    mappings_qs = TaxMapping.objects.filter(Is_Deleted=False)
    exemptions_qs = TaxExemption.objects.filter(Is_Deleted=False)
    details_qs = InvoiceTaxDetail.objects.all()

    if org_id not in (None, ""):
        taxes_qs = taxes_qs.filter(Organization_Id_id=org_id)
        rates_qs = rates_qs.filter(Organization_Id_id=org_id)
        rules_qs = rules_qs.filter(Organization_Id_id=org_id)
        mappings_qs = mappings_qs.filter(Organization_Id_id=org_id)
        exemptions_qs = exemptions_qs.filter(Organization_Id_id=org_id)
        details_qs = details_qs.filter(Organization_Id_id=org_id)

    if tax_id not in (None, ""):
        taxes_qs = taxes_qs.filter(id=tax_id)
        rates_qs = rates_qs.filter(Tax_Id_id=tax_id)
        rules_qs = rules_qs.filter(Tax_Id_id=tax_id)
        mappings_qs = mappings_qs.filter(TaxRule_Id__Tax_Id_id=tax_id)
        exemptions_qs = exemptions_qs.filter(Tax_Id_id=tax_id)
        details_qs = details_qs.filter(Tax_Id_id=tax_id)

    if tax_type not in (None, ""):
        taxes_qs = taxes_qs.filter(Tax_Type=tax_type)
        details_qs = details_qs.filter(Tax_Id__Tax_Type=tax_type)
    if country not in (None, ""):
        taxes_qs = taxes_qs.filter(Country__icontains=str(country).strip())
        details_qs = details_qs.filter(Tax_Id__Country__icontains=str(country).strip())

    if from_date and to_date:
        details_qs = details_qs.filter(Created_Date__date__range=[from_date, to_date])

    totals = details_qs.aggregate(
        total_taxable=Sum("Taxable_Amount"),
        total_tax=Sum("Tax_Amount"),
        total_amount=Sum("Total_Amount"),
        total_lines=Count("id"),
    )
    breakdown = list(
        details_qs.values("Tax_Id", "Tax_Id__Tax_Id", "Tax_Code", "Tax_Name", "Tax_Id__Tax_Type")
        .annotate(
            invoice_count=Count("id"),
            taxable_amount=Sum("Taxable_Amount"),
            tax_amount=Sum("Tax_Amount"),
            total_amount=Sum("Total_Amount"),
        )
        .order_by("-tax_amount", "Tax_Code")
    )
    for row in breakdown:
        for k in ("taxable_amount", "tax_amount", "total_amount"):
            row[k] = str(row[k] or Decimal("0.00"))

    exemption_counts = {
        row["Approval_Status"]: row["count"]
        for row in exemptions_qs.values("Approval_Status").annotate(count=Count("id"))
    }

    return {
        "summary": {
            "active_taxes": taxes_qs.filter(Is_Active=True).count(),
            "published_rates": rates_qs.filter(Status="Published", Is_Active=True).count(),
            "published_rules": rules_qs.filter(Status="Published", Is_Active=True).count(),
            "published_mappings": mappings_qs.filter(Status="Published", Is_Active=True).count(),
            "approved_exemptions": exemption_counts.get("Approved", 0),
            "pending_exemptions": exemption_counts.get("Pending", 0),
            "invoice_tax_entries": totals["total_lines"] or 0,
            "total_taxable_amount": str(totals["total_taxable"] or Decimal("0.00")),
            "total_tax_amount": str(totals["total_tax"] or Decimal("0.00")),
            "total_billed_amount": str(totals["total_amount"] or Decimal("0.00")),
        },
        "tax_breakdown": breakdown,
        "exemption_summary": exemption_counts,
    }


class TaxReportSummaryAPI(APIView):
    """Aggregated Tax Masters report retrieved across all six Tax Masters models."""

    def get(self, request, *args, **kwargs):
        try:
            return Response({"status": True, "data": _build_tax_report_data(request.query_params)}, status=status.HTTP_200_OK)
        except Exception as exc:
            return Response({"status": False, "Error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    def post(self, request, *args, **kwargs):
        try:
            return Response({"status": True, "data": _build_tax_report_data(request.data or {})}, status=status.HTTP_200_OK)
        except Exception as exc:
            return Response({"status": False, "Error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class TaxReportExportAPI(APIView):
    """Exports aggregated Tax Masters breakdown report to CSV."""

    def _export_csv(self, params):
        report = _build_tax_report_data(params)
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="tax_report_export.csv"'
        writer = csv.writer(response)
        writer.writerow(["Tax Id", "Tax Code", "Tax Name", "Tax Type", "Entries", "Taxable Amount", "Tax Amount", "Total Amount"])
        for row in report["tax_breakdown"]:
            writer.writerow([
                row.get("Tax_Id__Tax_Id") or "",
                row.get("Tax_Code") or "",
                row.get("Tax_Name") or "",
                row.get("Tax_Id__Tax_Type") or "",
                row.get("invoice_count") or 0,
                row.get("taxable_amount") or "0.00",
                row.get("tax_amount") or "0.00",
                row.get("total_amount") or "0.00",
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request.data or {})
