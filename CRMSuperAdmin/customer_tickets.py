from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from tenant_management.models import TenantLifecycleProfile
from .models import Account, PurchaseActivation, Subscriptions, TicketManagement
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


class ProductPurchasedCustomersAPI(APIView):
    """Return distinct customers (Accounts) who purchased/subscribed to a given Product_Id."""
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        raw_pid = str(request.query_params.get('Product_Id') or request.query_params.get('product_id') or '').strip()
        if not raw_pid:
            return Response({'status': True, 'count': 0, 'data': []})
        if not raw_pid.isdigit():
            raise ValidationError({'Product_Id': 'A numeric Product_Id is required.'})
        product_id = int(raw_pid)

        from CRMSuperAdmin.views import get_user_scoped_product_and_tenant_ids
        is_unrestricted, allowed_prods, tenants_by_prod = get_user_scoped_product_and_tenant_ids(request.user)
        if not is_unrestricted:
            if not allowed_prods or product_id not in allowed_prods:
                return Response({'status': True, 'count': 0, 'data': []})

        sub_cust_ids = set(
            Subscriptions.objects.filter(
                Product_Id_id=product_id,
                Is_Deleted=False,
                Customer_Id__isnull=False,
            )
            .filter(Q(Is_Archived=False) | Q(Is_Archived__isnull=True))
            .values_list('Customer_Id_id', flat=True)
        )
        po_cust_ids = set(
            PurchaseActivation.objects.filter(
                Product_Id_id=product_id,
                Is_Deleted=False,
                Customer_Id__isnull=False,
            ).values_list('Customer_Id_id', flat=True)
        )
        tenant_pairs = list(
            TenantLifecycleProfile.objects.filter(
                product_id=product_id,
                account_id__isnull=False,
                account__Is_Deleted=False,
            ).values_list('account_id', 'id')
        )
        tenant_by_account = {}
        for acc_id, tid in tenant_pairs:
            tenant_by_account.setdefault(acc_id, tid)

        customer_ids = sub_cust_ids | po_cust_ids | set(tenant_by_account.keys())
        if not customer_ids:
            return Response({'status': True, 'count': 0, 'data': []})

        accounts_qs = Account.objects.filter(
            id__in=customer_ids,
            Is_Deleted=False,
        ).order_by('Organization_Name', 'Contact_Name', 'id')
        )
        if not is_unrestricted:
            t_set = tenants_by_prod.get(product_id)
            if t_set is not None:
                allowed_acc_ids = set(
                    TenantLifecycleProfile.objects.filter(
                        id__in=t_set,
                        account_id__isnull=False,
                    ).values_list('account_id', flat=True)
                )
                accounts_qs = accounts_qs.filter(id__in=allowed_acc_ids)
        accounts_qs = accounts_qs.order_by('Organization_Name', 'Contact_Name', 'id')

        data = []
        for acc in accounts_qs:
            customer_name = (acc.Organization_Name or acc.Contact_Name or f'Customer #{acc.id}').strip()
            data.append({
                'id': acc.id,
                'Account_Id': acc.Account_Id or f'ACC-{acc.id}',
                'Customer_Name': customer_name,
                'Organization_Name': acc.Organization_Name or customer_name,
                'Contact_Name': (acc.Contact_Name or '').strip(),
                'Mail': (acc.Mail or '').strip(),
                'Phone_Number': (acc.Phone_Number or '').strip(),
                'Tenant_Id': tenant_by_account.get(acc.id),
            })

        return Response({'status': True, 'count': len(data), 'data': data})
