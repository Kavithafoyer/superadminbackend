import re
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone

from sa_notifications.models import (
    ApprovalLevel,
    ApprovalRule,
    AssignmentRule,
    AutoTaskRule,
    SLAEscalationLevel,
    SLAPolicy,
    TaskDefault,
    WorkflowApprovalAction,
    WorkflowDefault,
    WorkflowInstance,
    WorkflowInstanceStage,
    WorkflowStage,
    WorkflowTemplate,
)

User = get_user_model()

SAFE_FIELD_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_.]{0,63}$')

ALLOWED_CONDITION_OPERATORS = {
    'equals': 'eq',
    '=': 'eq',
    '==': 'eq',
    'eq': 'eq',
    'not equals': 'ne',
    '!=': 'ne',
    'ne': 'ne',
    'greater than': 'gt',
    '>': 'gt',
    'gt': 'gt',
    'greater than or equal': 'gte',
    '>=': 'gte',
    'gte': 'gte',
    'less than': 'lt',
    '<': 'lt',
    'lt': 'lt',
    'less than or equal': 'lte',
    '<=': 'lte',
    'lte': 'lte',
    'contains': 'contains',
    'not contains': 'not_contains',
    'not_contains': 'not_contains',
    'in': 'in',
    'not in': 'not_in',
    'not_in': 'not_in',
}

# Explicit allowlist of existing domain models that can be validated as Source_Record_Id targets.
APPROVED_SOURCE_REGISTRY = {
    'PurchaseActivation': ('CRMSuperAdmin', 'PurchaseActivation', ('id', 'Purchase_Id', 'Purchase_Code')),
    'PurchaseInvoice': ('CRMSuperAdmin', 'PurchaseInvoice', ('id', 'Invoice_No', 'Invoice_Code')),
    'Invoice': ('CRMSuperAdmin', 'Invoice', ('id', 'Invoice_Id', 'Invoice_Code')),
    'Deal': ('CRMSuperAdmin', 'Deal', ('id', 'Deal_Id')),
    'Leads': ('CRMSuperAdmin', 'Leads', ('id', 'LeadId')),
    'Account': ('CRMSuperAdmin', 'Account', ('id', 'Account_Id')),
    'Subscriptions': ('CRMSuperAdmin', 'Subscriptions', ('id', 'Subscription_Id')),
    'TicketManagement': ('CRMSuperAdmin', 'TicketManagement', ('id', 'Ticket_Id')),
    'Project': ('CRMSuperAdmin', 'Project', ('id', 'Project_Id')),
    'PartnerApplication': ('partner', 'PartnerApplication', ('id',)),
    'TenantApplication': ('tenant_management', 'TenantApplication', ('id',)),
}


def _to_decimal(val):
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float, Decimal)):
        return Decimal(str(val))
    try:
        return Decimal(str(val).strip())
    except (InvalidOperation, ValueError, TypeError):
        return None


def _resolve_context_field(context_data, field_name):
    if not isinstance(context_data, dict) or not field_name:
        return None
    if field_name in context_data:
        return context_data[field_name]
    current = context_data
    for part in str(field_name).split('.'):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def _extract_condition_rules(conditions):
    """Normalize supported condition JSON payloads into (default_logical_op, list_of_rule_dicts)."""
    if conditions in (None, [], {}):
        return 'AND', []
    if isinstance(conditions, list):
        return 'AND', conditions
    if isinstance(conditions, dict):
        if 'rules' in conditions or 'conditions' in conditions:
            rules = conditions.get('rules') if 'rules' in conditions else conditions.get('conditions')
            if not isinstance(rules, list):
                raise ValueError('Condition rules must be a list.')
            logical = str(conditions.get('logical_operator') or conditions.get('operator') or 'AND').strip().upper()
            if logical not in ('AND', 'OR'):
                raise ValueError('Logical operator must be AND or OR.')
            return logical, rules
        if 'field' in conditions or 'Field' in conditions:
            return 'AND', [conditions]
    raise ValueError('Conditions must be a list of condition objects or a rule group object.')


def validate_conditions_payload(conditions):
    """Validate structured condition JSON without allowing arbitrary expressions."""
    if conditions in (None, [], {}):
        return conditions
    _, rules = _extract_condition_rules(conditions)
    for idx, rule in enumerate(rules):
        if not isinstance(rule, dict):
            raise ValueError(f'Condition #{idx + 1} must be a JSON object.')
        field_name = str(rule.get('field') or rule.get('Field') or '').strip()
        if not field_name or '__' in field_name or not SAFE_FIELD_RE.match(field_name):
            raise ValueError(f'Condition #{idx + 1} has an invalid field name "{field_name}".')
        raw_op = str(rule.get('operator') or rule.get('Operator') or '').strip().lower()
        if raw_op not in ALLOWED_CONDITION_OPERATORS:
            raise ValueError(f'Condition #{idx + 1} uses unsupported operator "{raw_op}".')
        if 'value' not in rule and 'Value' not in rule:
            raise ValueError(f'Condition #{idx + 1} requires a value.')
        logical = str(rule.get('logical_operator') or 'AND').strip().upper()
        if logical not in ('AND', 'OR'):
            raise ValueError(f'Condition #{idx + 1} logical_operator must be AND or OR.')
    return conditions


def _eval_single_rule(rule, context_data):
    field_name = str(rule.get('field') or rule.get('Field') or '').strip()
    op_key = str(rule.get('operator') or rule.get('Operator') or '').strip().lower()
    op = ALLOWED_CONDITION_OPERATORS.get(op_key)
    expected = rule.get('value') if 'value' in rule else rule.get('Value')
    actual = _resolve_context_field(context_data, field_name)

    if op in ('in', 'not_in'):
        seq = expected if isinstance(expected, (list, tuple, set)) else [s.strip() for s in str(expected or '').split(',')]
        norm_seq = {str(x).strip().lower() for x in seq}
        matched = str(actual).strip().lower() in norm_seq if actual is not None else False
        return matched if op == 'in' else not matched

    if op in ('contains', 'not_contains'):
        if actual is None:
            return op == 'not_contains'
        matched = str(expected or '').strip().lower() in str(actual).lower()
        return matched if op == 'contains' else not matched

    num_a = _to_decimal(actual)
    num_e = _to_decimal(expected)
    if num_a is not None and num_e is not None:
        if op == 'eq':
            return num_a == num_e
        if op == 'ne':
            return num_a != num_e
        if op == 'gt':
            return num_a > num_e
        if op == 'gte':
            return num_a >= num_e
        if op == 'lt':
            return num_a < num_e
        if op == 'lte':
            return num_a <= num_e

    str_a = '' if actual is None else str(actual).strip().lower()
    str_e = '' if expected is None else str(expected).strip().lower()
    if op == 'eq':
        return str_a == str_e
    if op == 'ne':
        return str_a != str_e
    if op == 'gt':
        return str_a > str_e
    if op == 'gte':
        return str_a >= str_e
    if op == 'lt':
        return str_a < str_e
    if op == 'lte':
        return str_a <= str_e
    return False


def evaluate_conditions_payload(conditions, context_data):
    """Safely evaluate validated JSON conditions against context_data."""
    if conditions in (None, [], {}):
        return True
    default_logical, rules = _extract_condition_rules(conditions)
    if not rules:
        return True
    result = _eval_single_rule(rules[0], context_data)
    for rule in rules[1:]:
        matched = _eval_single_rule(rule, context_data)
        logical = str(rule.get('logical_operator') or default_logical or 'AND').strip().upper()
        result = (result or matched) if logical == 'OR' else (result and matched)
    return bool(result)


def validate_source_transaction(source_module, source_record_id, organization_id=None, source_model_key=None):
    """Validate source module & record identifier against the approved source registry."""
    valid_modules = {choice[0] for choice in WorkflowInstance.SOURCE_MODULE_CHOICES}
    if source_module not in valid_modules:
        raise ValueError(f'Invalid Source_Module "{source_module}".')
    if not str(source_record_id or '').strip():
        raise ValueError('Source_Record_Id is required.')

    if not source_model_key:
        return None

    if source_model_key not in APPROVED_SOURCE_REGISTRY:
        raise ValueError(f'Source_Model "{source_model_key}" is not in the approved source registry.')

    app_label, model_name, id_fields = APPROVED_SOURCE_REGISTRY[source_model_key]
    model_cls = apps.get_model(app_label, model_name)
    raw_ref = str(source_record_id).strip()
    query = Q()
    for fld in id_fields:
        if fld == 'id':
            if raw_ref.isdigit():
                query |= Q(id=int(raw_ref))
        else:
            query |= Q(**{fld: raw_ref})
    qs = model_cls.objects.filter(query)
    if any(f.name == 'Is_Deleted' for f in model_cls._meta.fields):
        qs = qs.filter(Is_Deleted=False)
    obj = qs.first()
    if obj is None:
        raise ValueError(f'Source record "{raw_ref}" was not found in {source_model_key}.')
    if organization_id is not None and hasattr(obj, 'Organization_Id_id') and obj.Organization_Id_id is not None:
        if int(obj.Organization_Id_id) != int(organization_id):
            raise PermissionError('Source transaction belongs to a different organization.')
    return obj


def is_superadmin_user(user):
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    user_type = str(getattr(user, 'UserType', '') or '').strip().lower()
    return bool(getattr(user, 'is_superuser', False) or getattr(user, 'is_staff', False) or user_type == 'superadmin')


def user_matches_role(user, role_name):
    """Check whether user holds role_name via UserRoleMapping/RoleMaster, User.Roll_Name, or UserType."""
    if not user or not role_name:
        return False
    target = str(role_name).strip().lower()
    if not target:
        return False
    if str(getattr(user, 'Roll_Name', '') or '').strip().lower() == target:
        return True
    if str(getattr(user, 'UserType', '') or '').strip().lower() == target:
        return True
    UserRoleMapping = apps.get_model('authapp', 'UserRoleMapping')
    return UserRoleMapping.objects.filter(
        User_Id=user,
        Is_Active=True,
        Role_Id__Is_Active=True,
        Role_Id__Is_Deleted=False,
    ).filter(
        Q(Role_Id__Role_Name__iexact=target) | Q(Role_Id__Role_Id__iexact=target)
    ).exists()


def is_user_in_organization(user, organization_id):
    if is_superadmin_user(user) or organization_id is None:
        return True
    user_org_id = getattr(user, 'Organization_Id', None)
    return user_org_id is None or int(user_org_id) == int(organization_id)


def ensure_template_mutable(template):
    """Prevent structural edits to an Active template that has running workflow instances."""
    if template.Status == 'Active':
        has_running = WorkflowInstance.objects.filter(
            WorkflowTemplate_Id=template,
            Is_Deleted=False,
            Workflow_Status__in=('Pending', 'In Progress', 'On Hold'),
        ).exists()
        if has_running:
            raise ValueError(
                'Active template has running workflow instances and cannot be modified directly. '
                'Duplicate the template to create a new version instead.'
            )


def activate_workflow_template(template, actor=None):
    if template.Is_Deleted:
        raise ValueError('Deleted templates cannot be activated.')
    if template.Effective_To and template.Effective_From and template.Effective_To < template.Effective_From:
        raise ValueError('Effective_To cannot be earlier than Effective_From.')

    stages = list(template.stages.filter(Is_Deleted=False, Is_Active=True).order_by('Sequence_No', 'id'))
    if not stages:
        raise ValueError('Workflow template must have stages configured before activation.')
    if not any(s.Stage_Type == 'Start' for s in stages):
        raise ValueError('Workflow template must contain at least one active Start stage before activation.')
    if not any(s.Stage_Type == 'End' for s in stages):
        raise ValueError('Workflow template must contain at least one active End stage before activation.')

    seq_nos = [s.Sequence_No for s in stages]
    if len(seq_nos) != len(set(seq_nos)):
        raise ValueError('Stage sequence numbers must be unique within a workflow template.')

    template.Status = 'Active'
    template.Is_Active = True
    template.Updated_By = actor or template.Updated_By
    template.Updated_Date = timezone.now()
    template.save(update_fields=['Status', 'Is_Active', 'Updated_By', 'Updated_Date'])
    return template


@transaction.atomic
def duplicate_workflow_template(template, actor=None, template_name=None, template_code=None):
    target_code = (template_code or template.Template_Code).strip()
    max_version = (
        WorkflowTemplate.objects.filter(
            Organization_Id=template.Organization_Id,
            Template_Code=target_code,
            Is_Deleted=False,
        ).aggregate(max_v=Max('Version'))['max_v']
        or 0
    )
    cloned = WorkflowTemplate.objects.create(
        Organization_Id=template.Organization_Id,
        Template_Name=template_name or f"{template.Template_Name} (v{max_version + 1})",
        Template_Code=target_code,
        Business_Process=template.Business_Process,
        Workflow_Type=template.Workflow_Type,
        Applies_To=list(template.Applies_To or []),
        Description=template.Description,
        Is_Reusable=template.Is_Reusable,
        Version=max_version + 1,
        Effective_From=template.Effective_From,
        Effective_To=template.Effective_To,
        Tags=list(template.Tags or []),
        Status='Draft',
        Is_Active=True,
        Created_By=actor or template.Created_By,
        Updated_By=actor or template.Updated_By,
    )
    for stage in template.stages.filter(Is_Deleted=False).order_by('Sequence_No', 'id'):
        WorkflowStage.objects.create(
            WorkflowTemplate_Id=cloned,
            Stage_Name=stage.Stage_Name,
            Stage_Code=stage.Stage_Code,
            Sequence_No=stage.Sequence_No,
            Stage_Type=stage.Stage_Type,
            Description=stage.Description,
            Assigned_Role=stage.Assigned_Role,
            Assigned_User=stage.Assigned_User,
            Is_Approval_Required=stage.Is_Approval_Required,
            Is_Mandatory=stage.Is_Mandatory,
            Can_Reject=stage.Can_Reject,
            Can_Skip=stage.Can_Skip,
            Conditions=dict(stage.Conditions or {}),
            Stage_Settings=dict(stage.Stage_Settings or {}),
            SLA_Duration=stage.SLA_Duration,
            SLA_Unit=stage.SLA_Unit,
            Is_Active=stage.Is_Active,
            Created_By=actor or stage.Created_By,
            Updated_By=actor or stage.Updated_By,
        )
    return cloned


def validate_approval_level_config(level_data, approval_type='Sequential'):
    approver_type = level_data.get('Approver_Type')
    approver_user = level_data.get('Approver_User')
    approver_role = (level_data.get('Approver_Role') or '').strip()
    if approver_type == 'Specific User' and not approver_user:
        raise ValueError('Approver_User is required when Approver_Type is "Specific User".')
    if approver_type == 'Role Based' and not approver_role:
        raise ValueError('Approver_Role is required when Approver_Type is "Role Based".')
    cond = level_data.get('Approval_Condition')
    if cond:
        validate_conditions_payload(cond)
    elif approval_type == 'Conditional' and not cond:
        # Allowed if rule-level Conditions are defined; validated at rule activation.
        pass


def activate_approval_rule(rule, actor=None):
    if rule.Is_Deleted:
        raise ValueError('Deleted approval rules cannot be activated.')
    if rule.Effective_To and rule.Effective_From and rule.Effective_To < rule.Effective_From:
        raise ValueError('Effective_To cannot be earlier than Effective_From.')
    validate_conditions_payload(rule.Conditions)

    levels = list(rule.levels.filter(Is_Deleted=False, Is_Active=True).order_by('Level_No', 'id'))
    if not levels:
        raise ValueError('Approval rule must contain at least one active approval level before activation.')

    level_nos = [lvl.Level_No for lvl in levels]
    if len(level_nos) != len(set(level_nos)):
        raise ValueError('Level numbers must be unique within an approval rule.')

    for lvl in levels:
        validate_approval_level_config(
            {
                'Approver_Type': lvl.Approver_Type,
                'Approver_User': lvl.Approver_User,
                'Approver_Role': lvl.Approver_Role,
                'Approval_Condition': lvl.Approval_Condition,
            },
            approval_type=rule.Approval_Type,
        )
    if rule.Approval_Type == 'Conditional' and not rule.Conditions and not any(lvl.Approval_Condition for lvl in levels):
        raise ValueError('Conditional approval rule requires Conditions on the rule or its approval levels.')

    rule.Status = 'Active'
    rule.Is_Active = True
    rule.Updated_By = actor or rule.Updated_By
    rule.Updated_Date = timezone.now()
    rule.save(update_fields=['Status', 'Is_Active', 'Updated_By', 'Updated_Date'])
    return rule


def _find_matching_approval_rule(organization_id, source_module, transaction_type, context_data, explicit_rule=None):
    today = timezone.localdate()
    if explicit_rule is not None:
        if explicit_rule.Is_Deleted or not explicit_rule.Is_Active or explicit_rule.Status != 'Active':
            raise ValueError('Selected ApprovalRule must be active and not deleted.')
        if organization_id is not None and explicit_rule.Organization_Id_id not in (None, int(organization_id)):
            raise PermissionError('Selected ApprovalRule belongs to a different organization.')
        if explicit_rule.Effective_From and today < explicit_rule.Effective_From:
            raise ValueError('Selected ApprovalRule is not yet effective.')
        if explicit_rule.Effective_To and today > explicit_rule.Effective_To:
            raise ValueError('Selected ApprovalRule has expired.')
        return explicit_rule

    qs = ApprovalRule.objects.filter(
        Is_Deleted=False,
        Is_Active=True,
        Status='Active',
        Applicable_Module=source_module,
    ).filter(
        Q(Effective_From__isnull=True) | Q(Effective_From__lte=today)
    ).filter(
        Q(Effective_To__isnull=True) | Q(Effective_To__gte=today)
    )
    if organization_id is not None:
        qs = qs.filter(Q(Organization_Id_id=organization_id) | Q(Organization_Id__isnull=True))
    if transaction_type:
        qs = qs.filter(Q(Transaction_Type__iexact=transaction_type) | Q(Transaction_Type=''))

    for rule in qs.order_by('Priority', 'id'):
        if evaluate_conditions_payload(rule.Conditions, context_data):
            return rule
    return None


def _build_level_snapshots(rule, context_data):
    if rule is None:
        return []
    levels = list(rule.levels.filter(Is_Deleted=False, Is_Active=True).order_by('Level_No', 'id'))
    snapshots = []
    for lvl in levels:
        if lvl.Approval_Condition and not evaluate_conditions_payload(lvl.Approval_Condition, context_data):
            continue
        snapshots.append({
            'level_id': lvl.id,
            'level_code': lvl.ApprovalLevel_Id,
            'level_no': lvl.Level_No,
            'level_name': lvl.Level_Name,
            'approver_type': lvl.Approver_Type,
            'approver_user_id': lvl.Approver_User_id,
            'approver_role': lvl.Approver_Role or '',
            'is_mandatory': lvl.Is_Mandatory,
            'can_delegate': lvl.Can_Delegate,
            'can_reject': lvl.Can_Reject,
            'can_request_changes': lvl.Can_Request_Changes,
            'status': 'Pending',
            'acted_by_id': None,
        })
    return snapshots


def _resolve_stage_assignment(stage, level_snapshots, context_data):
    """Return (assigned_user_id, assigned_role) for stage execution."""
    if level_snapshots:
        first_pending = next((lvl for lvl in level_snapshots if lvl.get('status') == 'Pending'), None)
        if first_pending:
            return first_pending.get('approver_user_id'), (first_pending.get('approver_role') or None)
    assigned_user_id = stage.Assigned_User_id
    if not assigned_user_id and isinstance(context_data, dict):
        # Optional dynamic assignment from validated context keys if stage has no fixed user
        dyn_uid = context_data.get('assigned_user_id')
        if isinstance(dyn_uid, int):
            assigned_user_id = dyn_uid
    return assigned_user_id, stage.Assigned_Role


def _is_approval_stage(stage_snapshot):
    stage_type = stage_snapshot.get('stage_type')
    return bool(stage_snapshot.get('is_approval_required') or stage_type in ('Approval', 'Final Approval'))


def _can_user_act_on_level(user, level_dict):
    uid = level_dict.get('approver_user_id')
    role = level_dict.get('approver_role')
    if uid is not None:
        return user.pk == uid
    if role:
        return user_matches_role(user, role)
    return is_superadmin_user(user)


def _authorize_stage_actor(user, instance_stage, instance):
    """Validate actor authorization and return matching pending level dict (or None)."""
    if not user or not getattr(user, 'is_authenticated', False):
        raise PermissionError('Authentication is required to perform approval actions.')
    if not is_user_in_organization(user, instance.Organization_Id_id):
        raise PermissionError('User does not belong to the workflow instance organization.')

    snapshot = instance_stage.Stage_Snapshot or {}
    levels = snapshot.get('approval_levels') or []
    approval_type = snapshot.get('approval_type') or 'Sequential'

    if levels:
        pending_levels = [lvl for lvl in levels if lvl.get('status') == 'Pending']
        if not pending_levels:
            raise ValueError('No pending approval levels remain on this stage.')

        if approval_type == 'Sequential':
            current_lvl = pending_levels[0]
            if not _can_user_act_on_level(user, current_lvl):
                raise PermissionError('You are not authorized to act on the current approval level.')
            return current_lvl

        # Parallel Any / Parallel All / Conditional
        already_acted = any(lvl.get('acted_by_id') == user.pk for lvl in levels if lvl.get('status') == 'Approved')
        matching_pending = [lvl for lvl in pending_levels if _can_user_act_on_level(user, lvl)]
        if not matching_pending:
            if already_acted:
                raise ValueError('You have already submitted your approval for this stage.')
            raise PermissionError('You are not authorized to act on this stage.')
        return matching_pending[0]

    # Single-stage assignment (no ApprovalRule levels attached)
    if instance_stage.Assigned_To_id is not None:
        if user.pk != instance_stage.Assigned_To_id:
            raise PermissionError('You are not the assigned approver for this stage.')
        return None
    if instance_stage.Assigned_Role:
        if not user_matches_role(user, instance_stage.Assigned_Role):
            raise PermissionError('You do not hold the required role for this stage.')
        return None
    if not is_superadmin_user(user):
        raise PermissionError('You are not authorized to approve this stage.')
    return None


@transaction.atomic
def start_workflow_instance(
    *,
    template,
    source_module,
    source_record_id,
    actor,
    organization=None,
    approval_rule=None,
    instance_name='',
    instance_code=None,
    source_record_display='',
    source_model_key=None,
    transaction_type='',
    context_data=None,
    remarks='',
    allow_multiple=False,
):
    ctx = dict(context_data or {})
    org = organization or template.Organization_Id
    org_id = org.id if org else None

    if actor and not is_user_in_organization(actor, org_id):
        raise PermissionError('User does not belong to the target organization.')

    if template.Is_Deleted or not template.Is_Active or template.Status != 'Active':
        raise ValueError('Workflow template must be Active and not deleted to start an instance.')

    if org_id is not None and template.Organization_Id_id not in (None, org_id):
        raise PermissionError('Workflow template belongs to a different organization.')

    today = timezone.localdate()
    if template.Effective_From and today < template.Effective_From:
        raise ValueError('Workflow template is not yet effective.')
    if template.Effective_To and today > template.Effective_To:
        raise ValueError('Workflow template has expired.')

    validate_source_transaction(
        source_module=source_module,
        source_record_id=source_record_id,
        organization_id=org_id,
        source_model_key=source_model_key,
    )

    if not allow_multiple:
        dup_exists = WorkflowInstance.objects.select_for_update().filter(
            Organization_Id=org,
            WorkflowTemplate_Id=template,
            Source_Module=source_module,
            Source_Record_Id=str(source_record_id).strip(),
            Is_Deleted=False,
            Workflow_Status__in=('Pending', 'In Progress', 'On Hold'),
        ).exists()
        if dup_exists:
            raise ValueError('An active workflow instance already exists for this source transaction.')

    stages = list(template.stages.filter(Is_Deleted=False, Is_Active=True).order_by('Sequence_No', 'id'))
    if not stages:
        raise ValueError('Workflow template has no active stages.')

    matched_rule = _find_matching_approval_rule(
        organization_id=org_id,
        source_module=source_module,
        transaction_type=transaction_type,
        context_data=ctx,
        explicit_rule=approval_rule,
    )
    level_snapshots = _build_level_snapshots(matched_rule, ctx) if matched_rule else []

    now = timezone.now()
    instance = WorkflowInstance.objects.create(
        Organization_Id=org,
        WorkflowTemplate_Id=template,
        ApprovalRule_Id=matched_rule,
        Instance_Name=instance_name or f"{template.Template_Name} - {source_record_id}",
        Instance_Code=instance_code,
        Source_Module=source_module,
        Source_Record_Id=str(source_record_id).strip(),
        Source_Record_Display=source_record_display or str(source_record_id).strip(),
        Template_Version=template.Version,
        Workflow_Status='In Progress',
        Started_Date=now,
        Initiated_By=actor,
        Remarks=remarks or '',
        Context_Data=ctx,
        Created_By=actor,
        Updated_By=actor,
    )
    if not instance.Instance_Code:
        instance.Instance_Code = instance.WorkflowInstance_Id

    rule_attached = False
    created_stages = []
    for stage in stages:
        is_approval = bool(stage.Is_Approval_Required or stage.Stage_Type in ('Approval', 'Final Approval'))
        stage_levels = []
        if matched_rule and is_approval and not rule_attached:
            stage_levels = [dict(item) for item in level_snapshots]
            rule_attached = True

        assigned_uid, assigned_role = _resolve_stage_assignment(stage, stage_levels, ctx)
        snapshot = {
            'stage_id': stage.id,
            'stage_code': stage.Stage_Code or stage.WorkflowStage_Id,
            'stage_type': stage.Stage_Type,
            'is_approval_required': stage.Is_Approval_Required,
            'is_mandatory': stage.Is_Mandatory,
            'can_reject': stage.Can_Reject,
            'can_skip': stage.Can_Skip,
            'conditions': dict(stage.Conditions or {}),
            'stage_settings': dict(stage.Stage_Settings or {}),
            'sla_duration': stage.SLA_Duration,
            'sla_unit': stage.SLA_Unit,
            'approval_type': matched_rule.Approval_Type if stage_levels else None,
            'approval_levels': stage_levels,
        }
        inst_stage = WorkflowInstanceStage.objects.create(
            WorkflowInstance_Id=instance,
            WorkflowStage_Id=stage,
            Stage_Name=stage.Stage_Name,
            Stage_No=stage.Sequence_No,
            Stage_Status='Pending',
            Assigned_To_id=assigned_uid,
            Assigned_Role=assigned_role,
            Approval_Decision='Pending',
            Stage_Snapshot=snapshot,
            Created_By=actor,
            Updated_By=actor,
        )
        created_stages.append((stage, inst_stage))

    # Auto-complete leading non-approval Start stage if subsequent stages exist; activate first executable stage.
    first_exec_pair = None
    for idx, (tmpl_stage, inst_stage) in enumerate(created_stages):
        has_more = idx < len(created_stages) - 1
        if tmpl_stage.Stage_Type == 'Start' and not tmpl_stage.Is_Approval_Required and has_more:
            inst_stage.Stage_Status = 'Approved'
            inst_stage.Approval_Decision = 'Approved'
            inst_stage.Started_Date = now
            inst_stage.Completed_Date = now
            inst_stage.save(update_fields=['Stage_Status', 'Approval_Decision', 'Started_Date', 'Completed_Date'])
            continue
        first_exec_pair = (tmpl_stage, inst_stage)
        break

    if first_exec_pair is None:
        first_exec_pair = created_stages[-1]

    curr_tmpl_stage, curr_inst_stage = first_exec_pair
    if curr_tmpl_stage.Stage_Type == 'End' and not curr_tmpl_stage.Is_Approval_Required:
        curr_inst_stage.Stage_Status = 'Approved'
        curr_inst_stage.Approval_Decision = 'Approved'
        curr_inst_stage.Started_Date = now
        curr_inst_stage.Completed_Date = now
        curr_inst_stage.save(update_fields=['Stage_Status', 'Approval_Decision', 'Started_Date', 'Completed_Date'])
        instance.Workflow_Status = 'Approved'
        instance.Completed_Date = now
        instance.Current_Stage = curr_tmpl_stage
        instance.Current_Stage_No = curr_inst_stage.Stage_No
    else:
        curr_inst_stage.Stage_Status = 'In Progress'
        curr_inst_stage.Started_Date = now
        curr_inst_stage.save(update_fields=['Stage_Status', 'Started_Date'])
        instance.Current_Stage = curr_tmpl_stage
        instance.Current_Stage_No = curr_inst_stage.Stage_No

    instance.save(update_fields=['Instance_Code', 'Workflow_Status', 'Completed_Date', 'Current_Stage', 'Current_Stage_No'])
    return instance


def _advance_to_next_stage_or_complete(instance, completed_stage, actor):
    now = timezone.now()
    remaining = list(
        instance.instance_stages.filter(
            Is_Deleted=False,
            Stage_No__gt=completed_stage.Stage_No,
            Stage_Status='Pending',
        ).order_by('Stage_No', 'id')
    )
    for idx, next_stage in enumerate(remaining):
        snap = next_stage.Stage_Snapshot or {}
        is_end = snap.get('stage_type') == 'End' and not snap.get('is_approval_required')
        has_more = idx < len(remaining) - 1
        if is_end and not has_more:
            next_stage.Stage_Status = 'Approved'
            next_stage.Approval_Decision = 'Approved'
            next_stage.Started_Date = now
            next_stage.Completed_Date = now
            next_stage.Updated_By = actor
            next_stage.Updated_Date = now
            next_stage.save(update_fields=['Stage_Status', 'Approval_Decision', 'Started_Date', 'Completed_Date', 'Updated_By', 'Updated_Date'])
            instance.Current_Stage = next_stage.WorkflowStage_Id
            instance.Current_Stage_No = next_stage.Stage_No
            instance.Workflow_Status = 'Approved'
            instance.Completed_Date = now
            instance.Updated_By = actor
            instance.Updated_Date = now
            instance.save(update_fields=['Current_Stage', 'Current_Stage_No', 'Workflow_Status', 'Completed_Date', 'Updated_By', 'Updated_Date'])
            return instance

        next_stage.Stage_Status = 'In Progress'
        next_stage.Started_Date = now
        next_stage.Updated_By = actor
        next_stage.Updated_Date = now
        next_stage.save(update_fields=['Stage_Status', 'Started_Date', 'Updated_By', 'Updated_Date'])
        instance.Current_Stage = next_stage.WorkflowStage_Id
        instance.Current_Stage_No = next_stage.Stage_No
        instance.Updated_By = actor
        instance.Updated_Date = now
        instance.save(update_fields=['Current_Stage', 'Current_Stage_No', 'Updated_By', 'Updated_Date'])
        return instance

    instance.Workflow_Status = 'Approved'
    instance.Completed_Date = now
    instance.Updated_By = actor
    instance.Updated_Date = now
    instance.save(update_fields=['Workflow_Status', 'Completed_Date', 'Updated_By', 'Updated_Date'])
    return instance


@transaction.atomic
def approve_workflow_stage(instance_id, actor, remarks=''):
    instance = WorkflowInstance.objects.select_for_update().get(pk=instance_id, Is_Deleted=False)
    if instance.Workflow_Status != 'In Progress':
        raise ValueError(f'Workflow instance must be In Progress to approve (current status: {instance.Workflow_Status}).')

    curr_stage = (
        instance.instance_stages.select_for_update()
        .filter(Is_Deleted=False, Stage_Status='In Progress')
        .order_by('Stage_No', 'id')
        .first()
    )
    if curr_stage is None:
        raise ValueError('No active In Progress stage found for this workflow instance.')

    matched_level = _authorize_stage_actor(actor, curr_stage, instance)
    now = timezone.now()
    prev_status = instance.Workflow_Status
    snapshot = dict(curr_stage.Stage_Snapshot or {})
    levels = list(snapshot.get('approval_levels') or [])
    approval_type = snapshot.get('approval_type') or 'Sequential'

    level_obj = None
    stage_completed = True

    if matched_level is not None and levels:
        level_obj = ApprovalLevel.objects.filter(pk=matched_level.get('level_id')).first()
        for item in levels:
            if item.get('level_id') == matched_level.get('level_id'):
                item['status'] = 'Approved'
                item['acted_by_id'] = actor.pk
                break

        if approval_type == 'Parallel Any':
            for item in levels:
                if item.get('status') == 'Pending':
                    item['status'] = 'Skipped'
            stage_completed = True
        elif approval_type in ('Parallel All', 'Sequential', 'Conditional'):
            pending = [item for item in levels if item.get('status') == 'Pending']
            stage_completed = len(pending) == 0
            if not stage_completed and approval_type == 'Sequential':
                next_lvl = pending[0]
                curr_stage.Assigned_To_id = next_lvl.get('approver_user_id')
                curr_stage.Assigned_Role = next_lvl.get('approver_role') or None

        snapshot['approval_levels'] = levels
        curr_stage.Stage_Snapshot = snapshot

    if stage_completed:
        curr_stage.Stage_Status = 'Approved'
        curr_stage.Approval_Decision = 'Approved'
        curr_stage.Completed_Date = now
        if remarks:
            curr_stage.Remarks = remarks
        curr_stage.Updated_By = actor
        curr_stage.Updated_Date = now
        curr_stage.save()
        _advance_to_next_stage_or_complete(instance, curr_stage, actor)
    else:
        curr_stage.Updated_By = actor
        curr_stage.Updated_Date = now
        curr_stage.save()

    WorkflowApprovalAction.objects.create(
        WorkflowInstance_Id=instance,
        WorkflowInstanceStage_Id=curr_stage,
        ApprovalLevel_Id=level_obj,
        Approver_User=actor,
        Action_Type='Approved',
        Action_Date=now,
        Remarks=remarks or '',
        Previous_Status=prev_status,
        New_Status=instance.Workflow_Status,
    )
    return instance


@transaction.atomic
def reject_workflow_stage(instance_id, actor, remarks=''):
    if not str(remarks or '').strip():
        raise ValueError('Rejection remarks are required.')
    instance = WorkflowInstance.objects.select_for_update().get(pk=instance_id, Is_Deleted=False)
    if instance.Workflow_Status != 'In Progress':
        raise ValueError(f'Workflow instance must be In Progress to reject (current status: {instance.Workflow_Status}).')

    curr_stage = (
        instance.instance_stages.select_for_update()
        .filter(Is_Deleted=False, Stage_Status='In Progress')
        .order_by('Stage_No', 'id')
        .first()
    )
    if curr_stage is None:
        raise ValueError('No active In Progress stage found for this workflow instance.')

    snap = curr_stage.Stage_Snapshot or {}
    if snap.get('can_reject') is False:
        raise ValueError('Rejection is not permitted on the current stage.')

    matched_level = _authorize_stage_actor(actor, curr_stage, instance)
    if matched_level and matched_level.get('can_reject') is False:
        raise ValueError('Rejection is not permitted for this approval level.')

    now = timezone.now()
    prev_status = instance.Workflow_Status
    level_obj = ApprovalLevel.objects.filter(pk=matched_level.get('level_id')).first() if matched_level else None

    curr_stage.Stage_Status = 'Rejected'
    curr_stage.Approval_Decision = 'Rejected'
    curr_stage.Completed_Date = now
    curr_stage.Remarks = remarks
    curr_stage.Updated_By = actor
    curr_stage.Updated_Date = now
    curr_stage.save()

    instance.Workflow_Status = 'Rejected'
    instance.Rejected_Date = now
    instance.Remarks = remarks
    instance.Updated_By = actor
    instance.Updated_Date = now
    instance.save(update_fields=['Workflow_Status', 'Rejected_Date', 'Remarks', 'Updated_By', 'Updated_Date'])

    WorkflowApprovalAction.objects.create(
        WorkflowInstance_Id=instance,
        WorkflowInstanceStage_Id=curr_stage,
        ApprovalLevel_Id=level_obj,
        Approver_User=actor,
        Action_Type='Rejected',
        Action_Date=now,
        Remarks=remarks,
        Previous_Status=prev_status,
        New_Status=instance.Workflow_Status,
    )
    return instance


@transaction.atomic
def request_changes_workflow_stage(instance_id, actor, remarks=''):
    if not str(remarks or '').strip():
        raise ValueError('Remarks are required when requesting changes.')
    instance = WorkflowInstance.objects.select_for_update().get(pk=instance_id, Is_Deleted=False)
    if instance.Workflow_Status != 'In Progress':
        raise ValueError(f'Workflow instance must be In Progress to request changes (current status: {instance.Workflow_Status}).')

    curr_stage = (
        instance.instance_stages.select_for_update()
        .filter(Is_Deleted=False, Stage_Status='In Progress')
        .order_by('Stage_No', 'id')
        .first()
    )
    if curr_stage is None:
        raise ValueError('No active In Progress stage found for this workflow instance.')

    matched_level = _authorize_stage_actor(actor, curr_stage, instance)
    if matched_level and matched_level.get('can_request_changes') is False:
        raise ValueError('Requesting changes is not permitted for this approval level.')

    now = timezone.now()
    prev_status = instance.Workflow_Status
    level_obj = ApprovalLevel.objects.filter(pk=matched_level.get('level_id')).first() if matched_level else None

    curr_stage.Stage_Status = 'On Hold'
    curr_stage.Approval_Decision = 'Changes Requested'
    curr_stage.Remarks = remarks
    curr_stage.Updated_By = actor
    curr_stage.Updated_Date = now
    curr_stage.save()

    instance.Workflow_Status = 'On Hold'
    instance.Remarks = remarks
    instance.Updated_By = actor
    instance.Updated_Date = now
    instance.save(update_fields=['Workflow_Status', 'Remarks', 'Updated_By', 'Updated_Date'])

    WorkflowApprovalAction.objects.create(
        WorkflowInstance_Id=instance,
        WorkflowInstanceStage_Id=curr_stage,
        ApprovalLevel_Id=level_obj,
        Approver_User=actor,
        Action_Type='Changes Requested',
        Action_Date=now,
        Remarks=remarks,
        Previous_Status=prev_status,
        New_Status=instance.Workflow_Status,
    )
    return instance


@transaction.atomic
def reassign_or_delegate_stage(instance_id, actor, *, target_user_id=None, target_role=None, remarks='', mode='Reassigned'):
    instance = WorkflowInstance.objects.select_for_update().get(pk=instance_id, Is_Deleted=False)
    if instance.Workflow_Status != 'In Progress':
        raise ValueError('Only In Progress workflow instances can be reassigned or delegated.')
    if not is_user_in_organization(actor, instance.Organization_Id_id):
        raise PermissionError('User does not belong to the workflow instance organization.')

    curr_stage = (
        instance.instance_stages.select_for_update()
        .filter(Is_Deleted=False, Stage_Status='In Progress')
        .order_by('Stage_No', 'id')
        .first()
    )
    if curr_stage is None:
        raise ValueError('No active In Progress stage found.')

    if mode == 'Delegated':
        matched_level = _authorize_stage_actor(actor, curr_stage, instance)
        if matched_level and not matched_level.get('can_delegate'):
            raise ValueError('Delegation is not permitted for this approval level.')
        if not target_user_id:
            raise ValueError('target_user_id is required for delegation.')
    else:
        if not is_superadmin_user(actor) and actor.pk != instance.Initiated_By_id:
            _authorize_stage_actor(actor, curr_stage, instance)
        if not target_user_id and not target_role:
            raise ValueError('target_user_id or target_role is required for reassignment.')

    target_user = None
    if target_user_id is not None:
        target_user = User.objects.filter(pk=target_user_id, is_active=True).first()
        if target_user is None:
            raise ValueError('Target approver user not found or inactive.')

    snapshot = dict(curr_stage.Stage_Snapshot or {})
    levels = list(snapshot.get('approval_levels') or [])
    if levels:
        for item in levels:
            if item.get('status') == 'Pending':
                if target_user:
                    item['approver_user_id'] = target_user.pk
                if target_role is not None:
                    item['approver_role'] = target_role
                break
        snapshot['approval_levels'] = levels
        curr_stage.Stage_Snapshot = snapshot

    if target_user:
        curr_stage.Assigned_To = target_user
    if target_role is not None:
        curr_stage.Assigned_Role = target_role
    curr_stage.Updated_By = actor
    curr_stage.Updated_Date = timezone.now()
    curr_stage.save()

    WorkflowApprovalAction.objects.create(
        WorkflowInstance_Id=instance,
        WorkflowInstanceStage_Id=curr_stage,
        Approver_User=actor,
        Action_Type=mode,
        Action_Date=timezone.now(),
        Remarks=remarks or f'{mode} to {target_user.username if target_user else target_role}',
        Previous_Status=instance.Workflow_Status,
        New_Status=instance.Workflow_Status,
    )
    return instance


@transaction.atomic
def transition_workflow_instance(instance_id, actor, target_status, remarks=''):
    instance = WorkflowInstance.objects.select_for_update().get(pk=instance_id, Is_Deleted=False)
    if not is_user_in_organization(actor, instance.Organization_Id_id):
        raise PermissionError('User does not belong to the workflow instance organization.')

    curr = instance.Workflow_Status
    now = timezone.now()

    if target_status == 'Cancelled':
        if curr not in ('Draft', 'Pending', 'In Progress', 'On Hold'):
            raise ValueError(f'Cannot cancel workflow instance from status "{curr}".')
        if not is_superadmin_user(actor) and actor.pk != instance.Initiated_By_id:
            raise PermissionError('Only the initiator or a SuperAdmin can cancel this workflow.')
        active_stage = instance.instance_stages.filter(Is_Deleted=False, Stage_Status__in=('In Progress', 'On Hold')).first()
        instance.instance_stages.filter(Is_Deleted=False, Stage_Status__in=('Pending', 'In Progress', 'On Hold')).update(
            Stage_Status='Cancelled',
            Updated_By=actor,
            Updated_Date=now,
        )
        instance.Workflow_Status = 'Cancelled'
        instance.Cancelled_Date = now
        if remarks:
            instance.Remarks = remarks
        instance.Updated_By = actor
        instance.Updated_Date = now
        instance.save(update_fields=['Workflow_Status', 'Cancelled_Date', 'Remarks', 'Updated_By', 'Updated_Date'])
        if active_stage:
            WorkflowApprovalAction.objects.create(
                WorkflowInstance_Id=instance,
                WorkflowInstanceStage_Id=active_stage,
                Approver_User=actor,
                Action_Type='Cancelled',
                Action_Date=now,
                Remarks=remarks or 'Workflow cancelled',
                Previous_Status=curr,
                New_Status='Cancelled',
            )
        return instance

    if target_status == 'On Hold':
        if curr != 'In Progress':
            raise ValueError(f'Only In Progress workflow instances can be placed On Hold (current: {curr}).')
        instance.instance_stages.filter(Is_Deleted=False, Stage_Status='In Progress').update(
            Stage_Status='On Hold',
            Updated_By=actor,
            Updated_Date=now,
        )
        instance.Workflow_Status = 'On Hold'
        if remarks:
            instance.Remarks = remarks
        instance.Updated_By = actor
        instance.Updated_Date = now
        instance.save(update_fields=['Workflow_Status', 'Remarks', 'Updated_By', 'Updated_Date'])
        return instance

    if target_status == 'In Progress':
        if curr != 'On Hold':
            raise ValueError(f'Only On Hold workflow instances can be resumed (current: {curr}).')
        instance.instance_stages.filter(Is_Deleted=False, Stage_Status='On Hold').update(
            Stage_Status='In Progress',
            Approval_Decision='Pending',
            Updated_By=actor,
            Updated_Date=now,
        )
        instance.Workflow_Status = 'In Progress'
        if remarks:
            instance.Remarks = remarks
        instance.Updated_By = actor
        instance.Updated_Date = now
        instance.save(update_fields=['Workflow_Status', 'Remarks', 'Updated_By', 'Updated_Date'])
        return instance

    raise ValueError(f'Unsupported workflow transition target "{target_status}".')


# ==============================================================================
# Phase 2 Workflow Settings & Automation Engine Helpers
# ==============================================================================

def _duration_to_timedelta(value, unit):
    qty = int(value or 0)
    if qty <= 0:
        return timedelta(0)
    norm = str(unit or 'Hours').strip().lower()
    if norm == 'minutes':
        return timedelta(minutes=qty)
    if norm == 'hours':
        return timedelta(hours=qty)
    if norm == 'business days':
        days_added = 0
        cursor = timezone.now()
        delta_days = 0
        while days_added < qty:
            delta_days += 1
            if (cursor + timedelta(days=delta_days)).weekday() < 5:
                days_added += 1
        return timedelta(days=delta_days)
    return timedelta(days=qty)


def compute_sla_deadlines(policy, start_dt=None):
    """Calculate response, warning, resolution, and escalation timestamps for an SLA policy."""
    base_dt = start_dt or timezone.now()
    response_due = base_dt + _duration_to_timedelta(policy.Response_Time, policy.Response_Unit)
    resolution_due = base_dt + _duration_to_timedelta(policy.Resolution_Time, policy.Resolution_Unit)
    warning_at = (
        resolution_due - timedelta(minutes=int(policy.Warning_Minutes or 0))
        if policy.Notify_Before_Breach and policy.Warning_Minutes
        else None
    )

    escalations = []
    for lvl in policy.escalation_levels.filter(Is_Deleted=False, Is_Active=True).order_by('Level_No', 'id'):
        trigger_at = resolution_due + _duration_to_timedelta(lvl.After_Breach_Value, lvl.After_Breach_Unit)
        escalations.append({
            'level_no': lvl.Level_No,
            'level_code': lvl.Level_Code or f'L{lvl.Level_No}',
            'escalate_to_role': lvl.Escalate_To_Role or '',
            'escalate_to_user_id': lvl.Escalate_To_User_id,
            'trigger_at': trigger_at.isoformat(),
            'breached': timezone.now() >= trigger_at,
        })

    return {
        'policy_id': policy.id,
        'policy_name': policy.Policy_Name,
        'started_at': base_dt.isoformat(),
        'response_due': response_due.isoformat(),
        'resolution_due': resolution_due.isoformat(),
        'warning_at': warning_at.isoformat() if warning_at else None,
        'is_breached': timezone.now() >= resolution_due,
        'escalations': escalations,
    }


def resolve_workflow_default_config(organization_id=None):
    """Return active published WorkflowDefault for organization or global fallback."""
    qs = WorkflowDefault.objects.filter(Is_Deleted=False, Is_Active=True).select_related(
        'Default_Workflow_Id', 'Fallback_Template_Id', 'Default_SLA_Id', 'Default_Assignee_User'
    )
    if organization_id is not None:
        org_default = qs.filter(Organization_Id_id=organization_id, Status='Published').first()
        if org_default:
            return org_default
        org_any = qs.filter(Organization_Id_id=organization_id).first()
        if org_any:
            return org_any
    return qs.filter(Organization_Id__isnull=True, Status='Published').first() or qs.filter(Organization_Id__isnull=True).first()


@transaction.atomic
def resolve_assignee_by_rule(organization_id, applies_to, context_data=None):
    """Evaluate AssignmentRule by criteria and pick assignee via Round Robin, Load Balance, or Criteria."""
    ctx = dict(context_data or {})
    qs = AssignmentRule.objects.select_for_update().filter(
        Is_Deleted=False,
        Is_Active=True,
        Status='Active',
        Applies_To__iexact=str(applies_to or '').strip(),
    )
    if organization_id is not None:
        qs = qs.filter(Q(Organization_Id_id=organization_id) | Q(Organization_Id__isnull=True))

    for rule in qs.order_by('Priority', 'id'):
        if rule.Criteria and not evaluate_conditions_payload(rule.Criteria, ctx):
            continue

        candidate_ids = [int(uid) for uid in (rule.Assignee_Users or []) if str(uid).isdigit()]
        if candidate_ids:
            users_qs = User.objects.filter(pk__in=candidate_ids)
            if rule.Skip_Inactive_Users:
                users_qs = users_qs.filter(is_active=True)
            valid_users = {u.pk: u for u in users_qs}
            ordered_ids = [uid for uid in candidate_ids if uid in valid_users]

            if ordered_ids:
                if rule.Assignment_Type == 'Load Balance' and rule.Consider_User_Workload:
                    loads = dict(
                        WorkflowInstanceStage.objects.filter(
                            Assigned_To_id__in=ordered_ids,
                            Is_Deleted=False,
                            Stage_Status__in=('Pending', 'In Progress'),
                        )
                        .values('Assigned_To_id')
                        .annotate(c=Count('id'))
                        .values_list('Assigned_To_id', 'c')
                    )
                    chosen_id = min(ordered_ids, key=lambda uid: loads.get(uid, 0))
                else:
                    next_idx = (int(rule.Last_Assigned_Index if rule.Last_Assigned_Index is not None else -1) + 1) % len(ordered_ids)
                    chosen_id = ordered_ids[next_idx]
                    rule.Last_Assigned_Index = next_idx
                    rule.Updated_Date = timezone.now()
                    rule.save(update_fields=['Last_Assigned_Index', 'Updated_Date'])

                return {
                    'rule_id': rule.id,
                    'rule_name': rule.Rule_Name,
                    'assignment_type': rule.Assignment_Type,
                    'assigned_user_id': chosen_id,
                    'assigned_role': rule.Fallback_Assignee_Role or None,
                    'team': rule.Assign_To_Team or None,
                    'notify_assignee': bool(rule.Notify_Assignee),
                }

        return {
            'rule_id': rule.id,
            'rule_name': rule.Rule_Name,
            'assignment_type': rule.Assignment_Type,
            'assigned_user_id': rule.Fallback_User_id,
            'assigned_role': rule.Fallback_Assignee_Role or rule.Assign_To_Team or None,
            'team': rule.Assign_To_Team or None,
            'notify_assignee': bool(rule.Notify_Assignee),
        }

    return None


@transaction.atomic
def start_workflow_with_phase2_defaults(
    *,
    source_module,
    source_record_id,
    actor,
    organization=None,
    template=None,
    approval_rule=None,
    transaction_type='',
    context_data=None,
    instance_name='',
    source_record_display='',
    source_model_key=None,
    remarks='',
    allow_multiple=False,
):
    """Phase 2 runtime orchestrator combining WorkflowDefaults, ApprovalRules, AssignmentRules, and SLAPolicies."""
    ctx = dict(context_data or {})
    org_id = organization.id if organization else (template.Organization_Id_id if template else None)
    default_cfg = resolve_workflow_default_config(org_id)

    matched_rule = _find_matching_approval_rule(
        organization_id=org_id,
        source_module=source_module,
        transaction_type=transaction_type,
        context_data=ctx,
        explicit_rule=approval_rule,
    )

    resolved_template = template
    if resolved_template is None and default_cfg:
        resolved_template = (
            default_cfg.Default_Workflow_Id
            if matched_rule is not None
            else (default_cfg.Fallback_Template_Id or default_cfg.Default_Workflow_Id)
        )
    if resolved_template is None:
        resolved_template = WorkflowTemplate.objects.filter(
            Q(Organization_Id_id=org_id) | Q(Organization_Id__isnull=True),
            Business_Process=source_module,
            Status='Active',
            Is_Deleted=False,
            Is_Active=True,
        ).order_by('-Version', '-id').first()
    if resolved_template is None:
        raise ValueError('No WorkflowTemplate specified and no active WorkflowDefault template found.')

    assignment_result = resolve_assignee_by_rule(org_id, transaction_type or source_module, ctx)
    if assignment_result and assignment_result.get('assigned_user_id') and 'assigned_user_id' not in ctx:
        ctx['assigned_user_id'] = assignment_result['assigned_user_id']

    instance = start_workflow_instance(
        template=resolved_template,
        source_module=source_module,
        source_record_id=source_record_id,
        actor=actor,
        organization=organization,
        approval_rule=matched_rule,
        instance_name=instance_name,
        source_record_display=source_record_display,
        source_model_key=source_model_key,
        transaction_type=transaction_type,
        context_data=ctx,
        remarks=remarks,
        allow_multiple=allow_multiple,
    )

    curr_stage = instance.instance_stages.filter(Is_Deleted=False, Stage_Status='In Progress').first()
    if curr_stage is not None:
        update_fields = []
        if assignment_result:
            if curr_stage.Assigned_To_id is None and assignment_result.get('assigned_user_id'):
                curr_stage.Assigned_To_id = assignment_result['assigned_user_id']
                update_fields.append('Assigned_To')
            if not curr_stage.Assigned_Role and assignment_result.get('assigned_role'):
                curr_stage.Assigned_Role = assignment_result['assigned_role']
                update_fields.append('Assigned_Role')

        sla_policy = (default_cfg.Default_SLA_Id if default_cfg else None) or SLAPolicy.objects.filter(
            Q(Organization_Id_id=org_id) | Q(Organization_Id__isnull=True),
            Module__in=(source_module, 'Workflow', 'All', ''),
            Status='Active',
            Is_Deleted=False,
            Is_Active=True,
        ).first()
        if sla_policy and curr_stage.Due_Date is None:
            deadlines = compute_sla_deadlines(sla_policy, start_dt=curr_stage.Started_Date or timezone.now())
            curr_stage.Due_Date = datetime.fromisoformat(deadlines['resolution_due'])
            update_fields.append('Due_Date')

        if update_fields:
            curr_stage.save(update_fields=update_fields)

    return instance


def evaluate_auto_task_rules(organization_id, trigger_event, context_data=None):
    """Return matching active AutoTaskRule templates to create for a trigger event."""
    ctx = dict(context_data or {})
    qs = AutoTaskRule.objects.filter(
        Is_Deleted=False,
        Is_Active=True,
        Status='Active',
        Trigger_Event__iexact=str(trigger_event or '').strip(),
    ).select_related('TaskDefault_Id', 'Assign_To_User')
    if organization_id is not None:
        qs = qs.filter(Q(Organization_Id_id=organization_id) | Q(Organization_Id__isnull=True))

    matched = []
    for rule in qs.order_by('-id'):
        if rule.Conditions and not evaluate_conditions_payload(rule.Conditions, ctx):
            continue
        td = rule.TaskDefault_Id
        matched.append({
            'rule_id': rule.id,
            'rule_name': rule.Rule_Name,
            'task_type': rule.Task_To_Create or (td.Task_Type if td else 'Approval Task'),
            'priority': rule.Priority or (td.Default_Priority if td else 'Medium'),
            'assign_to_role': rule.Assign_To_Role or (td.Default_Owner_Role if td else ''),
            'assign_to_user_id': rule.Assign_To_User_id or (td.Default_Owner_User_id if td else None),
            'due_in': td.Default_Due_In if td else None,
            'due_unit': td.Due_Unit if td else 'Days',
        })
    return matched
