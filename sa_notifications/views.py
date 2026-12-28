from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from sa_notifications.models import (
    ApprovalRequest,
    Notification,
    NotificationCondition,
    NotificationEvent,
    NotificationRecipient,
    NotificationTemplate,
    NotificationWorkflow,
)
from sa_notifications.serializers import (
    ApprovalActionSerializer,
    ApprovalRequestSerializer,
    ApprovalSecureActionSerializer,
    NotificationConditionSerializer,
    NotificationEventSerializer,
    NotificationRecipientSerializer,
    NotificationSerializer,
    NotificationTemplateSerializer,
    NotificationWorkflowSerializer,
)
from sa_notifications.services import NotificationService


class IsSuperAdminPermission(BasePermission):
    """Allows access only to authenticated SuperAdmin/staff/superuser accounts."""

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            return False
        user_type = str(getattr(user, 'UserType', '') or '').strip().lower()
        return bool(user.is_superuser or user.is_staff or user_type == 'superadmin')


class _SuperAdminModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdminPermission]

    def _notif_item_type(self):
        name = self.__class__.__name__.lower()
        if 'template' in name:
            return 'template'
        if 'workflow' in name:
            return 'workflow'
        return 'event'

    def list(self, request, *args, **kwargs):
        tenant_id = request.query_params.get('Tenant_Id') or request.query_params.get('tenant')
        if tenant_id not in (None, '', 'global', 'null'):
            from CRMSuperAdmin.tenant_module_store import list_tenant_notifications
            rows = list_tenant_notifications(tenant_id, self._notif_item_type())
            return Response(rows)
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        tenant_id = data.get('Tenant_Id') or data.get('tenant') or request.query_params.get('Tenant_Id')
        if tenant_id not in (None, '', 'global', 'null'):
            from CRMSuperAdmin.tenant_module_store import save_tenant_notification
            res = save_tenant_notification(tenant_id, self._notif_item_type(), data)
            return Response(res, status=status.HTTP_201_CREATED)
        return super().create(request, *args, **kwargs)


class NotificationEventViewSet(_SuperAdminModelViewSet):
    queryset = NotificationEvent.objects.all()
    serializer_class = NotificationEventSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get('organization_id'):
            qs = qs.filter(organization_id=params.get('organization_id'))
        if params.get('status'):
            qs = qs.filter(status__iexact=params.get('status'))
        if params.get('search'):
            term = params.get('search').strip()
            from django.db.models import Q
            qs = qs.filter(Q(event_code__icontains=term) | Q(event_name__icontains=term) | Q(trigger_condition__icontains=term))
        return qs


class NotificationEventlistwithoutpaginaton(APIView):
    """Unpaginated list of NotificationEvent records for dropdowns and Events & Triggers table."""

    permission_classes = [IsSuperAdminPermission]

    def _list(self, params):
        from django.db.models import Q

        qs = NotificationEvent.objects.all().order_by('event_code', 'id')
        org_id = params.get('organization_id') or params.get('Organization_Id')
        if org_id not in (None, ''):
            qs = qs.filter(organization_id=org_id)

        status_val = params.get('status') or params.get('Status')
        if status_val and str(status_val).strip().lower() != 'all':
            qs = qs.filter(status__iexact=str(status_val).strip())

        is_active = params.get('is_active')
        if is_active is not None and str(is_active).strip() != '':
            qs = qs.filter(is_active=str(is_active).strip().lower() in ('true', '1', 'yes'))

        search = params.get('search')
        if search:
            term = str(search).strip()
            qs = qs.filter(
                Q(event_code__icontains=term)
                | Q(event_name__icontains=term)
                | Q(trigger_condition__icontains=term)
                | Q(app_name__icontains=term)
                | Q(model_name__icontains=term)
            )

        data = NotificationEventSerializer(qs, many=True).data
        return Response({'status': True, 'count': len(data), 'results': data}, status=status.HTTP_200_OK)

    def get(self, request):
        return self._list(request.query_params)

    def post(self, request):
        return self._list(request.data or {})


class NotificationWorkflowViewSet(_SuperAdminModelViewSet):
    queryset = NotificationWorkflow.objects.select_related('event', 'template').prefetch_related('conditions', 'recipients__user')
    serializer_class = NotificationWorkflowSerializer


class NotificationConditionViewSet(_SuperAdminModelViewSet):
    queryset = NotificationCondition.objects.select_related('workflow')
    serializer_class = NotificationConditionSerializer


class NotificationRecipientViewSet(_SuperAdminModelViewSet):
    queryset = NotificationRecipient.objects.select_related('workflow', 'template', 'event', 'user', 'role')
    serializer_class = NotificationRecipientSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get('template'):
            qs = qs.filter(template_id=params.get('template'))
        if params.get('event'):
            qs = qs.filter(event_id=params.get('event'))
        if params.get('workflow'):
            qs = qs.filter(workflow_id=params.get('workflow'))
        return qs


class NotificationTemplateViewSet(_SuperAdminModelViewSet):
    queryset = NotificationTemplate.objects.filter(is_deleted=False).select_related('workflow', 'event', 'organization_id').prefetch_related('recipients__user', 'recipients__role')
    serializer_class = NotificationTemplateSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get('organization_id'):
            qs = qs.filter(organization_id=params.get('organization_id'))
        if params.get('event'):
            qs = qs.filter(event_id=params.get('event'))
        if params.get('status'):
            qs = qs.filter(status__iexact=params.get('status'))
        if params.get('channel'):
            qs = qs.filter(channels__contains=[params.get('channel')])
        if params.get('search'):
            term = params.get('search').strip()
            from django.db.models import Q
            qs = qs.filter(
                Q(template_name__icontains=term)
                | Q(subject__icontains=term)
                | Q(event__event_name__icontains=term)
                | Q(event__event_code__icontains=term)
            )
        return qs

    def perform_destroy(self, instance):
        instance.is_deleted = True
        instance.is_active = False
        instance.save(update_fields=['is_deleted', 'is_active', 'updated_at'])


class ApprovalInboxView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        status_filter = (request.query_params.get('status') or 'PENDING').strip().upper()
        scope = (request.query_params.get('scope') or '').strip().lower()
        qs = ApprovalRequest.objects.select_related('workflow__event', 'content_type').prefetch_related('history__approver')
        event_code = (request.query_params.get('event_code') or '').strip()
        if event_code:
            qs = qs.filter(workflow__event__event_code=event_code)
        if status_filter != 'ALL':
            qs = qs.filter(status=status_filter)

        is_superadmin = IsSuperAdminPermission().has_permission(request, self)
        if not is_superadmin:
            qs = qs.exclude(
                content_type__app_label__iexact='CRMSuperAdmin',
                content_type__model='knowledgebaseapproval',
            )
        if scope == 'all' and is_superadmin:
            items = list(qs)
        else:
            # Filter to approval requests where the user is an active recipient on current_step
            eligible_pairs = set(
                NotificationRecipient.objects.filter(
                    user=request.user,
                    is_active=True,
                    workflow__workflow_type='APPROVAL',
                ).values_list('workflow_id', 'step_number')
            )
            items = [
                req for req in qs
                if (req.workflow_id, req.current_step) in eligible_pairs
            ]

        serializer = ApprovalRequestSerializer(items, many=True)
        return Response({'status': True, 'results': serializer.data}, status=status.HTTP_200_OK)


def _handle_approval_decision(service_kwargs):
    try:
        req = NotificationService().record_approval_decision(**service_kwargs)
        return Response(
            {'status': True, 'data': ApprovalRequestSerializer(req).data},
            status=status.HTTP_200_OK,
        )
    except ApprovalRequest.DoesNotExist:
        return Response({'status': False, 'error': 'Approval request not found.'}, status=status.HTTP_404_NOT_FOUND)
    except PermissionError as exc:
        return Response({'status': False, 'error': str(exc)}, status=status.HTTP_403_FORBIDDEN)
    except ValueError as exc:
        return Response({'status': False, 'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class ApprovalActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ser = ApprovalActionSerializer(data=request.data)
        if not ser.is_valid():
            return Response({'status': False, 'errors': ser.errors}, status=status.HTTP_400_BAD_REQUEST)
        return _handle_approval_decision(
            {
                'approval_request_id': ser.validated_data['resolved_request_id'],
                'action': ser.validated_data['action'],
                'actor': request.user,
                'comments': ser.validated_data.get('comments', ''),
                'require_current_step_recipient': True,
            }
        )


class ApprovalSecureActionView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        ser = ApprovalSecureActionSerializer(data=request.data)
        if not ser.is_valid():
            return Response({'status': False, 'errors': ser.errors}, status=status.HTTP_400_BAD_REQUEST)
        actor = request.user if getattr(request.user, 'is_authenticated', False) else None
        return _handle_approval_decision(
            {
                'secure_token': ser.validated_data['resolved_token'],
                'action': ser.validated_data['action'],
                'actor': actor,
                'comments': ser.validated_data.get('comments', ''),
                'require_current_step_recipient': False,
                'recipient_user_id': ser.validated_data.get('recipient_user_id'),
            }
        )


class NotificationFeedView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Notification.objects.filter(user=request.user).select_related('workflow', 'approval_request')
        unread_only = str(request.query_params.get('unread') or '').strip().lower() in ('1', 'true', 'yes')
        if unread_only:
            qs = qs.filter(is_read=False)
        unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
        serializer = NotificationSerializer(qs[:50], many=True)
        return Response(
            {
                'status': True,
                'unread_count': unread_count,
                'results': serializer.data,
            },
            status=status.HTTP_200_OK,
        )


class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        notif = Notification.objects.filter(pk=pk, user=request.user).first()
        if notif is None:
            return Response({'status': False, 'error': 'Notification not found.'}, status=status.HTTP_404_NOT_FOUND)
        if not notif.is_read:
            notif.is_read = True
            notif.read_at = timezone.now()
            notif.save(update_fields=['is_read', 'read_at'])
        return Response({'status': True, 'data': NotificationSerializer(notif).data}, status=status.HTTP_200_OK)


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated = Notification.objects.filter(user=request.user, is_read=False).update(
            is_read=True,
            read_at=timezone.now(),
        )
        return Response({'status': True, 'marked_read': updated}, status=status.HTTP_200_OK)



import csv
import json
from datetime import date, datetime

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q
from django.http import HttpResponse
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import ListAPIView
from rest_framework.renderers import JSONRenderer

from CRM.pagination import FlexiblePageNumberPagination
from CRM.settings import REST_FRAMEWORK
from CRMUserAdmin.models import Userorganizationmaster
from sa_notifications.models import (
    ApprovalLevel,
    ApprovalRule,
    AssignmentRule,
    AutoTaskRule,
    SLABusinessHours,
    SLAEscalationLevel,
    SLAHoliday,
    SLAPolicy,
    SLARule,
    TaskDefault,
    WorkflowApprovalAction,
    WorkflowDefault,
    WorkflowInstance,
    WorkflowInstanceStage,
    WorkflowStage,
    WorkflowTemplate,
)
from sa_notifications.serializers import (
    ApprovalLevelSerializer,
    ApprovalRuleSerializer,
    AssignmentRuleSerializer,
    AutoTaskRuleSerializer,
    SLABusinessHoursSerializer,
    SLAEscalationLevelSerializer,
    SLAHolidaySerializer,
    SLAPolicySerializer,
    SLARuleSerializer,
    TaskDefaultSerializer,
    WorkflowApprovalActionSerializer,
    WorkflowDefaultSerializer,
    WorkflowInstanceSerializer,
    WorkflowInstanceStageSerializer,
    WorkflowStageSerializer,
    WorkflowTemplateSerializer,
)
from sa_notifications.workflow_engine import (
    _authorize_stage_actor,
    activate_approval_rule,
    activate_workflow_template,
    approve_workflow_stage,
    compute_sla_deadlines,
    duplicate_workflow_template,
    ensure_template_mutable,
    evaluate_auto_task_rules,
    is_superadmin_user,
    is_user_in_organization,
    reassign_or_delegate_stage,
    reject_workflow_stage,
    request_changes_workflow_stage,
    resolve_assignee_by_rule,
    resolve_workflow_default_config,
    start_workflow_instance,
    start_workflow_with_phase2_defaults,
    transition_workflow_instance,
    validate_approval_level_config,
    validate_conditions_payload,
)

User = get_user_model()

class IsWorkflowAdminPermission(BasePermission):
    """Allow SuperAdmin/staff/superuser or organization-scoped Admin users."""

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            return False
        if is_superadmin_user(user):
            return True
        return str(getattr(user, 'UserType', '') or '').strip().lower() == 'admin'


def _json_response(payload, status_code=status.HTTP_200_OK):
    return HttpResponse(JSONRenderer().render(payload), content_type='application/json', status=status_code)


def _scope_queryset_by_org(qs, request, org_field='Organization_Id_id'):
    user = getattr(request, 'user', None)
    if user and user.is_authenticated and not is_superadmin_user(user):
        user_org = getattr(user, 'Organization_Id', None)
        if user_org is not None:
            qs = qs.filter(**{org_field: user_org})
    req_org = request.query_params.get('Organization_Id') or request.query_params.get('organization')
    if req_org not in (None, ''):
        if not str(req_org).isdigit():
            return qs.none()
        if user and user.is_authenticated and not is_superadmin_user(user):
            user_org = getattr(user, 'Organization_Id', None)
            if user_org is not None and int(req_org) != int(user_org):
                raise PermissionDenied('Cross-organization access is not permitted.')
        qs = qs.filter(**{org_field: int(req_org)})
    return qs


def _check_org_object_access(request, org_id):
    if not is_user_in_organization(request.user, org_id):
        raise PermissionDenied('You do not have permission to access records from another organization.')


def _resolve_requested_org_id(request, data):
    raw_org = data.get('Organization_Id') if isinstance(data, dict) else None
    if not is_superadmin_user(request.user):
        user_org = getattr(request.user, 'Organization_Id', None)
        if raw_org not in (None, '') and user_org is not None and int(raw_org) != int(user_org):
            raise PermissionDenied('Cannot create or modify records in another organization.')
        return user_org
    return raw_org


def _prepare_write_payload(request, data, include_created_by=True, include_org=True):
    payload = dict(data or {})
    user = getattr(request, 'user', None)
    if user and getattr(user, 'is_authenticated', False):
        if include_created_by and not payload.get('Created_By'):
            payload['Created_By'] = user.pk
        if not payload.get('Updated_By'):
            payload['Updated_By'] = user.pk
        if include_org and payload.get('Organization_Id') in (None, '') and not is_superadmin_user(user):
            user_org = getattr(user, 'Organization_Id', None)
            if user_org is not None:
                payload['Organization_Id'] = user_org
    return payload


def _parse_optional_date(val, field_name):
    if val in (None, ''):
        return None
    if isinstance(val, date):
        return val
    try:
        return date.fromisoformat(str(val).strip())
    except ValueError:
        raise ValueError(f'{field_name} must be a valid YYYY-MM-DD date.')


def _workflow_requestget(queryset, serializer_cls, filter_data, page):
    page_num = int(page or 1)
    if page_num < 1:
        raise ValueError('page must be >= 1')
    page_size = REST_FRAMEWORK.get('PAGE_SIZE', 10)
    startval = (page_num - 1) * page_size
    endval = page_num * page_size
    qs = queryset.filter(**filter_data).order_by('-id')
    count = qs.count()
    rows = qs[startval:endval]
    results = json.loads(JSONRenderer().render(serializer_cls(rows, many=True).data))
    return _json_response({'count': count, 'page': page_num, 'results': results}, status.HTTP_200_OK)


def _validate_workflow_template_payload(request, payload, instance=None):
    if instance is not None:
        ensure_template_mutable(instance)
    eff_from = _parse_optional_date(payload.get('Effective_From', getattr(instance, 'Effective_From', None)), 'Effective_From')
    eff_to = _parse_optional_date(payload.get('Effective_To', getattr(instance, 'Effective_To', None)), 'Effective_To')
    if eff_from and eff_to and eff_to < eff_from:
        raise ValueError('Effective_To cannot be earlier than Effective_From.')
    applies_to = payload.get('Applies_To')
    if applies_to is not None:
        if not isinstance(applies_to, list) or any(not str(item).strip() for item in applies_to):
            raise ValueError('Applies_To must be a list of non-empty transaction type strings.')
    org = payload.get('Organization_Id', getattr(instance, 'Organization_Id_id', None))
    code = payload.get('Template_Code', getattr(instance, 'Template_Code', None))
    version = payload.get('Version', getattr(instance, 'Version', 1))
    if code:
        qs = WorkflowTemplate.objects.filter(Organization_Id_id=org, Template_Code=code, Version=version, Is_Deleted=False)
        if instance is not None:
            qs = qs.exclude(pk=instance.pk)
        if qs.exists():
            raise ValueError('Template_Code and Version already exist for this organization.')
    new_status = payload.get('Status', getattr(instance, 'Status', 'Draft'))
    if new_status == 'Active':
        if instance is None:
            raise ValueError('Create the template in Draft first, add Start/End stages, then activate.')
        if (
            not instance.stages.filter(Is_Deleted=False, Stage_Type='Start').exists()
            or not instance.stages.filter(Is_Deleted=False, Stage_Type='End').exists()
        ):
            raise ValueError('Workflow template must contain at least one Start and one End stage before activation.')


def _validate_workflow_stage_payload(request, payload, instance=None):
    tmpl_id = payload.get('WorkflowTemplate_Id', getattr(instance, 'WorkflowTemplate_Id_id', None))
    template = WorkflowTemplate.objects.filter(pk=tmpl_id, Is_Deleted=False).first()
    if not template:
        raise ValueError('Valid active WorkflowTemplate_Id is required.')
    _check_org_object_access(request, template.Organization_Id_id)
    ensure_template_mutable(template)
    seq = payload.get('Sequence_No', getattr(instance, 'Sequence_No', None))
    if seq is None or int(seq) < 1:
        raise ValueError('Sequence_No must be a positive integer.')
    dup_qs = WorkflowStage.objects.filter(WorkflowTemplate_Id=template, Sequence_No=int(seq), Is_Deleted=False)
    if instance is not None:
        dup_qs = dup_qs.exclude(pk=instance.pk)
    if dup_qs.exists():
        raise ValueError(f'Sequence_No {seq} already exists in this template.')
    cond = payload.get('Conditions', getattr(instance, 'Conditions', {}))
    if cond:
        validate_conditions_payload(cond)
    assigned_user_id = payload.get('Assigned_User', getattr(instance, 'Assigned_User_id', None))
    if assigned_user_id not in (None, ''):
        user_obj = User.objects.filter(pk=assigned_user_id).first()
        if not user_obj or not user_obj.is_active:
            raise ValueError('Assigned user must exist and be active.')


def _validate_approval_rule_payload(request, payload, instance=None):
    eff_from = _parse_optional_date(payload.get('Effective_From', getattr(instance, 'Effective_From', None)), 'Effective_From')
    eff_to = _parse_optional_date(payload.get('Effective_To', getattr(instance, 'Effective_To', None)), 'Effective_To')
    if eff_from and eff_to and eff_to < eff_from:
        raise ValueError('Effective_To cannot be earlier than Effective_From.')
    if 'Conditions' in payload:
        validate_conditions_payload(payload.get('Conditions') or [])
    org = payload.get('Organization_Id', getattr(instance, 'Organization_Id_id', None))
    code = payload.get('Rule_Code', getattr(instance, 'Rule_Code', None))
    if code:
        qs = ApprovalRule.objects.filter(Organization_Id_id=org, Rule_Code=code, Is_Deleted=False)
        if instance is not None:
            qs = qs.exclude(pk=instance.pk)
        if qs.exists():
            raise ValueError('Rule_Code already exists for this organization.')
    new_status = payload.get('Status', getattr(instance, 'Status', 'Draft'))
    if new_status == 'Active':
        if instance is None:
            raise ValueError('Create the approval rule in Draft first, add levels, then activate.')
        if not instance.levels.filter(Is_Deleted=False, Is_Active=True).exists():
            raise ValueError('Approval rule must have at least one active approval level before activation.')


def _validate_approval_level_payload(request, payload, instance=None):
    rule_id = payload.get('ApprovalRule_Id', getattr(instance, 'ApprovalRule_Id_id', None))
    rule = ApprovalRule.objects.filter(pk=rule_id, Is_Deleted=False).first()
    if not rule:
        raise ValueError('Valid active ApprovalRule_Id is required.')
    _check_org_object_access(request, rule.Organization_Id_id)
    level_no = payload.get('Level_No', getattr(instance, 'Level_No', None))
    if level_no is None or int(level_no) < 1:
        raise ValueError('Level_No must be a positive integer.')
    dup_qs = ApprovalLevel.objects.filter(ApprovalRule_Id=rule, Level_No=int(level_no), Is_Deleted=False)
    if instance is not None:
        dup_qs = dup_qs.exclude(pk=instance.pk)
    if dup_qs.exists():
        raise ValueError(f'Level_No {level_no} already exists in this approval rule.')
    approver_user_id = payload.get('Approver_User', getattr(instance, 'Approver_User_id', None))
    approver_user_obj = User.objects.filter(pk=approver_user_id).first() if approver_user_id not in (None, '') else None
    validate_approval_level_config(
        {
            'Approver_Type': payload.get('Approver_Type', getattr(instance, 'Approver_Type', None)),
            'Approver_User': approver_user_obj,
            'Approver_Role': payload.get('Approver_Role', getattr(instance, 'Approver_Role', None)),
            'Approval_Condition': payload.get('Approval_Condition', getattr(instance, 'Approval_Condition', {})),
        },
        approval_type=rule.Approval_Type,
    )


def _resolve_record_by_params(qs, params, code_field=None):
    if params.get('id') not in (None, ''):
        return qs.get(id=params['id'])
    if code_field and params.get(code_field) not in (None, ''):
        return qs.get(**{code_field: params[code_field]})
    raise ValueError('id parameter is required')


def _extract_remarks(data):
    if not isinstance(data, dict):
        return ''
    return str(data.get('remarks') or data.get('Remarks') or '').strip()


# ==============================================================================
# 1. WorkflowTemplate APIs
# ==============================================================================

class WorkflowTemplateCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            _validate_workflow_template_payload(request, payload)
            serialize = WorkflowTemplateSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(WorkflowTemplate.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'WorkflowTemplate_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = WorkflowTemplateSerializer(module)
            return _json_response(serialize.data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowTemplate.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = WorkflowTemplate.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            if 'Organization_Id' in payload:
                _resolve_requested_org_id(request, payload)
            _validate_workflow_template_payload(request, payload, instance=module)
            serialize = WorkflowTemplateSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowTemplate.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = WorkflowTemplate.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            if 'Organization_Id' in payload:
                _resolve_requested_org_id(request, payload)
            _validate_workflow_template_payload(request, payload, instance=module)
            serialize = WorkflowTemplateSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowTemplate.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = WorkflowTemplate.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            ensure_template_mutable(module)
            serialize = WorkflowTemplateSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_By': request.user.pk, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowTemplate.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowTemplateListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowTemplate.objects.all()
    serializer_class = WorkflowTemplateSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(WorkflowTemplate.objects.filter(Q(Is_Deleted=False)), self.request).order_by('-id')


class WorkflowTemplateSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowTemplate.objects.all()
    serializer_class = WorkflowTemplateSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = WorkflowTemplate.objects.filter(
            (
                Q(Template_Name__icontains=data) |
                Q(Template_Code__icontains=data) |
                Q(WorkflowTemplate_Id__icontains=data) |
                Q(Business_Process__icontains=data) |
                Q(Workflow_Type__icontains=data) |
                Q(Status__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request)


class WorkflowTemplatelistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(WorkflowTemplate.objects.filter(Is_Deleted=False), request).order_by('-id')
        serialize = WorkflowTemplateSerializer(qs, many=True)
        return _json_response(serialize.data, status.HTTP_200_OK)


class WorkflowTemplateFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = WorkflowTemplate.objects.all()
    serializer_class = WorkflowTemplateSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('Template_Name'):
                filter_data['Template_Name__icontains'] = data.get('Template_Name')
            if data.get('Template_Code'):
                filter_data['Template_Code__icontains'] = data.get('Template_Code')
            if data.get('Business_Process'):
                filter_data['Business_Process__icontains'] = data.get('Business_Process')
            if data.get('Workflow_Type'):
                filter_data['Workflow_Type'] = data.get('Workflow_Type')
            if data.get('Status'):
                filter_data['Status'] = data.get('Status')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('Created_By'):
                filter_data['Created_By'] = data.get('Created_By')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(WorkflowTemplate.objects.all(), request)
            return _workflow_requestget(qs, WorkflowTemplateSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowTemplateExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(WorkflowTemplate.objects.filter(Is_Deleted=False), request).order_by('-id')
        if params.get('Status'):
            qs = qs.filter(Status__icontains=str(params.get('Status')).strip())
        if params.get('Business_Process'):
            qs = qs.filter(Business_Process__icontains=str(params.get('Business_Process')).strip())
        if params.get('search'):
            term = str(params.get('search')).strip()
            qs = qs.filter(
                Q(Template_Name__icontains=term)
                | Q(Template_Code__icontains=term)
                | Q(WorkflowTemplate_Id__icontains=term)
            )
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="workflow_templates_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Template Id', 'Template Code', 'Template Name', 'Business Process', 'Workflow Type', 'Version', 'Status'])
        for obj in qs:
            writer.writerow([
                obj.WorkflowTemplate_Id or '',
                obj.Template_Code or '',
                obj.Template_Name or '',
                obj.Business_Process or '',
                obj.Workflow_Type or '',
                str(obj.Version or 1),
                obj.Status or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


class WorkflowTemplateActivate(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            obj = _resolve_record_by_params(WorkflowTemplate.objects.filter(Is_Deleted=False), request.data, 'WorkflowTemplate_Id')
            _check_org_object_access(request, obj.Organization_Id_id)
            activate_workflow_template(obj, actor=request.user)
            return _json_response(WorkflowTemplateSerializer(obj).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowTemplate.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowTemplateDeactivate(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            obj = _resolve_record_by_params(WorkflowTemplate.objects.filter(Is_Deleted=False), request.data, 'WorkflowTemplate_Id')
            _check_org_object_access(request, obj.Organization_Id_id)
            obj.Status = 'Inactive'
            obj.Is_Active = False
            obj.Updated_By = request.user
            obj.Updated_Date = timezone.now()
            obj.save(update_fields=['Status', 'Is_Active', 'Updated_By', 'Updated_Date'])
            return _json_response(WorkflowTemplateSerializer(obj).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowTemplate.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowTemplateArchive(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            obj = _resolve_record_by_params(WorkflowTemplate.objects.filter(Is_Deleted=False), request.data, 'WorkflowTemplate_Id')
            _check_org_object_access(request, obj.Organization_Id_id)
            obj.Status = 'Archived'
            obj.Is_Active = False
            obj.Updated_By = request.user
            obj.Updated_Date = timezone.now()
            obj.save(update_fields=['Status', 'Is_Active', 'Updated_By', 'Updated_Date'])
            return _json_response(WorkflowTemplateSerializer(obj).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowTemplate.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowTemplateDuplicate(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            obj = _resolve_record_by_params(WorkflowTemplate.objects.filter(Is_Deleted=False), request.data, 'WorkflowTemplate_Id')
            _check_org_object_access(request, obj.Organization_Id_id)
            cloned = duplicate_workflow_template(
                obj,
                actor=request.user,
                template_name=request.data.get('Template_Name'),
                template_code=request.data.get('Template_Code'),
            )
            return _json_response(WorkflowTemplateSerializer(cloned).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowTemplate.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


# ==============================================================================
# 2. WorkflowStage APIs
# ==============================================================================

class WorkflowStageCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=False)
            _validate_workflow_stage_payload(request, payload)
            serialize = WorkflowStageSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(
                WorkflowStage.objects.filter(Is_Deleted=False),
                request,
                org_field='WorkflowTemplate_Id__Organization_Id_id',
            )
            module = _resolve_record_by_params(qs, request.query_params, 'WorkflowStage_Id')
            _check_org_object_access(request, module.WorkflowTemplate_Id.Organization_Id_id)
            serialize = WorkflowStageSerializer(module)
            return _json_response(serialize.data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowStage.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = WorkflowStage.objects.select_related('WorkflowTemplate_Id').get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.WorkflowTemplate_Id.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            _validate_workflow_stage_payload(request, payload, instance=module)
            serialize = WorkflowStageSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowStage.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = WorkflowStage.objects.select_related('WorkflowTemplate_Id').get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.WorkflowTemplate_Id.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            _validate_workflow_stage_payload(request, payload, instance=module)
            serialize = WorkflowStageSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowStage.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = WorkflowStage.objects.select_related('WorkflowTemplate_Id').get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.WorkflowTemplate_Id.Organization_Id_id)
            ensure_template_mutable(module.WorkflowTemplate_Id)
            serialize = WorkflowStageSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_By': request.user.pk, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowStage.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowStageListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowStage.objects.all()
    serializer_class = WorkflowStageSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(
            WorkflowStage.objects.filter(Q(Is_Deleted=False)),
            self.request,
            org_field='WorkflowTemplate_Id__Organization_Id_id',
        ).order_by('-id')


class WorkflowStageSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowStage.objects.all()
    serializer_class = WorkflowStageSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = WorkflowStage.objects.filter(
            (
                Q(Stage_Name__icontains=data) |
                Q(Stage_Code__icontains=data) |
                Q(WorkflowStage_Id__icontains=data) |
                Q(Stage_Type__icontains=data) |
                Q(Assigned_Role__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request, org_field='WorkflowTemplate_Id__Organization_Id_id')


class WorkflowStagelistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(
            WorkflowStage.objects.filter(Is_Deleted=False),
            request,
            org_field='WorkflowTemplate_Id__Organization_Id_id',
        ).order_by('Sequence_No', 'id')
        serialize = WorkflowStageSerializer(qs, many=True)
        return _json_response(serialize.data, status.HTTP_200_OK)


class WorkflowStageFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = WorkflowStage.objects.all()
    serializer_class = WorkflowStageSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('Stage_Name'):
                filter_data['Stage_Name__icontains'] = data.get('Stage_Name')
            if data.get('Stage_Code'):
                filter_data['Stage_Code__icontains'] = data.get('Stage_Code')
            if data.get('WorkflowTemplate_Id'):
                filter_data['WorkflowTemplate_Id'] = data.get('WorkflowTemplate_Id')
            if data.get('Stage_Type'):
                filter_data['Stage_Type'] = data.get('Stage_Type')
            if data.get('Created_By'):
                filter_data['Created_By'] = data.get('Created_By')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(
                WorkflowStage.objects.all(),
                request,
                org_field='WorkflowTemplate_Id__Organization_Id_id',
            )
            return _workflow_requestget(qs, WorkflowStageSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowStageExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(
            WorkflowStage.objects.select_related('WorkflowTemplate_Id').filter(Is_Deleted=False),
            request,
            org_field='WorkflowTemplate_Id__Organization_Id_id',
        ).order_by('-id')
        if params.get('WorkflowTemplate_Id'):
            qs = qs.filter(WorkflowTemplate_Id=params.get('WorkflowTemplate_Id'))
        if params.get('search'):
            term = str(params.get('search')).strip()
            qs = qs.filter(Q(Stage_Name__icontains=term) | Q(WorkflowStage_Id__icontains=term))
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="workflow_stages_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Stage Id', 'Template', 'Sequence No', 'Stage Name', 'Stage Type', 'Assigned Role'])
        for obj in qs:
            writer.writerow([
                obj.WorkflowStage_Id or '',
                obj.WorkflowTemplate_Id.Template_Name if obj.WorkflowTemplate_Id else '',
                str(obj.Sequence_No),
                obj.Stage_Name or '',
                obj.Stage_Type or '',
                obj.Assigned_Role or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


class WorkflowStageReorder(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            tmpl_pk = request.data.get('WorkflowTemplate_Id') or request.data.get('id')
            template = WorkflowTemplate.objects.get(pk=tmpl_pk, Is_Deleted=False)
            _check_org_object_access(request, template.Organization_Id_id)
            ensure_template_mutable(template)
            items = request.data.get('stages')
            if not isinstance(items, list) or not items:
                raise ValueError('Provide a non-empty list of {id, Sequence_No} items.')
            active_stages = {s.pk: s for s in template.stages.filter(Is_Deleted=False)}
            new_order = {}
            for item in items:
                if not isinstance(item, dict) or 'id' not in item or 'Sequence_No' not in item:
                    raise ValueError('Each reorder entry must include id and Sequence_No.')
                sid = int(item['id'])
                seq = int(item['Sequence_No'])
                if sid not in active_stages:
                    raise ValueError(f'Stage {sid} does not belong to this template.')
                if seq < 1:
                    raise ValueError('Sequence_No must be a positive integer.')
                new_order[sid] = seq
            if len(new_order.values()) != len(set(new_order.values())):
                raise ValueError('Duplicate Sequence_No values are not allowed.')
            if set(new_order.keys()) != set(active_stages.keys()):
                raise ValueError('Reorder payload must include all active stages of the template.')
            with transaction.atomic():
                template.stages.filter(Is_Deleted=False).update(Sequence_No=F('Sequence_No') + 1000000)
                now = timezone.now()
                for sid, seq in new_order.items():
                    WorkflowStage.objects.filter(pk=sid).update(Sequence_No=seq, Updated_By=request.user, Updated_Date=now)
            qs = template.stages.filter(Is_Deleted=False).order_by('Sequence_No', 'id')
            return _json_response(WorkflowStageSerializer(qs, many=True).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowTemplate.DoesNotExist:
            return Response({'detail': 'WorkflowTemplate not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowStageBulkSave(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            tmpl_pk = request.data.get('WorkflowTemplate_Id') or request.data.get('id')
            template = WorkflowTemplate.objects.get(pk=tmpl_pk, Is_Deleted=False)
            _check_org_object_access(request, template.Organization_Id_id)
            ensure_template_mutable(template)
            items = request.data.get('stages')
            if not isinstance(items, list) or not items:
                raise ValueError('Provide a non-empty list of stage objects.')
            seqs = [int(item.get('Sequence_No', 0)) for item in items]
            if any(s < 1 for s in seqs) or len(seqs) != len(set(seqs)):
                raise ValueError('All stages must have unique positive Sequence_No values.')
            now = timezone.now()
            with transaction.atomic():
                template.stages.filter(Is_Deleted=False).update(Sequence_No=F('Sequence_No') + 1000000)
                kept_ids = []
                for item in items:
                    item_data = _prepare_write_payload(request, item, include_created_by=True, include_org=False)
                    item_data['WorkflowTemplate_Id'] = template.pk
                    cond = item_data.get('Conditions')
                    if cond:
                        validate_conditions_payload(cond)
                    sid = item_data.pop('id', None)
                    if sid:
                        stage_obj = template.stages.filter(pk=sid, Is_Deleted=False).first()
                        if not stage_obj:
                            raise ValueError(f'Stage {sid} not found in this template.')
                        item_data['Updated_Date'] = now
                        ser = WorkflowStageSerializer(stage_obj, data=item_data, partial=True)
                    else:
                        ser = WorkflowStageSerializer(data=item_data)
                    if not ser.is_valid():
                        raise ValueError(ser.errors)
                    kept_ids.append(ser.save().pk)
                template.stages.filter(Is_Deleted=False).exclude(pk__in=kept_ids).update(
                    Is_Deleted=True, Is_Active=False, Updated_By=request.user, Updated_Date=now
                )
            qs = template.stages.filter(Is_Deleted=False).order_by('Sequence_No', 'id')
            return _json_response(WorkflowStageSerializer(qs, many=True).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowTemplate.DoesNotExist:
            return Response({'detail': 'WorkflowTemplate not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


# ==============================================================================
# 3. ApprovalRule APIs
# ==============================================================================

class ApprovalRuleCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            _validate_approval_rule_payload(request, payload)
            serialize = ApprovalRuleSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(ApprovalRule.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'ApprovalRule_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = ApprovalRuleSerializer(module)
            return _json_response(serialize.data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = ApprovalRule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            if 'Organization_Id' in payload:
                _resolve_requested_org_id(request, payload)
            _validate_approval_rule_payload(request, payload, instance=module)
            serialize = ApprovalRuleSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = ApprovalRule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            if 'Organization_Id' in payload:
                _resolve_requested_org_id(request, payload)
            _validate_approval_rule_payload(request, payload, instance=module)
            serialize = ApprovalRuleSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = ApprovalRule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = ApprovalRuleSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_By': request.user.pk, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class ApprovalRuleListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = ApprovalRule.objects.all()
    serializer_class = ApprovalRuleSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(ApprovalRule.objects.filter(Q(Is_Deleted=False)), self.request).order_by('-id')


class ApprovalRuleSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = ApprovalRule.objects.all()
    serializer_class = ApprovalRuleSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = ApprovalRule.objects.filter(
            (
                Q(Rule_Name__icontains=data) |
                Q(Rule_Code__icontains=data) |
                Q(ApprovalRule_Id__icontains=data) |
                Q(Applicable_Module__icontains=data) |
                Q(Transaction_Type__icontains=data) |
                Q(Status__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request)


class ApprovalRulelistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(ApprovalRule.objects.filter(Is_Deleted=False), request).order_by('-id')
        serialize = ApprovalRuleSerializer(qs, many=True)
        return _json_response(serialize.data, status.HTTP_200_OK)


class ApprovalRuleFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = ApprovalRule.objects.all()
    serializer_class = ApprovalRuleSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('Rule_Name'):
                filter_data['Rule_Name__icontains'] = data.get('Rule_Name')
            if data.get('Rule_Code'):
                filter_data['Rule_Code__icontains'] = data.get('Rule_Code')
            if data.get('Applicable_Module'):
                filter_data['Applicable_Module'] = data.get('Applicable_Module')
            if data.get('Transaction_Type'):
                filter_data['Transaction_Type__icontains'] = data.get('Transaction_Type')
            if data.get('Approval_Type'):
                filter_data['Approval_Type'] = data.get('Approval_Type')
            if data.get('Status'):
                filter_data['Status'] = data.get('Status')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('Created_By'):
                filter_data['Created_By'] = data.get('Created_By')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(ApprovalRule.objects.all(), request)
            return _workflow_requestget(qs, ApprovalRuleSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class ApprovalRuleExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(ApprovalRule.objects.filter(Is_Deleted=False), request).order_by('-id')
        if params.get('Status'):
            qs = qs.filter(Status__icontains=str(params.get('Status')).strip())
        if params.get('search'):
            term = str(params.get('search')).strip()
            qs = qs.filter(Q(Rule_Name__icontains=term) | Q(Rule_Code__icontains=term) | Q(ApprovalRule_Id__icontains=term))
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="approval_rules_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Rule Id', 'Rule Code', 'Rule Name', 'Applicable Module', 'Transaction Type', 'Approval Type', 'Status'])
        for obj in qs:
            writer.writerow([
                obj.ApprovalRule_Id or '',
                obj.Rule_Code or '',
                obj.Rule_Name or '',
                obj.Applicable_Module or '',
                obj.Transaction_Type or '',
                obj.Approval_Type or '',
                obj.Status or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


class ApprovalRuleActivate(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            obj = _resolve_record_by_params(ApprovalRule.objects.filter(Is_Deleted=False), request.data, 'ApprovalRule_Id')
            _check_org_object_access(request, obj.Organization_Id_id)
            activate_approval_rule(obj, actor=request.user)
            return _json_response(ApprovalRuleSerializer(obj).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class ApprovalRuleDeactivate(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            obj = _resolve_record_by_params(ApprovalRule.objects.filter(Is_Deleted=False), request.data, 'ApprovalRule_Id')
            _check_org_object_access(request, obj.Organization_Id_id)
            obj.Status = 'Inactive'
            obj.Is_Active = False
            obj.Updated_By = request.user
            obj.Updated_Date = timezone.now()
            obj.save(update_fields=['Status', 'Is_Active', 'Updated_By', 'Updated_Date'])
            return _json_response(ApprovalRuleSerializer(obj).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


# ==============================================================================
# 4. ApprovalLevel APIs
# ==============================================================================

class ApprovalLevelCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=False)
            _validate_approval_level_payload(request, payload)
            serialize = ApprovalLevelSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(
                ApprovalLevel.objects.filter(Is_Deleted=False),
                request,
                org_field='ApprovalRule_Id__Organization_Id_id',
            )
            module = _resolve_record_by_params(qs, request.query_params, 'ApprovalLevel_Id')
            _check_org_object_access(request, module.ApprovalRule_Id.Organization_Id_id)
            serialize = ApprovalLevelSerializer(module)
            return _json_response(serialize.data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalLevel.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = ApprovalLevel.objects.select_related('ApprovalRule_Id').get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.ApprovalRule_Id.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            _validate_approval_level_payload(request, payload, instance=module)
            serialize = ApprovalLevelSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalLevel.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = ApprovalLevel.objects.select_related('ApprovalRule_Id').get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.ApprovalRule_Id.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            _validate_approval_level_payload(request, payload, instance=module)
            serialize = ApprovalLevelSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalLevel.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = ApprovalLevel.objects.select_related('ApprovalRule_Id').get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.ApprovalRule_Id.Organization_Id_id)
            serialize = ApprovalLevelSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_By': request.user.pk, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalLevel.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class ApprovalLevelListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = ApprovalLevel.objects.all()
    serializer_class = ApprovalLevelSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(
            ApprovalLevel.objects.filter(Q(Is_Deleted=False)),
            self.request,
            org_field='ApprovalRule_Id__Organization_Id_id',
        ).order_by('-id')


class ApprovalLevelSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = ApprovalLevel.objects.all()
    serializer_class = ApprovalLevelSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = ApprovalLevel.objects.filter(
            (
                Q(Level_Name__icontains=data) |
                Q(ApprovalLevel_Id__icontains=data) |
                Q(Approver_Type__icontains=data) |
                Q(Approver_Role__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request, org_field='ApprovalRule_Id__Organization_Id_id')


class ApprovalLevellistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(
            ApprovalLevel.objects.filter(Is_Deleted=False),
            request,
            org_field='ApprovalRule_Id__Organization_Id_id',
        ).order_by('Level_No', 'id')
        serialize = ApprovalLevelSerializer(qs, many=True)
        return _json_response(serialize.data, status.HTTP_200_OK)


class ApprovalLevelFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = ApprovalLevel.objects.all()
    serializer_class = ApprovalLevelSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('Level_Name'):
                filter_data['Level_Name__icontains'] = data.get('Level_Name')
            if data.get('ApprovalRule_Id'):
                filter_data['ApprovalRule_Id'] = data.get('ApprovalRule_Id')
            if data.get('Approver_Type'):
                filter_data['Approver_Type'] = data.get('Approver_Type')
            if data.get('Created_By'):
                filter_data['Created_By'] = data.get('Created_By')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(
                ApprovalLevel.objects.all(),
                request,
                org_field='ApprovalRule_Id__Organization_Id_id',
            )
            return _workflow_requestget(qs, ApprovalLevelSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class ApprovalLevelExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(
            ApprovalLevel.objects.select_related('ApprovalRule_Id').filter(Is_Deleted=False),
            request,
            org_field='ApprovalRule_Id__Organization_Id_id',
        ).order_by('-id')
        if params.get('ApprovalRule_Id'):
            qs = qs.filter(ApprovalRule_Id=params.get('ApprovalRule_Id'))
        if params.get('search'):
            term = str(params.get('search')).strip()
            qs = qs.filter(Q(Level_Name__icontains=term) | Q(ApprovalLevel_Id__icontains=term))
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="approval_levels_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Level Id', 'Approval Rule', 'Level No', 'Level Name', 'Approver Type', 'Approver Role'])
        for obj in qs:
            writer.writerow([
                obj.ApprovalLevel_Id or '',
                obj.ApprovalRule_Id.Rule_Name if obj.ApprovalRule_Id else '',
                str(obj.Level_No),
                obj.Level_Name or '',
                obj.Approver_Type or '',
                obj.Approver_Role or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


class ApprovalLevelReorder(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            rule_pk = request.data.get('ApprovalRule_Id') or request.data.get('id')
            rule = ApprovalRule.objects.get(pk=rule_pk, Is_Deleted=False)
            _check_org_object_access(request, rule.Organization_Id_id)
            items = request.data.get('levels')
            if not isinstance(items, list) or not items:
                raise ValueError('Provide a non-empty list of {id, Level_No} items.')
            active_levels = {lvl.pk: lvl for lvl in rule.levels.filter(Is_Deleted=False)}
            new_order = {}
            for item in items:
                if not isinstance(item, dict) or 'id' not in item or 'Level_No' not in item:
                    raise ValueError('Each reorder entry must include id and Level_No.')
                lid = int(item['id'])
                lno = int(item['Level_No'])
                if lid not in active_levels:
                    raise ValueError(f'Approval level {lid} does not belong to this rule.')
                if lno < 1:
                    raise ValueError('Level_No must be a positive integer.')
                new_order[lid] = lno
            if len(new_order.values()) != len(set(new_order.values())):
                raise ValueError('Duplicate Level_No values are not allowed.')
            if set(new_order.keys()) != set(active_levels.keys()):
                raise ValueError('Reorder payload must include all active levels of the rule.')
            with transaction.atomic():
                rule.levels.filter(Is_Deleted=False).update(Level_No=F('Level_No') + 1000000)
                now = timezone.now()
                for lid, lno in new_order.items():
                    ApprovalLevel.objects.filter(pk=lid).update(Level_No=lno, Updated_By=request.user, Updated_Date=now)
            qs = rule.levels.filter(Is_Deleted=False).order_by('Level_No', 'id')
            return _json_response(ApprovalLevelSerializer(qs, many=True).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalRule.DoesNotExist:
            return Response({'detail': 'ApprovalRule not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class ApprovalLevelBulkSave(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            rule_pk = request.data.get('ApprovalRule_Id') or request.data.get('id')
            rule = ApprovalRule.objects.get(pk=rule_pk, Is_Deleted=False)
            _check_org_object_access(request, rule.Organization_Id_id)
            items = request.data.get('levels')
            if not isinstance(items, list) or not items:
                raise ValueError('Provide a non-empty list of approval level objects.')
            level_nos = [int(item.get('Level_No', 0)) for item in items]
            if any(n < 1 for n in level_nos) or len(level_nos) != len(set(level_nos)):
                raise ValueError('All levels must have unique positive Level_No values.')
            now = timezone.now()
            with transaction.atomic():
                rule.levels.filter(Is_Deleted=False).update(Level_No=F('Level_No') + 1000000)
                kept_ids = []
                for item in items:
                    item_data = _prepare_write_payload(request, item, include_created_by=True, include_org=False)
                    item_data['ApprovalRule_Id'] = rule.pk
                    lid = item_data.pop('id', None)
                    approver_uid = item_data.get('Approver_User')
                    approver_obj = User.objects.filter(pk=approver_uid).first() if approver_uid not in (None, '') else None
                    validate_approval_level_config(
                        {
                            'Approver_Type': item_data.get('Approver_Type'),
                            'Approver_User': approver_obj,
                            'Approver_Role': item_data.get('Approver_Role'),
                            'Approval_Condition': item_data.get('Approval_Condition', {}),
                        },
                        approval_type=rule.Approval_Type,
                    )
                    if lid:
                        lvl_obj = rule.levels.filter(pk=lid, Is_Deleted=False).first()
                        if not lvl_obj:
                            raise ValueError(f'Approval level {lid} not found in this rule.')
                        item_data['Updated_Date'] = now
                        ser = ApprovalLevelSerializer(lvl_obj, data=item_data, partial=True)
                    else:
                        ser = ApprovalLevelSerializer(data=item_data)
                    if not ser.is_valid():
                        raise ValueError(ser.errors)
                    kept_ids.append(ser.save().pk)
                rule.levels.filter(Is_Deleted=False).exclude(pk__in=kept_ids).update(
                    Is_Deleted=True, Is_Active=False, Updated_By=request.user, Updated_Date=now
                )
            qs = rule.levels.filter(Is_Deleted=False).order_by('Level_No', 'id')
            return _json_response(ApprovalLevelSerializer(qs, many=True).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except ApprovalRule.DoesNotExist:
            return Response({'detail': 'ApprovalRule not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


# ==============================================================================
# 5. WorkflowInstance APIs & Execution Endpoints
# ==============================================================================

class WorkflowInstanceCRUD(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        return Response({'detail': 'Direct creation is disabled; use WorkflowInstanceStart.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(WorkflowInstance.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'WorkflowInstance_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = WorkflowInstanceSerializer(module)
            return _json_response(serialize.data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowInstance.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        return Response({'detail': 'Direct updates are disabled; use workflow lifecycle actions.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def patch(self, request, *args, **kwargs):
        return Response({'detail': 'Direct updates are disabled; use workflow lifecycle actions.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def delete(self, request, *args, **kwargs):
        return Response({'detail': 'Historical workflow instances cannot be deleted.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)


class WorkflowInstanceListwithPagination(ListAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowInstance.objects.all()
    serializer_class = WorkflowInstanceSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(WorkflowInstance.objects.filter(Q(Is_Deleted=False)), self.request).order_by('-id')


class WorkflowInstanceSearch(ListAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowInstance.objects.all()
    serializer_class = WorkflowInstanceSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = WorkflowInstance.objects.filter(
            (
                Q(Instance_Name__icontains=data) |
                Q(Instance_Code__icontains=data) |
                Q(WorkflowInstance_Id__icontains=data) |
                Q(Source_Record_Id__icontains=data) |
                Q(Source_Record_Display__icontains=data) |
                Q(Workflow_Status__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request)


class WorkflowInstancelistwithoutpaginaton(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(WorkflowInstance.objects.filter(Is_Deleted=False), request).order_by('-id')
        serialize = WorkflowInstanceSerializer(qs, many=True)
        return _json_response(serialize.data, status.HTTP_200_OK)


class WorkflowInstanceFilter(ListAPIView):
    permission_classes = [IsAuthenticated]
    queryset = WorkflowInstance.objects.all()
    serializer_class = WorkflowInstanceSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('Instance_Name'):
                filter_data['Instance_Name__icontains'] = data.get('Instance_Name')
            if data.get('Instance_Code'):
                filter_data['Instance_Code__icontains'] = data.get('Instance_Code')
            if data.get('Source_Module'):
                filter_data['Source_Module'] = data.get('Source_Module')
            if data.get('Source_Record_Id'):
                filter_data['Source_Record_Id__icontains'] = data.get('Source_Record_Id')
            if data.get('Workflow_Status'):
                filter_data['Workflow_Status'] = data.get('Workflow_Status')
            if data.get('WorkflowTemplate_Id'):
                filter_data['WorkflowTemplate_Id'] = data.get('WorkflowTemplate_Id')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('Initiated_By'):
                filter_data['Initiated_By'] = data.get('Initiated_By')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Started_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(WorkflowInstance.objects.all(), request)
            return _workflow_requestget(qs, WorkflowInstanceSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowInstanceExportAPI(APIView):
    permission_classes = [IsAuthenticated]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(WorkflowInstance.objects.filter(Is_Deleted=False), request).order_by('-id')
        if params.get('Workflow_Status'):
            qs = qs.filter(Workflow_Status__icontains=str(params.get('Workflow_Status')).strip())
        if params.get('search'):
            term = str(params.get('search')).strip()
            qs = qs.filter(
                Q(Instance_Name__icontains=term)
                | Q(Instance_Code__icontains=term)
                | Q(WorkflowInstance_Id__icontains=term)
            )
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="workflow_instances_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Instance Id', 'Instance Code', 'Instance Name', 'Source Module', 'Source Record Id', 'Status', 'Current Stage No'])
        for obj in qs:
            writer.writerow([
                obj.WorkflowInstance_Id or '',
                obj.Instance_Code or '',
                obj.Instance_Name or '',
                obj.Source_Module or '',
                obj.Source_Record_Id or '',
                obj.Workflow_Status or '',
                str(obj.Current_Stage_No or ''),
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


class WorkflowInstanceStart(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            tmpl_val = data.get('WorkflowTemplate_Id')
            if tmpl_val in (None, ''):
                raise ValueError('WorkflowTemplate_Id is required.')
            template = (
                WorkflowTemplate.objects.filter(pk=tmpl_val, Is_Deleted=False).first()
                if str(tmpl_val).isdigit()
                else WorkflowTemplate.objects.filter(WorkflowTemplate_Id=str(tmpl_val), Is_Deleted=False).first()
            )
            if template is None:
                return Response({'detail': 'WorkflowTemplate not found.'}, status=status.HTTP_404_NOT_FOUND)
            source_module = data.get('Source_Module')
            valid_modules = {choice[0] for choice in WorkflowInstance.SOURCE_MODULE_CHOICES}
            if source_module not in valid_modules:
                raise ValueError('Valid Source_Module is required.')
            source_record_id = data.get('Source_Record_Id')
            if source_record_id in (None, ''):
                raise ValueError('Source_Record_Id is required.')
            context_data = data.get('Context_Data') or {}
            if not isinstance(context_data, dict):
                raise ValueError('Context_Data must be a JSON object.')
            org_obj = None
            org_id = data.get('Organization_Id')
            if org_id not in (None, ''):
                org_obj = Userorganizationmaster.objects.filter(pk=org_id, Is_Deleted=False).first()
                if org_obj is None:
                    return Response({'detail': 'Organization not found.'}, status=status.HTTP_404_NOT_FOUND)
            rule_obj = None
            rule_val = data.get('ApprovalRule_Id')
            if rule_val not in (None, ''):
                rule_obj = ApprovalRule.objects.filter(pk=rule_val, Is_Deleted=False).first()
                if rule_obj is None:
                    raise ValueError('Selected ApprovalRule_Id does not exist.')
            instance = start_workflow_instance(
                template=template,
                source_module=source_module,
                source_record_id=str(source_record_id),
                actor=request.user,
                organization=org_obj,
                approval_rule=rule_obj,
                instance_name=data.get('Instance_Name', ''),
                instance_code=data.get('Instance_Code'),
                source_record_display=data.get('Source_Record_Display', ''),
                source_model_key=data.get('Source_Model'),
                transaction_type=data.get('Transaction_Type', ''),
                context_data=context_data,
                remarks=data.get('Remarks', ''),
                allow_multiple=bool(data.get('allow_multiple', False)),
            )
            return _json_response(WorkflowInstanceSerializer(instance).data, status.HTTP_200_OK)
        except PermissionError as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


def _get_workflow_instance_for_action(request):
    lookup = dict(request.query_params.items())
    if isinstance(request.data, dict):
        lookup.update({k: v for k, v in request.data.items() if v not in (None, '')})
    qs = _scope_queryset_by_org(WorkflowInstance.objects.filter(Is_Deleted=False), request)
    obj = _resolve_record_by_params(qs, lookup, 'WorkflowInstance_Id')
    _check_org_object_access(request, obj.Organization_Id_id)
    return obj


class WorkflowInstanceCancel(APIView):
    permission_classes = [IsAuthenticated]

    def _handle(self, request):
        try:
            obj = _get_workflow_instance_for_action(request)
            updated = transition_workflow_instance(obj.pk, request.user, 'Cancelled', remarks=_extract_remarks(request.data))
            return _json_response(WorkflowInstanceSerializer(updated).data, status.HTTP_200_OK)
        except (PermissionDenied, PermissionError) as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowInstance.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def post(self, request, *args, **kwargs):
        return self._handle(request)

    def patch(self, request, *args, **kwargs):
        return self._handle(request)


class WorkflowInstanceHold(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            obj = _get_workflow_instance_for_action(request)
            updated = transition_workflow_instance(obj.pk, request.user, 'On Hold', remarks=_extract_remarks(request.data))
            return _json_response(WorkflowInstanceSerializer(updated).data, status.HTTP_200_OK)
        except (PermissionDenied, PermissionError) as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowInstance.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowInstanceResume(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            obj = _get_workflow_instance_for_action(request)
            updated = transition_workflow_instance(obj.pk, request.user, 'In Progress', remarks=_extract_remarks(request.data))
            return _json_response(WorkflowInstanceSerializer(updated).data, status.HTTP_200_OK)
        except (PermissionDenied, PermissionError) as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowInstance.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowInstanceApprove(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            obj = _get_workflow_instance_for_action(request)
            updated = approve_workflow_stage(obj.pk, request.user, remarks=_extract_remarks(request.data))
            return _json_response(WorkflowInstanceSerializer(updated).data, status.HTTP_200_OK)
        except (PermissionDenied, PermissionError) as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowInstance.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowInstanceReject(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            obj = _get_workflow_instance_for_action(request)
            updated = reject_workflow_stage(obj.pk, request.user, remarks=_extract_remarks(request.data))
            return _json_response(WorkflowInstanceSerializer(updated).data, status.HTTP_200_OK)
        except (PermissionDenied, PermissionError) as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowInstance.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowInstanceRequestChanges(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            obj = _get_workflow_instance_for_action(request)
            updated = request_changes_workflow_stage(obj.pk, request.user, remarks=_extract_remarks(request.data))
            return _json_response(WorkflowInstanceSerializer(updated).data, status.HTTP_200_OK)
        except (PermissionDenied, PermissionError) as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowInstance.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowInstanceReassign(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            obj = _get_workflow_instance_for_action(request)
            data = request.data or {}
            updated = reassign_or_delegate_stage(
                obj.pk,
                request.user,
                target_user_id=data.get('target_user_id'),
                target_role=data.get('target_role'),
                remarks=_extract_remarks(data),
                mode='Reassigned',
            )
            return _json_response(WorkflowInstanceSerializer(updated).data, status.HTTP_200_OK)
        except (PermissionDenied, PermissionError) as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowInstance.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowInstanceDelegate(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            obj = _get_workflow_instance_for_action(request)
            data = request.data or {}
            updated = reassign_or_delegate_stage(
                obj.pk,
                request.user,
                target_user_id=data.get('target_user_id'),
                target_role=data.get('target_role'),
                remarks=_extract_remarks(data),
                mode='Delegated',
            )
            return _json_response(WorkflowInstanceSerializer(updated).data, status.HTTP_200_OK)
        except (PermissionDenied, PermissionError) as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowInstance.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowInstanceMyPendingApprovals(ListAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowInstance.objects.all()
    serializer_class = WorkflowInstanceSerializer

    def get_queryset(self):
        base_qs = _scope_queryset_by_org(WorkflowInstance.objects.filter(Is_Deleted=False), self.request)
        qs = base_qs.filter(Workflow_Status='In Progress').prefetch_related('instance_stages')
        matching_ids = []
        for inst in qs:
            active_stage = next(
                (st for st in inst.instance_stages.all() if not st.Is_Deleted and st.Stage_Status == 'In Progress'),
                None,
            )
            if active_stage is None:
                continue
            try:
                _authorize_stage_actor(self.request.user, active_stage, inst)
                matching_ids.append(inst.pk)
            except (PermissionError, ValueError):
                continue
        return base_qs.filter(pk__in=matching_ids).order_by('-id')


class WorkflowInstanceMyInitiated(ListAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowInstance.objects.all()
    serializer_class = WorkflowInstanceSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(
            WorkflowInstance.objects.filter(Is_Deleted=False, Initiated_By=self.request.user),
            self.request,
        ).order_by('-id')


# ==============================================================================
# 6. WorkflowInstanceStage APIs
# ==============================================================================

class WorkflowInstanceStageCRUD(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        return Response({'detail': 'Direct creation is disabled; use WorkflowInstanceStart.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(
                WorkflowInstanceStage.objects.select_related('WorkflowInstance_Id').filter(Is_Deleted=False),
                request,
                org_field='WorkflowInstance_Id__Organization_Id_id',
            )
            module = _resolve_record_by_params(qs, request.query_params, 'WorkflowInstanceStage_Id')
            _check_org_object_access(request, module.WorkflowInstance_Id.Organization_Id_id)
            serialize = WorkflowInstanceStageSerializer(module)
            return _json_response(serialize.data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowInstanceStage.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        return Response({'detail': 'Instance stage snapshots are immutable.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def patch(self, request, *args, **kwargs):
        return Response({'detail': 'Instance stage snapshots are immutable.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def delete(self, request, *args, **kwargs):
        return Response({'detail': 'Historical workflow instance stages cannot be deleted.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)


class WorkflowInstanceStageListwithPagination(ListAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowInstanceStage.objects.all()
    serializer_class = WorkflowInstanceStageSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(
            WorkflowInstanceStage.objects.filter(Q(Is_Deleted=False)),
            self.request,
            org_field='WorkflowInstance_Id__Organization_Id_id',
        ).order_by('-id')


class WorkflowInstanceStageSearch(ListAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowInstanceStage.objects.all()
    serializer_class = WorkflowInstanceStageSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = WorkflowInstanceStage.objects.filter(
            (
                Q(Stage_Name__icontains=data) |
                Q(WorkflowInstanceStage_Id__icontains=data) |
                Q(Assigned_Role__icontains=data) |
                Q(Stage_Status__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request, org_field='WorkflowInstance_Id__Organization_Id_id')


class WorkflowInstanceStagelistwithoutpaginaton(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(
            WorkflowInstanceStage.objects.filter(Is_Deleted=False),
            request,
            org_field='WorkflowInstance_Id__Organization_Id_id',
        )
        if request.query_params.get('WorkflowInstance_Id'):
            qs = qs.filter(WorkflowInstance_Id=request.query_params['WorkflowInstance_Id'])
        serialize = WorkflowInstanceStageSerializer(qs.order_by('Stage_No', 'id'), many=True)
        return _json_response(serialize.data, status.HTTP_200_OK)


class WorkflowInstanceStageFilter(ListAPIView):
    permission_classes = [IsAuthenticated]
    queryset = WorkflowInstanceStage.objects.all()
    serializer_class = WorkflowInstanceStageSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('WorkflowInstance_Id'):
                filter_data['WorkflowInstance_Id'] = data.get('WorkflowInstance_Id')
            if data.get('Stage_Status'):
                filter_data['Stage_Status'] = data.get('Stage_Status')
            if data.get('Approval_Decision'):
                filter_data['Approval_Decision'] = data.get('Approval_Decision')
            if data.get('Assigned_To'):
                filter_data['Assigned_To'] = data.get('Assigned_To')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(
                WorkflowInstanceStage.objects.all(),
                request,
                org_field='WorkflowInstance_Id__Organization_Id_id',
            )
            return _workflow_requestget(qs, WorkflowInstanceStageSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowInstanceStageExportAPI(APIView):
    permission_classes = [IsAuthenticated]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(
            WorkflowInstanceStage.objects.select_related('WorkflowInstance_Id').filter(Is_Deleted=False),
            request,
            org_field='WorkflowInstance_Id__Organization_Id_id',
        ).order_by('-id')
        if params.get('WorkflowInstance_Id'):
            qs = qs.filter(WorkflowInstance_Id=params.get('WorkflowInstance_Id'))
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="workflow_instance_stages_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Instance Stage Id', 'Instance', 'Stage No', 'Stage Name', 'Stage Status', 'Approval Decision'])
        for obj in qs:
            writer.writerow([
                obj.WorkflowInstanceStage_Id or '',
                obj.WorkflowInstance_Id.WorkflowInstance_Id if obj.WorkflowInstance_Id else '',
                str(obj.Stage_No),
                obj.Stage_Name or '',
                obj.Stage_Status or '',
                obj.Approval_Decision or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


# ==============================================================================
# 7. WorkflowApprovalAction APIs (Append-Only Audit History)
# ==============================================================================

class WorkflowApprovalActionCRUD(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        return Response({'detail': 'Approval history is append-only.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(
                WorkflowApprovalAction.objects.select_related('WorkflowInstance_Id').all(),
                request,
                org_field='WorkflowInstance_Id__Organization_Id_id',
            )
            module = _resolve_record_by_params(qs, request.query_params, 'WorkflowApprovalAction_Id')
            _check_org_object_access(request, module.WorkflowInstance_Id.Organization_Id_id)
            serialize = WorkflowApprovalActionSerializer(module)
            return _json_response(serialize.data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowApprovalAction.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        return Response({'detail': 'Approval history is append-only.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def patch(self, request, *args, **kwargs):
        return Response({'detail': 'Approval history is append-only.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def delete(self, request, *args, **kwargs):
        return Response({'detail': 'Approval history is append-only.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)


class WorkflowApprovalActionListwithPagination(ListAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowApprovalAction.objects.all()
    serializer_class = WorkflowApprovalActionSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(
            WorkflowApprovalAction.objects.all(),
            self.request,
            org_field='WorkflowInstance_Id__Organization_Id_id',
        ).order_by('-id')


class WorkflowApprovalActionSearch(ListAPIView):
    permission_classes = [IsAuthenticated]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowApprovalAction.objects.all()
    serializer_class = WorkflowApprovalActionSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = WorkflowApprovalAction.objects.filter(
            Q(WorkflowApprovalAction_Id__icontains=data) |
            Q(Action_Type__icontains=data) |
            Q(Remarks__icontains=data) |
            Q(Previous_Status__icontains=data) |
            Q(New_Status__icontains=data)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request, org_field='WorkflowInstance_Id__Organization_Id_id')


class WorkflowApprovalActionlistwithoutpaginaton(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(
            WorkflowApprovalAction.objects.all(),
            request,
            org_field='WorkflowInstance_Id__Organization_Id_id',
        )
        if request.query_params.get('WorkflowInstance_Id'):
            qs = qs.filter(WorkflowInstance_Id=request.query_params['WorkflowInstance_Id'])
        serialize = WorkflowApprovalActionSerializer(qs.order_by('-id'), many=True)
        return _json_response(serialize.data, status.HTTP_200_OK)


class WorkflowApprovalActionFilter(ListAPIView):
    permission_classes = [IsAuthenticated]
    queryset = WorkflowApprovalAction.objects.all()
    serializer_class = WorkflowApprovalActionSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {}
            if data.get('WorkflowInstance_Id'):
                filter_data['WorkflowInstance_Id'] = data.get('WorkflowInstance_Id')
            if data.get('WorkflowInstanceStage_Id'):
                filter_data['WorkflowInstanceStage_Id'] = data.get('WorkflowInstanceStage_Id')
            if data.get('Action_Type'):
                filter_data['Action_Type'] = data.get('Action_Type')
            if data.get('Approver_User'):
                filter_data['Approver_User'] = data.get('Approver_User')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(
                WorkflowApprovalAction.objects.all(),
                request,
                org_field='WorkflowInstance_Id__Organization_Id_id',
            )
            return _workflow_requestget(qs, WorkflowApprovalActionSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowApprovalActionExportAPI(APIView):
    permission_classes = [IsAuthenticated]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(
            WorkflowApprovalAction.objects.select_related('WorkflowInstance_Id', 'Approver_User').all(),
            request,
            org_field='WorkflowInstance_Id__Organization_Id_id',
        ).order_by('-id')
        if params.get('WorkflowInstance_Id'):
            qs = qs.filter(WorkflowInstance_Id=params.get('WorkflowInstance_Id'))
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="workflow_approval_actions_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Action Id', 'Instance', 'Action Type', 'Approver', 'Previous Status', 'New Status', 'Action Date'])
        for obj in qs:
            writer.writerow([
                obj.WorkflowApprovalAction_Id or '',
                obj.WorkflowInstance_Id.WorkflowInstance_Id if obj.WorkflowInstance_Id else '',
                obj.Action_Type or '',
                getattr(obj.Approver_User, 'username', '') if obj.Approver_User else '',
                obj.Previous_Status or '',
                obj.New_Status or '',
                obj.Action_Date.isoformat() if obj.Action_Date else '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})

def _phase2_requestget(queryset, serializer_cls, filter_data, page):
    page_num = int(page or 1)
    if page_num < 1:
        raise ValueError('page must be >= 1')
    page_size = REST_FRAMEWORK.get('PAGE_SIZE', 10)
    startval = (page_num - 1) * page_size
    endval = page_num * page_size
    qs = queryset.filter(**filter_data).order_by('-id')
    count = qs.count()
    rows = qs[startval:endval]
    results = json.loads(JSONRenderer().render(serializer_cls(rows, many=True).data))
    return _json_response({'count': count, 'page': page_num, 'results': results}, status.HTTP_200_OK)


# ==============================================================================
# 1. WorkflowDefault APIs (Tab 1: Workflow Defaults)
# ==============================================================================

class WorkflowDefaultCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            serialize = WorkflowDefaultSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(WorkflowDefault.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'WorkflowDefault_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = WorkflowDefaultSerializer(module)
            return _json_response(serialize.data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowDefault.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = WorkflowDefault.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = WorkflowDefaultSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowDefault.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = WorkflowDefault.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = WorkflowDefaultSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowDefault.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = WorkflowDefault.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = WorkflowDefaultSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_By': request.user.pk, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowDefault.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowDefaultListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowDefault.objects.all()
    serializer_class = WorkflowDefaultSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(WorkflowDefault.objects.filter(Q(Is_Deleted=False)), self.request).order_by('-id')


class WorkflowDefaultSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = WorkflowDefault.objects.all()
    serializer_class = WorkflowDefaultSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = WorkflowDefault.objects.filter(
            (
                Q(WorkflowDefault_Id__icontains=data) |
                Q(Default_Assignee_Type__icontains=data) |
                Q(Default_Assignee_Role__icontains=data) |
                Q(Approval_Mode__icontains=data) |
                Q(Status__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request)


class WorkflowDefaultlistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(WorkflowDefault.objects.filter(Is_Deleted=False), request).order_by('-id')
        serialize = WorkflowDefaultSerializer(qs, many=True)
        return _json_response(serialize.data, status.HTTP_200_OK)


class WorkflowDefaultFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = WorkflowDefault.objects.all()
    serializer_class = WorkflowDefaultSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('Approval_Mode'):
                filter_data['Approval_Mode'] = data.get('Approval_Mode')
            if data.get('Status'):
                filter_data['Status'] = data.get('Status')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(WorkflowDefault.objects.all(), request)
            return _phase2_requestget(qs, WorkflowDefaultSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowDefaultExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(WorkflowDefault.objects.select_related('Default_Workflow_Id', 'Default_SLA_Id').filter(Is_Deleted=False), request).order_by('-id')
        if params.get('Status'):
            qs = qs.filter(Status__icontains=str(params.get('Status')).strip())
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="workflow_defaults_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Default Id', 'Default Workflow', 'Approval Mode', 'Auto Start', 'Auto Task', 'Default SLA', 'Status'])
        for obj in qs:
            writer.writerow([
                obj.WorkflowDefault_Id or '',
                obj.Default_Workflow_Id.Template_Name if obj.Default_Workflow_Id else '',
                obj.Approval_Mode or '',
                str(bool(obj.Auto_Start_Workflow)),
                str(bool(obj.Auto_Task_Creation)),
                obj.Default_SLA_Id.Policy_Name if obj.Default_SLA_Id else '',
                obj.Status or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


class WorkflowDefaultPublish(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            obj = _resolve_record_by_params(WorkflowDefault.objects.filter(Is_Deleted=False), request.data, 'WorkflowDefault_Id')
            _check_org_object_access(request, obj.Organization_Id_id)
            obj.Status = 'Published'
            obj.Is_Active = True
            obj.Updated_By = request.user
            obj.Updated_Date = timezone.now()
            obj.save(update_fields=['Status', 'Is_Active', 'Updated_By', 'Updated_Date'])
            return _json_response(WorkflowDefaultSerializer(obj).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except WorkflowDefault.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class WorkflowDefaultResolve(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        org_id = request.query_params.get('Organization_Id') or getattr(request.user, 'Organization_Id', None)
        cfg = resolve_workflow_default_config(org_id)
        if not cfg:
            return Response({'detail': 'No WorkflowDefault configured.'}, status=status.HTTP_404_NOT_FOUND)
        return _json_response(WorkflowDefaultSerializer(cfg).data, status.HTTP_200_OK)


# ==============================================================================
# 2. TaskDefault APIs (Tab 3: Task Type Defaults & Settings)
# ==============================================================================

class TaskDefaultCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            serialize = TaskDefaultSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(TaskDefault.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'TaskDefault_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            return _json_response(TaskDefaultSerializer(module).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except TaskDefault.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaskDefault.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = TaskDefaultSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except TaskDefault.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = TaskDefault.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = TaskDefaultSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except TaskDefault.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = TaskDefault.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = TaskDefaultSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_By': request.user.pk, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except TaskDefault.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class TaskDefaultListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = TaskDefault.objects.all()
    serializer_class = TaskDefaultSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(TaskDefault.objects.filter(Q(Is_Deleted=False)), self.request).order_by('-id')


class TaskDefaultSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = TaskDefault.objects.all()
    serializer_class = TaskDefaultSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = TaskDefault.objects.filter(
            (
                Q(TaskDefault_Id__icontains=data) |
                Q(Task_Type__icontains=data) |
                Q(Module__icontains=data) |
                Q(Default_Priority__icontains=data) |
                Q(Status__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request)


class TaskDefaultlistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(TaskDefault.objects.filter(Is_Deleted=False), request).order_by('-id')
        return _json_response(TaskDefaultSerializer(qs, many=True).data, status.HTTP_200_OK)


class TaskDefaultFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = TaskDefault.objects.all()
    serializer_class = TaskDefaultSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('Task_Type'):
                filter_data['Task_Type__icontains'] = data.get('Task_Type')
            if data.get('Module'):
                filter_data['Module'] = data.get('Module')
            if data.get('Default_Priority'):
                filter_data['Default_Priority'] = data.get('Default_Priority')
            if data.get('Status'):
                filter_data['Status'] = data.get('Status')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(TaskDefault.objects.all(), request)
            return _phase2_requestget(qs, TaskDefaultSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class TaskDefaultExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(TaskDefault.objects.filter(Is_Deleted=False), request).order_by('-id')
        if params.get('Module'):
            qs = qs.filter(Module__icontains=str(params.get('Module')).strip())
        if params.get('Status'):
            qs = qs.filter(Status__icontains=str(params.get('Status')).strip())
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="task_defaults_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Task Default Id', 'Task Type', 'Module', 'Default Owner', 'Priority', 'Due In', 'SLA Enabled', 'Status'])
        for obj in qs:
            writer.writerow([
                obj.TaskDefault_Id or '',
                obj.Task_Type or '',
                obj.Module or '',
                obj.Default_Owner_Role or obj.Default_Owner_Type or '',
                obj.Default_Priority or '',
                f"{obj.Default_Due_In} {obj.Due_Unit}",
                'Yes' if obj.SLA_Enabled else 'No',
                obj.Status or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


# ==============================================================================
# 3. AutoTaskRule APIs (Tab 3: Auto Task Rules)
# ==============================================================================

class AutoTaskRuleCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            if payload.get('Conditions'):
                validate_conditions_payload(payload['Conditions'])
            serialize = AutoTaskRuleSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(AutoTaskRule.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'AutoTaskRule_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            return _json_response(AutoTaskRuleSerializer(module).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except AutoTaskRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = AutoTaskRule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            if payload.get('Conditions'):
                validate_conditions_payload(payload['Conditions'])
            serialize = AutoTaskRuleSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except AutoTaskRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = AutoTaskRule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            if payload.get('Conditions'):
                validate_conditions_payload(payload['Conditions'])
            serialize = AutoTaskRuleSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except AutoTaskRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = AutoTaskRule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = AutoTaskRuleSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_By': request.user.pk, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except AutoTaskRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class AutoTaskRuleListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = AutoTaskRule.objects.all()
    serializer_class = AutoTaskRuleSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(AutoTaskRule.objects.filter(Q(Is_Deleted=False)), self.request).order_by('-id')


class AutoTaskRuleSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = AutoTaskRule.objects.all()
    serializer_class = AutoTaskRuleSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = AutoTaskRule.objects.filter(
            (
                Q(AutoTaskRule_Id__icontains=data) |
                Q(Rule_Name__icontains=data) |
                Q(Trigger_Event__icontains=data) |
                Q(Task_To_Create__icontains=data) |
                Q(Status__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request)


class AutoTaskRulelistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(AutoTaskRule.objects.filter(Is_Deleted=False), request).order_by('-id')
        return _json_response(AutoTaskRuleSerializer(qs, many=True).data, status.HTTP_200_OK)


class AutoTaskRuleFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = AutoTaskRule.objects.all()
    serializer_class = AutoTaskRuleSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('Rule_Name'):
                filter_data['Rule_Name__icontains'] = data.get('Rule_Name')
            if data.get('Trigger_Event'):
                filter_data['Trigger_Event__icontains'] = data.get('Trigger_Event')
            if data.get('Module'):
                filter_data['Module'] = data.get('Module')
            if data.get('Status'):
                filter_data['Status'] = data.get('Status')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(AutoTaskRule.objects.all(), request)
            return _phase2_requestget(qs, AutoTaskRuleSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class AutoTaskRuleExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(AutoTaskRule.objects.filter(Is_Deleted=False), request).order_by('-id')
        if params.get('Status'):
            qs = qs.filter(Status__icontains=str(params.get('Status')).strip())
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="auto_task_rules_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Auto Task Rule Id', 'Rule Name', 'Trigger Event', 'Task To Create', 'Assign To', 'Status'])
        for obj in qs:
            writer.writerow([
                obj.AutoTaskRule_Id or '',
                obj.Rule_Name or '',
                obj.Trigger_Event or '',
                obj.Task_To_Create or '',
                obj.Assign_To_Role or obj.Assign_To_Type or '',
                obj.Status or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


# ==============================================================================
# 4. AssignmentRule APIs (Tab 4: Assignment Rules)
# ==============================================================================

class AssignmentRuleCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            if payload.get('Criteria'):
                validate_conditions_payload(payload['Criteria'])
            serialize = AssignmentRuleSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(AssignmentRule.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'AssignmentRule_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            return _json_response(AssignmentRuleSerializer(module).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except AssignmentRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = AssignmentRule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            if payload.get('Criteria'):
                validate_conditions_payload(payload['Criteria'])
            serialize = AssignmentRuleSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except AssignmentRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = AssignmentRule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            if payload.get('Criteria'):
                validate_conditions_payload(payload['Criteria'])
            serialize = AssignmentRuleSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except AssignmentRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = AssignmentRule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = AssignmentRuleSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_By': request.user.pk, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except AssignmentRule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class AssignmentRuleListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = AssignmentRule.objects.all()
    serializer_class = AssignmentRuleSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(AssignmentRule.objects.filter(Q(Is_Deleted=False)), self.request).order_by('Priority', '-id')


class AssignmentRuleSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = AssignmentRule.objects.all()
    serializer_class = AssignmentRuleSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = AssignmentRule.objects.filter(
            (
                Q(AssignmentRule_Id__icontains=data) |
                Q(Rule_Name__icontains=data) |
                Q(Applies_To__icontains=data) |
                Q(Assignment_Type__icontains=data) |
                Q(Assign_To_Team__icontains=data) |
                Q(Criteria_Summary__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('Priority', '-id')
        return _scope_queryset_by_org(qs, self.request)


class AssignmentRulelistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(AssignmentRule.objects.filter(Is_Deleted=False), request).order_by('Priority', '-id')
        return _json_response(AssignmentRuleSerializer(qs, many=True).data, status.HTTP_200_OK)


class AssignmentRuleFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = AssignmentRule.objects.all()
    serializer_class = AssignmentRuleSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('Rule_Name'):
                filter_data['Rule_Name__icontains'] = data.get('Rule_Name')
            if data.get('Applies_To'):
                filter_data['Applies_To'] = data.get('Applies_To')
            if data.get('Assignment_Type'):
                filter_data['Assignment_Type'] = data.get('Assignment_Type')
            if data.get('Status'):
                filter_data['Status'] = data.get('Status')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(AssignmentRule.objects.all(), request)
            return _phase2_requestget(qs, AssignmentRuleSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class AssignmentRuleExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(AssignmentRule.objects.filter(Is_Deleted=False), request).order_by('Priority', '-id')
        if params.get('Applies_To'):
            qs = qs.filter(Applies_To__icontains=str(params.get('Applies_To')).strip())
        if params.get('Status'):
            qs = qs.filter(Status__icontains=str(params.get('Status')).strip())
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="assignment_rules_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Assignment Rule Id', 'Rule Name', 'Applies To', 'Assignment Type', 'Assign To', 'Criteria Summary', 'Status'])
        for obj in qs:
            writer.writerow([
                obj.AssignmentRule_Id or '',
                obj.Rule_Name or '',
                obj.Applies_To or '',
                obj.Assignment_Type or '',
                obj.Assign_To_Team or '',
                obj.Criteria_Summary or '',
                obj.Status or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


class AssignmentRuleResolve(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            org_id = data.get('Organization_Id') or getattr(request.user, 'Organization_Id', None)
            applies_to = data.get('Applies_To')
            if not applies_to:
                raise ValueError('Applies_To is required.')
            result = resolve_assignee_by_rule(org_id, applies_to, data.get('Context_Data') or {})
            if not result:
                return Response({'detail': 'No matching active AssignmentRule found.'}, status=status.HTTP_404_NOT_FOUND)
            return _json_response(result, status.HTTP_200_OK)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


# ==============================================================================
# 5. SLAPolicy APIs (Tab 6: SLAs & Escalations)
# ==============================================================================

class SLAPolicyCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            serialize = SLAPolicySerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(SLAPolicy.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'SLAPolicy_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            return _json_response(SLAPolicySerializer(module).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAPolicy.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = SLAPolicy.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = SLAPolicySerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAPolicy.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = SLAPolicy.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = SLAPolicySerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAPolicy.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = SLAPolicy.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = SLAPolicySerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_By': request.user.pk, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAPolicy.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLAPolicyListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = SLAPolicy.objects.all()
    serializer_class = SLAPolicySerializer

    def get_queryset(self):
        return _scope_queryset_by_org(SLAPolicy.objects.filter(Q(Is_Deleted=False)), self.request).order_by('-id')


class SLAPolicySearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = SLAPolicy.objects.all()
    serializer_class = SLAPolicySerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = SLAPolicy.objects.filter(
            (
                Q(SLAPolicy_Id__icontains=data) |
                Q(Policy_Name__icontains=data) |
                Q(Module__icontains=data) |
                Q(Applies_To__icontains=data) |
                Q(Priority__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('-id')
        return _scope_queryset_by_org(qs, self.request)


class SLAPolicylistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(SLAPolicy.objects.filter(Is_Deleted=False), request).order_by('-id')
        return _json_response(SLAPolicySerializer(qs, many=True).data, status.HTTP_200_OK)


class SLAPolicyFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLAPolicy.objects.all()
    serializer_class = SLAPolicySerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('Policy_Name'):
                filter_data['Policy_Name__icontains'] = data.get('Policy_Name')
            if data.get('Module'):
                filter_data['Module'] = data.get('Module')
            if data.get('Priority'):
                filter_data['Priority'] = data.get('Priority')
            if data.get('Status'):
                filter_data['Status'] = data.get('Status')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(SLAPolicy.objects.all(), request)
            return _phase2_requestget(qs, SLAPolicySerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLAPolicyExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(SLAPolicy.objects.filter(Is_Deleted=False), request).order_by('-id')
        if params.get('Module'):
            qs = qs.filter(Module__icontains=str(params.get('Module')).strip())
        if params.get('Status'):
            qs = qs.filter(Status__icontains=str(params.get('Status')).strip())
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="sla_policies_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Policy Id', 'Policy Name', 'Module', 'Priority', 'Response Time', 'Resolution Time', 'Status'])
        for obj in qs:
            writer.writerow([
                obj.SLAPolicy_Id or '',
                obj.Policy_Name or '',
                obj.Module or '',
                obj.Priority or '',
                f"{obj.Response_Time} {obj.Response_Unit}",
                f"{obj.Resolution_Time} {obj.Resolution_Unit}",
                obj.Status or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


# ==============================================================================
# 6. SLAEscalationLevel APIs (Tab 6: Escalation Matrix)
# ==============================================================================

class SLAEscalationLevelCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            serialize = SLAEscalationLevelSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(SLAEscalationLevel.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'SLAEscalationLevel_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            return _json_response(SLAEscalationLevelSerializer(module).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAEscalationLevel.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = SLAEscalationLevel.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = SLAEscalationLevelSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAEscalationLevel.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = SLAEscalationLevel.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = SLAEscalationLevelSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAEscalationLevel.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = SLAEscalationLevel.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = SLAEscalationLevelSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_By': request.user.pk, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAEscalationLevel.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLAEscalationLevelListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = SLAEscalationLevel.objects.all()
    serializer_class = SLAEscalationLevelSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(SLAEscalationLevel.objects.filter(Q(Is_Deleted=False)), self.request).order_by('Level_No', '-id')


class SLAEscalationLevelSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    pagination_class = FlexiblePageNumberPagination
    queryset = SLAEscalationLevel.objects.all()
    serializer_class = SLAEscalationLevelSerializer

    def get_queryset(self):
        data = self.request.GET.get('search', '')
        qs = SLAEscalationLevel.objects.filter(
            (
                Q(SLAEscalationLevel_Id__icontains=data) |
                Q(Level_Code__icontains=data) |
                Q(Escalate_To_Role__icontains=data)
            ) & Q(Is_Deleted=False)
        ).order_by('Level_No', '-id')
        return _scope_queryset_by_org(qs, self.request)


class SLAEscalationLevellistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(SLAEscalationLevel.objects.filter(Is_Deleted=False), request).order_by('Level_No', 'id')
        return _json_response(SLAEscalationLevelSerializer(qs, many=True).data, status.HTTP_200_OK)


class SLAEscalationLevelFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLAEscalationLevel.objects.all()
    serializer_class = SLAEscalationLevelSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            filter_data = {'Is_Deleted': False}
            if data.get('SLAPolicy_Id'):
                filter_data['SLAPolicy_Id'] = data.get('SLAPolicy_Id')
            if data.get('Level_Code'):
                filter_data['Level_Code'] = data.get('Level_Code')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(SLAEscalationLevel.objects.all(), request)
            return _phase2_requestget(qs, SLAEscalationLevelSerializer, filter_data, data.get('page', 1))
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLAEscalationLevelExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(SLAEscalationLevel.objects.select_related('SLAPolicy_Id').filter(Is_Deleted=False), request).order_by('Level_No', '-id')
        if params.get('SLAPolicy_Id'):
            qs = qs.filter(SLAPolicy_Id=params.get('SLAPolicy_Id'))
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="sla_escalation_levels_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Escalation Id', 'Policy Name', 'Level Code', 'Escalate To Role', 'After Breach'])
        for obj in qs:
            writer.writerow([
                obj.SLAEscalationLevel_Id or '',
                obj.SLAPolicy_Id.Policy_Name if obj.SLAPolicy_Id else '',
                obj.Level_Code or f'L{obj.Level_No}',
                obj.Escalate_To_Role or '',
                f"+{obj.After_Breach_Value} {obj.After_Breach_Unit}",
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


class SLAEscalationBulkSave(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            policy_pk = request.data.get('SLAPolicy_Id') or request.data.get('id')
            policy = SLAPolicy.objects.get(pk=policy_pk, Is_Deleted=False)
            _check_org_object_access(request, policy.Organization_Id_id)
            items = request.data.get('levels')
            if not isinstance(items, list) or not items:
                raise ValueError('Provide a non-empty list of escalation levels.')
            now = timezone.now()
            with transaction.atomic():
                kept_ids = []
                for idx, item in enumerate(items, start=1):
                    item_data = _prepare_write_payload(request, item, include_created_by=True, include_org=False)
                    item_data['SLAPolicy_Id'] = policy.pk
                    item_data['Organization_Id'] = policy.Organization_Id_id
                    item_data.setdefault('Level_No', idx)
                    item_data.setdefault('Level_Code', f"L{item_data['Level_No']}")
                    lid = item_data.pop('id', None)
                    if lid:
                        lvl_obj = policy.escalation_levels.filter(pk=lid, Is_Deleted=False).first()
                        if not lvl_obj:
                            raise ValueError(f'Escalation level {lid} not found in this SLA policy.')
                        item_data['Updated_Date'] = now
                        ser = SLAEscalationLevelSerializer(lvl_obj, data=item_data, partial=True)
                    else:
                        ser = SLAEscalationLevelSerializer(data=item_data)
                    if not ser.is_valid():
                        raise ValueError(ser.errors)
                    kept_ids.append(ser.save().pk)
                policy.escalation_levels.filter(Is_Deleted=False).exclude(pk__in=kept_ids).update(
                    Is_Deleted=True, Is_Active=False, Updated_By=request.user, Updated_Date=now
                )
            qs = policy.escalation_levels.filter(Is_Deleted=False).order_by('Level_No', 'id')
            return _json_response(SLAEscalationLevelSerializer(qs, many=True).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAPolicy.DoesNotExist:
            return Response({'detail': 'SLAPolicy not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLAEscalationEvaluate(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            policy_pk = request.data.get('SLAPolicy_Id') or request.data.get('id')
            policy = SLAPolicy.objects.get(pk=policy_pk, Is_Deleted=False)
            _check_org_object_access(request, policy.Organization_Id_id)
            from datetime import datetime
            started_raw = request.data.get('started_at')
            start_dt = datetime.fromisoformat(started_raw) if started_raw else timezone.now()
            return _json_response(compute_sla_deadlines(policy, start_dt=start_dt), status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAPolicy.DoesNotExist:
            return Response({'detail': 'SLAPolicy not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


# ==============================================================================
# 7. Phase 2 Runtime Orchestrator (Defaults + Rule + Assignment + SLA)
# ==============================================================================

class WorkflowInstancePhase2Start(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            source_module = data.get('Source_Module')
            source_record_id = data.get('Source_Record_Id')
            if not source_module or not source_record_id:
                raise ValueError('Source_Module and Source_Record_Id are required.')
            org_obj = None
            if data.get('Organization_Id') not in (None, ''):
                org_obj = Userorganizationmaster.objects.filter(pk=data.get('Organization_Id'), Is_Deleted=False).first()
                if org_obj is None:
                    return Response({'detail': 'Organization not found.'}, status=status.HTTP_404_NOT_FOUND)
            tmpl = None
            if data.get('WorkflowTemplate_Id') not in (None, ''):
                tmpl = WorkflowTemplate.objects.filter(pk=data.get('WorkflowTemplate_Id'), Is_Deleted=False).first()
                if tmpl is None:
                    return Response({'detail': 'WorkflowTemplate not found.'}, status=status.HTTP_404_NOT_FOUND)
            rule = None
            if data.get('ApprovalRule_Id') not in (None, ''):
                rule = ApprovalRule.objects.filter(pk=data.get('ApprovalRule_Id'), Is_Deleted=False).first()
            instance = start_workflow_with_phase2_defaults(
                source_module=source_module,
                source_record_id=str(source_record_id),
                actor=request.user,
                organization=org_obj,
                template=tmpl,
                approval_rule=rule,
                transaction_type=data.get('Transaction_Type', ''),
                context_data=data.get('Context_Data') or {},
                instance_name=data.get('Instance_Name', ''),
                source_record_display=data.get('Source_Record_Display', ''),
                source_model_key=data.get('Source_Model'),
                remarks=data.get('Remarks', ''),
                allow_multiple=bool(data.get('allow_multiple', False)),
            )
            return _json_response(WorkflowInstanceSerializer(instance).data, status.HTTP_200_OK)
        except PermissionError as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class NotificationWorkflowSaveAPI(APIView):
    """Single atomic Create/Edit/Retrieve API for NotificationWorkflow + Conditions + Recipients + Template."""

    permission_classes = [IsSuperAdminPermission]

    @staticmethod
    def _resolve_event_id(data):
        if data.get('event') not in (None, ''):
            return data.get('event')
        event_code = (data.get('event_code') or '').strip()
        if event_code:
            ev = NotificationEvent.objects.filter(event_code=event_code).first()
            if ev is None:
                raise ValueError(f'NotificationEvent with event_code "{event_code}" not found.')
            return ev.pk
        return None

    def _save_bundle(self, data, workflow=None, partial=False):
        with transaction.atomic():
            wf_data = {}
            event_id = self._resolve_event_id(data)
            if event_id is not None:
                wf_data['event'] = event_id
            for field in ('workflow_name', 'workflow_type', 'priority', 'stop_after_match', 'is_active'):
                if field in data:
                    wf_data[field] = data[field]
            if workflow is None:
                wf_data.setdefault('workflow_type', 'NOTIFICATION')
                wf_data.setdefault('priority', 1)
                wf_data.setdefault('stop_after_match', False)
                wf_data.setdefault('is_active', True)

            wf_ser = NotificationWorkflowSerializer(instance=workflow, data=wf_data, partial=partial)
            if not wf_ser.is_valid():
                return None, wf_ser.errors
            workflow = wf_ser.save()

            # Conditions (optional list under 'conditions' or single object under 'condition')
            if 'conditions' in data or 'condition' in data:
                raw_conditions = data.get('conditions') if 'conditions' in data else data.get('condition')
                if raw_conditions is None:
                    cond_list = []
                elif isinstance(raw_conditions, dict):
                    cond_list = [raw_conditions] if raw_conditions.get('field_name') else []
                elif isinstance(raw_conditions, list):
                    cond_list = [c for c in raw_conditions if isinstance(c, dict) and c.get('field_name')]
                else:
                    return None, {'conditions': 'conditions must be a list or condition object.'}

                if workflow.pk:
                    workflow.conditions.all().delete()
                for idx, cond in enumerate(cond_list, start=1):
                    cond_payload = {
                        'workflow': workflow.pk,
                        'field_name': cond.get('field_name'),
                        'operator': cond.get('operator', '='),
                        'value': cond.get('value', ''),
                        'logical_operator': cond.get('logical_operator', 'AND'),
                        'display_order': cond.get('display_order', idx),
                    }
                    cond_ser = NotificationConditionSerializer(data=cond_payload)
                    if not cond_ser.is_valid():
                        raise ValueError(cond_ser.errors)
                    cond_ser.save()

            # Recipients (optional list under 'recipients' or shorthand 'recipient_ids')
            if 'recipients' in data or 'recipient_ids' in data:
                rec_list = []
                if 'recipients' in data and isinstance(data.get('recipients'), list):
                    rec_list = data.get('recipients')
                elif 'recipient_ids' in data and isinstance(data.get('recipient_ids'), list):
                    rec_list = [{'user': uid} for uid in data.get('recipient_ids') if uid not in (None, '')]

                if workflow.pk:
                    workflow.recipients.all().delete()
                for rec in rec_list:
                    rec_payload = {
                        'workflow': workflow.pk,
                        'user': rec.get('user') if isinstance(rec, dict) else rec,
                        'recipient_type': rec.get('recipient_type', 'TO') if isinstance(rec, dict) else 'TO',
                        'step_number': rec.get('step_number', 1) if isinstance(rec, dict) else 1,
                        'is_active': rec.get('is_active', True) if isinstance(rec, dict) else True,
                    }
                    rec_ser = NotificationRecipientSerializer(data=rec_payload)
                    if not rec_ser.is_valid():
                        raise ValueError(rec_ser.errors)
                    rec_ser.save()

            # Template (nested 'template' dict or flat 'subject' / 'body_template' / 'html_enabled')
            tpl_input = data.get('template') if isinstance(data.get('template'), dict) else None
            has_flat_tpl = any(k in data for k in ('subject', 'body_template', 'html_enabled'))
            if tpl_input is not None or has_flat_tpl:
                src_tpl = tpl_input if tpl_input is not None else data
                existing_tpl = NotificationTemplate.objects.filter(workflow=workflow).first()
                tpl_payload = {'workflow': workflow.pk}
                for key in ('subject', 'body_template', 'html_enabled'):
                    if key in src_tpl:
                        tpl_payload[key] = src_tpl[key]
                tpl_ser = NotificationTemplateSerializer(
                    instance=existing_tpl,
                    data=tpl_payload,
                    partial=(existing_tpl is not None and partial),
                )
                if not tpl_ser.is_valid():
                    raise ValueError(tpl_ser.errors)
                tpl_ser.save()

            workflow = (
                NotificationWorkflow.objects.select_related('event', 'template')
                .prefetch_related('conditions', 'recipients__user')
                .get(pk=workflow.pk)
            )
            return NotificationWorkflowSerializer(workflow).data, None

    def get(self, request, *args, **kwargs):
        try:
            wf_id = request.query_params.get('id')
            qs = NotificationWorkflow.objects.select_related('event', 'template').prefetch_related('conditions', 'recipients__user')
            if wf_id not in (None, ''):
                workflow = qs.get(pk=wf_id)
                return _json_response(NotificationWorkflowSerializer(workflow).data, status.HTTP_200_OK)
            return _json_response(NotificationWorkflowSerializer(qs.order_by('-id'), many=True).data, status.HTTP_200_OK)
        except NotificationWorkflow.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def post(self, request, *args, **kwargs):
        try:
            result, errors = self._save_bundle(request.data or {}, workflow=None, partial=False)
            if errors:
                return _json_response(errors, status.HTTP_400_BAD_REQUEST)
            return _json_response(result, status.HTTP_200_OK)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            wf_id = data.get('id') or request.query_params.get('id')
            workflow = NotificationWorkflow.objects.get(pk=wf_id)
            result, errors = self._save_bundle(data, workflow=workflow, partial=False)
            if errors:
                return _json_response(errors, status.HTTP_400_BAD_REQUEST)
            return _json_response(result, status.HTTP_200_OK)
        except NotificationWorkflow.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            wf_id = data.get('id') or request.query_params.get('id')
            workflow = NotificationWorkflow.objects.get(pk=wf_id)
            result, errors = self._save_bundle(data, workflow=workflow, partial=True)
            if errors:
                return _json_response(errors, status.HTTP_400_BAD_REQUEST)
            return _json_response(result, status.HTTP_200_OK)
        except NotificationWorkflow.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            wf_id = request.query_params.get('id') or (request.data or {}).get('id')
            workflow = NotificationWorkflow.objects.get(pk=wf_id)
            workflow.is_active = False
            workflow.save(update_fields=['is_active', 'updated_at'])
            return _json_response(NotificationWorkflowSerializer(workflow).data, status.HTTP_200_OK)
        except NotificationWorkflow.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


# ==============================================================================
# 7. SLABusinessHours APIs (SLA Configuration -> Business Hours Tab)
# ==============================================================================

class SLABusinessHoursCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            serialize = SLABusinessHoursSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(SLABusinessHours.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'SLABusinessHours_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            return _json_response(SLABusinessHoursSerializer(module).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLABusinessHours.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = SLABusinessHours.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = SLABusinessHoursSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLABusinessHours.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = SLABusinessHours.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = SLABusinessHoursSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLABusinessHours.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = SLABusinessHours.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = SLABusinessHoursSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLABusinessHours.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLABusinessHoursListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLABusinessHours.objects.all()
    serializer_class = SLABusinessHoursSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(SLABusinessHours.objects.filter(Q(Is_Deleted=False)), self.request).order_by('-id')


class SLABusinessHoursSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLABusinessHours.objects.all()
    serializer_class = SLABusinessHoursSerializer

    def get_queryset(self):
        term = self.request.GET.get('search', '')
        qs = SLABusinessHours.objects.filter(
            (
                Q(SLABusinessHours_Id__icontains=term)
                | Q(Schedule_Name__icontains=term)
                | Q(Timezone__icontains=term)
                | Q(Status__icontains=term)
            )
            & Q(Is_Deleted=False)
        )
        return _scope_queryset_by_org(qs, self.request).order_by('-id')


class SLABusinessHourslistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(SLABusinessHours.objects.filter(Is_Deleted=False), request).order_by('-id')
        return _json_response(SLABusinessHoursSerializer(qs, many=True).data, status.HTTP_200_OK)


class SLABusinessHoursFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLABusinessHours.objects.all()
    serializer_class = SLABusinessHoursSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            filter_data = {'Is_Deleted': False}
            if data.get('Schedule_Name'):
                filter_data['Schedule_Name__icontains'] = data.get('Schedule_Name')
            if data.get('Timezone'):
                filter_data['Timezone__icontains'] = data.get('Timezone')
            if data.get('Status'):
                filter_data['Status__icontains'] = data.get('Status')
            if data.get('Is_Default') is not None:
                filter_data['Is_Default'] = data.get('Is_Default')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(SLABusinessHours.objects.all(), request)
            return _phase2_requestget(qs, SLABusinessHoursSerializer, filter_data, data.get('page', 1))
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLABusinessHoursExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(SLABusinessHours.objects.filter(Is_Deleted=False), request).order_by('-id')
        if params.get('Status'):
            qs = qs.filter(Status__icontains=str(params.get('Status')).strip())
        if params.get('search'):
            term = str(params.get('search')).strip()
            qs = qs.filter(Q(SLABusinessHours_Id__icontains=term) | Q(Schedule_Name__icontains=term))
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="sla_business_hours_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Schedule ID', 'Schedule Name', 'Timezone', '24x7 Critical', 'Default', 'Status'])
        for obj in qs:
            writer.writerow([
                obj.SLABusinessHours_Id or '',
                obj.Schedule_Name or '',
                obj.Timezone or '',
                str(bool(obj.Is_24x7_Critical)),
                str(bool(obj.Is_Default)),
                obj.Status or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


# ==============================================================================
# 8. SLAHoliday APIs (SLA Configuration -> Holidays Tab)
# ==============================================================================

class SLAHolidayCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            serialize = SLAHolidaySerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(SLAHoliday.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'SLAHoliday_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            return _json_response(SLAHolidaySerializer(module).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAHoliday.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = SLAHoliday.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = SLAHolidaySerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAHoliday.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = SLAHoliday.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = SLAHolidaySerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAHoliday.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = SLAHoliday.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = SLAHolidaySerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAHoliday.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLAHolidayListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLAHoliday.objects.all()
    serializer_class = SLAHolidaySerializer

    def get_queryset(self):
        return _scope_queryset_by_org(SLAHoliday.objects.filter(Q(Is_Deleted=False)), self.request).order_by('Holiday_Date', '-id')


class SLAHolidaySearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLAHoliday.objects.all()
    serializer_class = SLAHolidaySerializer

    def get_queryset(self):
        term = self.request.GET.get('search', '')
        qs = SLAHoliday.objects.filter(
            (
                Q(SLAHoliday_Id__icontains=term)
                | Q(Holiday_Name__icontains=term)
                | Q(Region__icontains=term)
            )
            & Q(Is_Deleted=False)
        )
        return _scope_queryset_by_org(qs, self.request).order_by('Holiday_Date', '-id')


class SLAHolidaylistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(SLAHoliday.objects.filter(Is_Deleted=False), request).order_by('Holiday_Date', '-id')
        return _json_response(SLAHolidaySerializer(qs, many=True).data, status.HTTP_200_OK)


class SLAHolidayFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLAHoliday.objects.all()
    serializer_class = SLAHolidaySerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            filter_data = {'Is_Deleted': False}
            if data.get('Holiday_Name'):
                filter_data['Holiday_Name__icontains'] = data.get('Holiday_Name')
            if data.get('Region'):
                filter_data['Region__icontains'] = data.get('Region')
            if data.get('Business_Hours_Id'):
                filter_data['Business_Hours_Id'] = data.get('Business_Hours_Id')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Holiday_Date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(SLAHoliday.objects.all(), request)
            return _phase2_requestget(qs, SLAHolidaySerializer, filter_data, data.get('page', 1))
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLAHolidayExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(SLAHoliday.objects.filter(Is_Deleted=False), request).order_by('Holiday_Date', '-id')
        if params.get('Region'):
            qs = qs.filter(Region__icontains=str(params.get('Region')).strip())
        if params.get('search'):
            term = str(params.get('search')).strip()
            qs = qs.filter(Q(SLAHoliday_Id__icontains=term) | Q(Holiday_Name__icontains=term) | Q(Region__icontains=term))
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="sla_holidays_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Holiday ID', 'Holiday Name', 'Holiday Date', 'Region', 'Recurring', 'Active'])
        for obj in qs:
            writer.writerow([
                obj.SLAHoliday_Id or '',
                obj.Holiday_Name or '',
                obj.Holiday_Date.isoformat() if obj.Holiday_Date else '',
                obj.Region or '',
                str(bool(obj.Is_Recurring)),
                str(bool(obj.Is_Active)),
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


# ==============================================================================
# 9. SLARule APIs (SLA Configuration -> SLA Rules Tab)
# ==============================================================================

class SLARuleCRUD(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            payload = _prepare_write_payload(request, request.data, include_created_by=True, include_org=True)
            _resolve_requested_org_id(request, payload)
            serialize = SLARuleSerializer(data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            qs = _scope_queryset_by_org(SLARule.objects.filter(Is_Deleted=False), request)
            module = _resolve_record_by_params(qs, request.query_params, 'SLARule_Id')
            _check_org_object_access(request, module.Organization_Id_id)
            return _json_response(SLARuleSerializer(module).data, status.HTTP_200_OK)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLARule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            module = SLARule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = SLARuleSerializer(instance=module, data=payload)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLARule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            module = SLARule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            payload = _prepare_write_payload(request, data, include_created_by=False, include_org=False)
            payload['Updated_Date'] = timezone.now()
            serialize = SLARuleSerializer(instance=module, data=payload, partial=True)
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLARule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = SLARule.objects.get(id=data['id'], Is_Deleted=False)
            _check_org_object_access(request, module.Organization_Id_id)
            serialize = SLARuleSerializer(
                module,
                {'Is_Deleted': True, 'Is_Active': False, 'Updated_Date': timezone.now()},
                partial=True,
            )
            if serialize.is_valid():
                serialize.save()
                return _json_response(serialize.data, status.HTTP_200_OK)
            return _json_response(serialize.errors, status.HTTP_400_BAD_REQUEST)
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLARule.DoesNotExist:
            return Response({'detail': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLARuleListwithPagination(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLARule.objects.all()
    serializer_class = SLARuleSerializer

    def get_queryset(self):
        return _scope_queryset_by_org(SLARule.objects.filter(Q(Is_Deleted=False)), self.request).order_by('Execution_Order', '-id')


class SLARuleSearch(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLARule.objects.all()
    serializer_class = SLARuleSerializer

    def get_queryset(self):
        term = self.request.GET.get('search', '')
        qs = SLARule.objects.filter(
            (
                Q(SLARule_Id__icontains=term)
                | Q(Rule_Name__icontains=term)
                | Q(Rule_Code__icontains=term)
                | Q(Module__icontains=term)
                | Q(Applies_To__icontains=term)
                | Q(Priority__icontains=term)
                | Q(Status__icontains=term)
            )
            & Q(Is_Deleted=False)
        )
        return _scope_queryset_by_org(qs, self.request).order_by('Execution_Order', '-id')


class SLARulelistwithoutpaginaton(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def get(self, request, *args, **kwargs):
        qs = _scope_queryset_by_org(SLARule.objects.filter(Is_Deleted=False), request).order_by('Execution_Order', '-id')
        return _json_response(SLARuleSerializer(qs, many=True).data, status.HTTP_200_OK)


class SLARuleFilter(ListAPIView):
    permission_classes = [IsWorkflowAdminPermission]
    queryset = SLARule.objects.all()
    serializer_class = SLARuleSerializer

    def post(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            filter_data = {'Is_Deleted': False}
            if data.get('Rule_Name'):
                filter_data['Rule_Name__icontains'] = data.get('Rule_Name')
            if data.get('Module'):
                filter_data['Module__icontains'] = data.get('Module')
            if data.get('Applies_To'):
                filter_data['Applies_To__icontains'] = data.get('Applies_To')
            if data.get('Priority'):
                filter_data['Priority'] = data.get('Priority')
            if data.get('SLAPolicy_Id'):
                filter_data['SLAPolicy_Id'] = data.get('SLAPolicy_Id')
            if data.get('Status'):
                filter_data['Status__icontains'] = data.get('Status')
            if data.get('Organization_Id'):
                filter_data['Organization_Id'] = data.get('Organization_Id')
            if data.get('fromdate') and data.get('todate'):
                filter_data['Created_Date__date__range'] = [data.get('fromdate'), data.get('todate')]
            qs = _scope_queryset_by_org(SLARule.objects.all(), request)
            return _phase2_requestget(qs, SLARuleSerializer, filter_data, data.get('page', 1))
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


class SLARuleExportAPI(APIView):
    permission_classes = [IsWorkflowAdminPermission]

    def _export_csv(self, request, params):
        qs = _scope_queryset_by_org(
            SLARule.objects.select_related('SLAPolicy_Id').filter(Is_Deleted=False),
            request,
        ).order_by('Execution_Order', '-id')
        if params.get('Priority'):
            qs = qs.filter(Priority=params.get('Priority'))
        if params.get('Status'):
            qs = qs.filter(Status__icontains=str(params.get('Status')).strip())
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="sla_rules_export.csv"'
        writer = csv.writer(response)
        writer.writerow(['Rule ID', 'Rule Name', 'Policy', 'Applies To', 'Priority', 'Order', 'Status'])
        for obj in qs:
            writer.writerow([
                obj.SLARule_Id or '',
                obj.Rule_Name or '',
                obj.SLAPolicy_Id.Policy_Name if obj.SLAPolicy_Id else '',
                obj.Applies_To or '',
                obj.Priority or '',
                obj.Execution_Order,
                obj.Status or '',
            ])
        return response

    def get(self, request, *args, **kwargs):
        return self._export_csv(request, request.query_params)

    def post(self, request, *args, **kwargs):
        return self._export_csv(request, request.data or {})


class SLARuleEvaluate(APIView):
    """Resolves the highest-priority active SLARule (and linked SLAPolicy + Business Hours) for a ticket context."""

    permission_classes = [IsWorkflowAdminPermission]

    def post(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            qs = _scope_queryset_by_org(
                SLARule.objects.select_related('SLAPolicy_Id', 'Business_Hours_Id').filter(
                    Is_Deleted=False,
                    Is_Active=True,
                    Status='Active',
                ),
                request,
            ).order_by('Execution_Order', 'id')

            module = (data.get('Module') or '').strip()
            applies_to = (data.get('Applies_To') or '').strip()
            category = (data.get('Ticket_Category') or '').strip()
            priority = (data.get('Priority') or '').strip()
            context_data = data.get('context') if isinstance(data.get('context'), dict) else {}

            matched = None
            for rule in qs:
                if module and rule.Module and rule.Module.lower() != module.lower():
                    continue
                if applies_to and rule.Applies_To and rule.Applies_To.lower() not in ('all products', applies_to.lower()):
                    continue
                if category and rule.Ticket_Category and rule.Ticket_Category.lower() not in ('all categories', category.lower()):
                    continue
                if priority and rule.Priority and rule.Priority != 'All' and rule.Priority.lower() != priority.lower():
                    continue
                if rule.Conditions and not evaluate_conditions(rule.Conditions, context_data):
                    continue
                matched = rule
                break

            if not matched:
                return _json_response({'matched': False, 'rule': None, 'policy': None}, status.HTTP_200_OK)

            return _json_response(
                {
                    'matched': True,
                    'rule': SLARuleSerializer(matched).data,
                    'policy': SLAPolicySerializer(matched.SLAPolicy_Id).data if matched.SLAPolicy_Id else None,
                    'business_hours': SLABusinessHoursSerializer(matched.Business_Hours_Id).data if matched.Business_Hours_Id else None,
                },
                status.HTTP_200_OK,
            )
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)


# ==============================================================================
# 10. SLAPriorityMatrix API (SLA Configuration -> Escalation Matrix Tab)
# ==============================================================================

class SLAPriorityMatrixAPI(APIView):
    """Returns and updates the Priority-wise SLA & Escalation Matrix (Critical / High / Medium / Low)."""

    permission_classes = [IsWorkflowAdminPermission]
    PRIORITY_ORDER = ['Critical', 'High', 'Medium', 'Low']

    def get(self, request, *args, **kwargs):
        try:
            policies_qs = _scope_queryset_by_org(
                SLAPolicy.objects.filter(Is_Deleted=False, Is_Active=True),
                request,
            ).prefetch_related('escalation_levels').order_by('-id')

            by_priority = {}
            for policy in policies_qs:
                prio = policy.Priority or 'Medium'
                if prio not in by_priority:
                    by_priority[prio] = policy

            matrix = []
            for prio in self.PRIORITY_ORDER:
                policy = by_priority.get(prio)
                if not policy:
                    continue
                levels = [
                    lvl for lvl in policy.escalation_levels.all()
                    if not lvl.Is_Deleted and lvl.Is_Active
                ]
                levels.sort(key=lambda x: (x.Level_No, x.id))
                matrix.append({
                    'priority': prio,
                    'SLAPolicy_Id': policy.id,
                    'SLAPolicy_Code': policy.SLAPolicy_Id,
                    'Policy_Name': policy.Policy_Name,
                    'Response_Time': policy.Response_Time,
                    'Response_Unit': policy.Response_Unit,
                    'Resolution_Time': policy.Resolution_Time,
                    'Resolution_Unit': policy.Resolution_Unit,
                    'escalation_levels': SLAEscalationLevelSerializer(levels, many=True).data,
                })

            return _json_response({'matrix': matrix}, status.HTTP_200_OK)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)

    def post(self, request, *args, **kwargs):
        try:
            data = request.data or {}
            policy_pk = data.get('SLAPolicy_Id')
            if not policy_pk:
                return _json_response({'Error': 'SLAPolicy_Id is required.'}, status.HTTP_400_BAD_REQUEST)
            policy = SLAPolicy.objects.get(pk=policy_pk, Is_Deleted=False)
            _check_org_object_access(request, policy.Organization_Id_id)

            with transaction.atomic():
                for field in ('Response_Time', 'Response_Unit', 'Resolution_Time', 'Resolution_Unit', 'Auto_Escalate_On_Breach'):
                    if field in data:
                        setattr(policy, field, data[field])
                policy.Updated_Date = timezone.now()
                policy.save()

                levels_data = data.get('escalation_levels')
                if isinstance(levels_data, list):
                    for idx, lvl_item in enumerate(levels_data, start=1):
                        lvl_id = lvl_item.get('id')
                        lvl_payload = dict(lvl_item)
                        lvl_payload['SLAPolicy_Id'] = policy.pk
                        lvl_payload.setdefault('Level_No', idx)
                        lvl_payload.setdefault('Level_Code', f"L{lvl_payload['Level_No']}")
                        lvl_payload['Organization_Id'] = policy.Organization_Id_id
                        if lvl_id:
                            lvl_obj = SLAEscalationLevel.objects.get(pk=lvl_id, SLAPolicy_Id=policy, Is_Deleted=False)
                            ser = SLAEscalationLevelSerializer(lvl_obj, data=lvl_payload, partial=True)
                        else:
                            ser = SLAEscalationLevelSerializer(data=lvl_payload)
                        if not ser.is_valid():
                            return _json_response(ser.errors, status.HTTP_400_BAD_REQUEST)
                        ser.save()

            levels = SLAEscalationLevel.objects.filter(SLAPolicy_Id=policy, Is_Deleted=False, Is_Active=True).order_by('Level_No', 'id')
            return _json_response(
                {
                    'priority': policy.Priority,
                    'SLAPolicy_Id': policy.id,
                    'Policy_Name': policy.Policy_Name,
                    'Response_Time': policy.Response_Time,
                    'Response_Unit': policy.Response_Unit,
                    'Resolution_Time': policy.Resolution_Time,
                    'Resolution_Unit': policy.Resolution_Unit,
                    'escalation_levels': SLAEscalationLevelSerializer(levels, many=True).data,
                },
                status.HTTP_200_OK,
            )
        except PermissionDenied as e:
            return _json_response({'Error': str(e)}, status.HTTP_403_FORBIDDEN)
        except SLAPolicy.DoesNotExist:
            return Response({'detail': 'SLAPolicy not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return _json_response({'Error': str(e)}, status.HTTP_400_BAD_REQUEST)
