from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from tenant_management.models import TenantLifecycleProfile
from .models import TicketManagement
from .serializer import TicketManagementSerializer
from .views import TicketManagement_I


PRIORITIES = {'Critical': 'P0-Critical', 'Major': 'P1-High', 'Normal': 'P2-Medium', 'Minor': 'P3-Low'}
SEVERITIES = {value: key for key, value in PRIORITIES.items()}


def linked_tenants(user, account_id):
    if not str(account_id).isdigit():
        raise ValidationError({'Error': 'A numeric account ID is required.'})
    tenants = TenantLifecycleProfile.objects.filter(
        account_id=account_id, account__Is_Deleted=False, product__Is_Deleted=False,
    ).select_related('account', 'product')
    if not user.is_superuser:
        tenants = tenants.filter(account__Organization_Id_id=user.Organization_Id)
    return tenants


class TicketTenants(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        tenants = linked_tenants(request.user, request.query_params.get('account'))
        return Response([{'id': t.pk, 'label': f'{t.tenant_name} ({t.tenant_code}) — {t.product.Product_Name}'}
                         for t in tenants])


class TicketActions(APIView):
    """Translate the support form to the existing ticket model and validation rules."""
    permission_classes = [IsAdminUser]

    def get(self, request):
        tenants = linked_tenants(request.user, request.query_params.get('account'))
        rows = TicketManagement.objects.filter(
            Is_Deleted=False, Type_Name='Customer', Tenant_Id__in=tenants,
        ).select_related('Tenant_Id').order_by('-id')
        return Response([{
            'id': t.pk, 'Ticket_No': t.TicketManagement_Id, 'Ticket_Name': t.Subject or t.Related_Module,
            'TicketRelatesto': t.Category, 'Details': t.Ticket_Description, 'Ticket_Description': t.Ticket_Description,
            'Ticket_Status': t.Ticket_Status, 'Severity': SEVERITIES.get(t.Priority, 'Normal'),
            'Members': [t.Team] if t.Team else [], 'DeadlineDate': t.Due_Date,
            'Created_Date': t.Created_Date, 'Account_Id': t.Tenant_Id.account_id if t.Tenant_Id else None,
        } for t in rows])

    def post(self, request):
        body = request.data
        title = str(body.get('Ticket_Name') or '').strip()
        if not title:
            raise ValidationError({'Error': 'Ticket title is required.'})
        teams = body.get('Members') or []
        fields = {
            'Subject': title, 'Related_Module': title, 'Category': body.get('TicketRelatesto'),
            'Ticket_Description': body.get('Details') or title, 'Due_Date': body.get('DeadlineDate') or None,
            'Priority': PRIORITIES.get(body.get('Severity'), 'P2-Medium'),
            'Ticket_Status': body.get('Ticket_Status') or 'New', 'Team': teams[0] if teams else '',
        }
        tenants = linked_tenants(request.user, body.get('Account_Id'))
        tenant_id = body.get('Tenant_Id')
        if not str(tenant_id).isdigit():
            raise ValidationError({'Error': 'Select a linked tenant.'})
        tenant = get_object_or_404(tenants, pk=tenant_id)
        fields.update(
            Type_Name='Customer', Tenant_Id=tenant.pk, Product_Id=tenant.product_id,
            Organization_Id=tenant.account.Organization_Id_id or request.user.Organization_Id,
            Name=tenant.account.Organization_Name, Mail_Id=tenant.account.Mail,
            TicketManagement_Id=body.get('Ticket_No') or TicketManagement_I(),
        )
        serializer = TicketManagementSerializer(data=fields)
        serializer.is_valid(raise_exception=True)
        ticket = serializer.save(Created_By=request.user, Updated_By=request.user, Updated_Date=timezone.now())
        return Response({'id': ticket.pk, 'Ticket_No': ticket.TicketManagement_Id}, status=201)
