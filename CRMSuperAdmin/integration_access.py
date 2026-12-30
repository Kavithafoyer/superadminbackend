"""Tenant and action checks shared by registry endpoints and outbound services."""
from types import SimpleNamespace

from django.db.models import Q
from django.utils.functional import SimpleLazyObject
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from .models import IntegrationProvider, IntegrationCredential


def tenant(user):
    org = getattr(user, 'Organization_Id', None)
    org = getattr(org, 'pk', org)
    if not org or not user.is_authenticated or not user.is_active:
        raise PermissionDenied('An active organization account is required.')
    return org


def require(user, action, model=IntegrationProvider):
    org = tenant(user)
    if not user.has_perm(f'{model._meta.app_label}.{action}_{model._meta.model_name}'):
        raise PermissionDenied('Integration action not permitted.')
    return org


def scoped(model, user):
    org = tenant(user)
    qs = model.objects.filter(Organization_Id_id=org)
    for field in model._meta.fields:
        if field.name in ('Provider_Id', 'Integration_Id', 'Category_Id', 'Webhook_Id',
                          'Connector_Id', 'Template_Id', 'Linked_Campaign_Id') and field.many_to_one:
            allowed = Q(**{field.name + '__isnull': True}) | Q(**{field.name + '__Organization_Id_id': org})
            if model is IntegrationProvider and field.name == 'Category_Id':
                # Legacy categories may be unassigned even when the provider has an owner.
                allowed |= Q(Category_Id__Organization_Id__isnull=True)
            qs = qs.filter(allowed)
    return qs


class RegistryPermission(BasePermission):
    def has_permission(self, request, view):
        model = view.registry_model
        action = getattr(view, 'registry_action', 'view')
        if action == 'crud':
            action = {'POST': 'add', 'PUT': 'change', 'PATCH': 'change',
                      'DELETE': 'delete'}.get(request.method, 'view')
        org = require(request.user, action, model)
        if getattr(view, 'registry_execute', False):
            require(request.user, 'execute')
        for related in getattr(view, 'registry_details', ()):
            require(request.user, 'view', related)
        if model is IntegrationProvider:
            from .tenant_settings import resolve_tenant
            for params in (request.query_params, request.data):
                if not hasattr(params, 'get'):
                    return False
                for field in ('Tenant_Id', 'tenant'):
                    key = params.get(field)
                    if key in (None, '', 'global', 'null'):
                        continue
                    try:
                        profile, _, _ = resolve_tenant(key)
                    except ValueError:
                        return False
                    if not profile.application_id or profile.application.organization_id != org:
                        return False
        if request.method in ('POST', 'PATCH', 'PUT'):
            data = request.data
            if not hasattr(data, 'get'):
                return False
            if data.get('Organization_Id') and str(data['Organization_Id']) != str(org):
                return False
            for field in model._meta.fields:
                if not field.many_to_one or not data.get(field.name):
                    continue
                related = field.related_model
                if field.name in ('Created_By', 'Updated_By', 'Organization_Id'):
                    continue
                qs = scoped(related, request.user)
                if hasattr(related, 'Is_Deleted'):
                    qs = qs.filter(Is_Deleted=False)
                if not str(data[field.name]).isdigit() or not qs.filter(pk=data[field.name]).exists():
                    return False
        return True


def save_record(serializer, user, **kwargs):
    org = tenant(user)
    fields = {f.name for f in serializer.Meta.model._meta.fields}
    if 'Created_By' in fields:
        if serializer.instance:
            serializer.validated_data.pop('Created_By', None)
        else:
            kwargs['Created_By'] = user
    if 'Updated_By' in fields:
        kwargs['Updated_By'] = user
    serializer.validated_data.pop('Organization_Id', None)
    return serializer.save(Organization_Id_id=org, **kwargs)


def enabled(provider, connected=True):
    if (provider.Is_Deleted or not provider.Is_Active or provider.Status == 'Disabled'
            or (connected and provider.Status != 'Connected')):
        raise PermissionDenied('Integration is not enabled for this action.')


def single(qs):
    rows = list(qs[:2])
    if len(rows) > 1:
        raise PermissionDenied('Select one active account in Integration Registry.')
    return rows[0] if rows else None


def account(user, provider):
    active = scoped(IntegrationCredential, user).filter(
        Integration_Id=provider, Is_Active=True, Is_Deleted=False)
    # The registry labels the primary account "Default". Never guess by row order.
    selected = single(active.filter(Extra_Config__account_label__iexact='Default')) or single(active)
    if selected and not isinstance(selected.Extra_Config, dict):
        raise PermissionDenied('Invalid credential configuration.')
    return selected


def resolve(user, channel, action='execute'):
    if action == 'execute':
        require(user, action)
    else:
        require(user, action, IntegrationCredential)
    providers = IntegrationProvider.objects.filter(Organization_Id_id=tenant(user))
    if channel == 'email':
        providers = providers.filter(Q(Protocol__iexact='SMTP') |
                                     Q(Provider_Code__iexact='email') | Q(Provider_Code__iexact='smtp') |
                                     Q(credentials__Organization_Id_id=tenant(user),
                                       credentials__Extra_Config__auth_method__iexact='SMTP Authentication')).distinct()
    else:
        providers = providers.filter(Q(Provider_Code__iexact=channel) |
                                     Q(Provider_Code__iexact=channel.split('_')[0]) |
                                     Q(Provider_Name__icontains=channel.split('_')[0]))
    provider = single(providers.filter(Is_Deleted=False, Is_Active=True).exclude(Status='Disabled'))
    if not provider:
        if providers.exists():
            raise PermissionDenied('Integration disabled or removed.')
        return None, None
    if not scoped(IntegrationProvider, user).filter(pk=provider.pk).exists():
        raise PermissionDenied('Invalid provider organization.')
    enabled(provider, connected=action == 'execute')
    cred = account(user, provider)
    if not cred and (action == 'execute' or provider.credentials.filter(Organization_Id_id=tenant(user)).exists()):
        raise PermissionDenied('No authorized integration account.')
    return provider, cred


def smtp_account(user):
    provider, cred = resolve(user, 'email')
    if not provider:
        return None
    extra = cred.Extra_Config or {}
    address = cred.App_Id or extra.get('username')
    host = extra.get('smtp_host')
    if not (host and address and cred.Api_Secret):
        raise PermissionDenied('Incomplete SMTP credentials.')
    return SimpleNamespace(MailId=address, SMTPHost=host,
                           Sender=extra.get('sender_email') or address,
                           Encryption=str(extra.get('encryption') or '').upper(),
                           SMTPPort=int(extra.get('smtp_port') or 587),
                           MailPassword=cred.Api_Secret, User_Id=user,
                           Organization_Id=SimpleLazyObject(lambda: provider.Organization_Id))
