import csv
import json
from datetime import date

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import ListAPIView
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from CRM.pagination import FlexiblePageNumberPagination
from CRM.settings import REST_FRAMEWORK
from CRMUserAdmin.models import Userorganizationmaster
from sa_notifications.models import (
    ApprovalLevel,
    ApprovalRule,
    WorkflowApprovalAction,
    WorkflowInstance,
    WorkflowInstanceStage,
    WorkflowStage,
    WorkflowTemplate,
)
from sa_notifications.workflow_engine import (
    _authorize_stage_actor,
    activate_approval_rule,
    activate_workflow_template,
    approve_workflow_stage,
    duplicate_workflow_template,
    ensure_template_mutable,
    is_superadmin_user,
    is_user_in_organization,
    reassign_or_delegate_stage,
    reject_workflow_stage,
    request_changes_workflow_stage,
    start_workflow_instance,
    transition_workflow_instance,
    validate_approval_level_config,
    validate_conditions_payload,
)
from sa_notifications.workflow_serializers import (
    ApprovalLevelSerializer,
    ApprovalRuleSerializer,
    WorkflowApprovalActionSerializer,
    WorkflowInstanceSerializer,
    WorkflowInstanceStageSerializer,
    WorkflowStageSerializer,
    WorkflowTemplateSerializer,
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
