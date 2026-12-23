import uuid

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone


class ApprovableMixin(models.Model):
    """Abstract mixin adding approval workflow state fields to domain models."""

    approvalflow = models.BooleanField(default=False)
    approvalstatus = models.CharField(max_length=32, default='PENDING', blank=True)

    class Meta:
        abstract = True


class NotificationEvent(models.Model):
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    )

    organization_id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='notification_events',
        blank=True,
        null=True,
    )
    event_code = models.CharField(max_length=100, unique=True, db_index=True)
    event_name = models.CharField(max_length=255)
    app_name = models.CharField(max_length=100, blank=True, default='CRMSuperAdmin')
    model_name = models.CharField(max_length=100, blank=True, default='')
    trigger_condition = models.TextField(blank=True, default='')
    description = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'sa_notification_event'
        ordering = ['event_code', 'id']

    def __str__(self):
        return f"{self.event_code} ({self.event_name})"


class NotificationWorkflow(models.Model):
    WORKFLOW_TYPE_CHOICES = (
        ('NOTIFICATION', 'Notification'),
        ('APPROVAL', 'Approval'),
    )

    event = models.ForeignKey(
        NotificationEvent,
        on_delete=models.CASCADE,
        related_name='workflows',
    )
    workflow_name = models.CharField(max_length=255)
    workflow_type = models.CharField(
        max_length=20,
        choices=WORKFLOW_TYPE_CHOICES,
        default='NOTIFICATION',
    )
    priority = models.PositiveIntegerField(default=1)
    stop_after_match = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'sa_notification_workflow'
        ordering = ['priority', 'id']

    def __str__(self):
        return f"{self.workflow_name} [{self.workflow_type}]"


class NotificationCondition(models.Model):
    OPERATOR_CHOICES = (
        ('=', 'Equals'),
        ('!=', 'Not Equals'),
        ('contains', 'Contains'),
        ('>', 'Greater Than'),
        ('<', 'Less Than'),
        ('>=', 'Greater Than or Equal'),
        ('<=', 'Less Than or Equal'),
    )
    LOGICAL_OPERATOR_CHOICES = (
        ('AND', 'AND'),
        ('OR', 'OR'),
    )

    workflow = models.ForeignKey(
        NotificationWorkflow,
        on_delete=models.CASCADE,
        related_name='conditions',
    )
    field_name = models.CharField(max_length=150)
    operator = models.CharField(max_length=20, choices=OPERATOR_CHOICES, default='=')
    value = models.CharField(max_length=500, blank=True, default='')
    logical_operator = models.CharField(
        max_length=10,
        choices=LOGICAL_OPERATOR_CHOICES,
        default='AND',
    )
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'sa_notification_condition'
        ordering = ['display_order', 'id']

    def __str__(self):
        return f"{self.field_name} {self.operator} {self.value}"


class NotificationRecipient(models.Model):
    RECIPIENT_TYPE_CHOICES = (
        ('TO', 'TO'),
        ('CC', 'CC'),
        ('BCC', 'BCC'),
    )
    RECIPIENT_MODE_CHOICES = (
        ('User', 'User'),
        ('Role', 'Role'),
        ('Group', 'Group'),
        ('Dynamic', 'Dynamic'),
    )

    workflow = models.ForeignKey(
        NotificationWorkflow,
        on_delete=models.CASCADE,
        related_name='recipients',
        blank=True,
        null=True,
    )
    template = models.ForeignKey(
        'NotificationTemplate',
        on_delete=models.CASCADE,
        related_name='recipients',
        blank=True,
        null=True,
    )
    event = models.ForeignKey(
        NotificationEvent,
        on_delete=models.CASCADE,
        related_name='recipients',
        blank=True,
        null=True,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sa_notification_recipients',
        blank=True,
        null=True,
    )
    role = models.ForeignKey(
        'authapp.RoleMaster',
        on_delete=models.SET_NULL,
        related_name='notification_recipients',
        blank=True,
        null=True,
    )
    recipient_mode = models.CharField(
        max_length=30,
        choices=RECIPIENT_MODE_CHOICES,
        default='User',
    )
    recipient_role = models.CharField(max_length=150, blank=True, default='')
    recipient_label = models.CharField(max_length=255, blank=True, default='')
    recipient_type = models.CharField(
        max_length=10,
        choices=RECIPIENT_TYPE_CHOICES,
        default='TO',
    )
    step_number = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'sa_notification_recipient'
        ordering = ['step_number', 'id']

    def __str__(self):
        target = self.user_id or self.recipient_role or self.recipient_label or 'Unassigned'
        return f"Step {self.step_number} -> {target} ({self.recipient_type})"


class NotificationTemplate(models.Model):
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    )

    workflow = models.OneToOneField(
        NotificationWorkflow,
        on_delete=models.CASCADE,
        related_name='template',
        blank=True,
        null=True,
    )
    event = models.ForeignKey(
        NotificationEvent,
        on_delete=models.CASCADE,
        related_name='templates',
        blank=True,
        null=True,
    )
    organization_id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='notification_templates',
        blank=True,
        null=True,
    )
    template_name = models.CharField(max_length=255, blank=True, default='')
    channels = models.JSONField(default=list, blank=True)
    channel_configs = models.JSONField(default=dict, blank=True)
    user_preferences = models.JSONField(default=dict, blank=True)
    variables = models.JSONField(default=list, blank=True)
    subject = models.CharField(max_length=255)
    body_template = models.TextField()
    html_enabled = models.BooleanField(default=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active')
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'sa_notification_template'

    def __str__(self):
        return f"{self.template_name or self.subject}"


class ApprovalRequest(models.Model):
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('CANCELLED', 'Cancelled'),
    )

    workflow = models.ForeignKey(
        NotificationWorkflow,
        on_delete=models.CASCADE,
        related_name='approval_requests',
    )
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.CharField(max_length=64, db_index=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING',
        db_index=True,
    )
    current_step = models.PositiveIntegerField(default=1)
    secure_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sa_requested_approvals',
    )
    extra_data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'sa_approval_request'
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['content_type', 'object_id', 'status']),
        ]

    def __str__(self):
        return f"ApprovalRequest#{self.pk} ({self.status}, step {self.current_step})"


class ApprovalHistory(models.Model):
    ACTION_CHOICES = (
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('CANCELLED', 'Cancelled'),
    )

    request = models.ForeignKey(
        ApprovalRequest,
        on_delete=models.CASCADE,
        related_name='history',
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sa_approval_actions',
    )
    step_number = models.PositiveIntegerField(default=1)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    comments = models.TextField(blank=True, default='')
    actioned_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'sa_approval_history'
        ordering = ['actioned_at', 'id']

    def __str__(self):
        return f"Req#{self.request_id} Step {self.step_number}: {self.action}"


class Notification(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sa_notifications',
    )
    workflow = models.ForeignKey(
        NotificationWorkflow,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications',
    )
    approval_request = models.ForeignKey(
        ApprovalRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications',
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    link = models.CharField(max_length=500, blank=True, default='')
    payload = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = 'sa_notification'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"Notification({self.user_id}): {self.title}"


class NotificationLog(models.Model):
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('SENT', 'Sent'),
        ('FAILED', 'Failed'),
        ('SKIPPED', 'Skipped'),
    )

    workflow = models.ForeignKey(
        NotificationWorkflow,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='email_logs',
    )
    event_code = models.CharField(max_length=100, blank=True, default='')
    recipient_email = models.EmailField()
    recipient_type = models.CharField(max_length=10, default='TO')
    subject = models.CharField(max_length=255, blank=True, default='')
    body = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    error_message = models.TextField(blank=True, default='')
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'sa_notification_log'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"EmailLog({self.recipient_email}: {self.status})"


# ==============================================================================
# Workflow Management: Templates, Approval Rules & Workflow Instances
# ==============================================================================

def _generate_workflow_code(model_cls, field_name, prefix, width=9):
    """Generate sequential prefixed ID by scanning all matching codes (safe under out-of-order rows)."""
    values = model_cls.objects.filter(**{f"{field_name}__startswith": prefix}).values_list(field_name, flat=True)
    max_num = 0
    prefix_len = len(prefix)
    for raw_val in values:
        suffix = str(raw_val or '')[prefix_len:]
        if suffix.isdigit():
            num = int(suffix)
            if num > max_num:
                max_num = num
    next_num = max_num + 1
    candidate = f"{prefix}{str(next_num).zfill(width)}"
    while model_cls.objects.filter(**{field_name: candidate}).exists():
        next_num += 1
        candidate = f"{prefix}{str(next_num).zfill(width)}"
    return candidate


def _save_with_generated_id(instance, super_save, id_field, generator_fn, *args, **kwargs):
    """Save new record while retrying generated ID collisions under concurrent requests."""
    from django.db import IntegrityError, transaction

    is_new = instance.pk is None
    if not getattr(instance, id_field):
        setattr(instance, id_field, generator_fn())
    if not is_new:
        return super_save(*args, **kwargs)

    for attempt in range(5):
        try:
            with transaction.atomic():
                return super_save(*args, **kwargs)
        except IntegrityError:
            current_val = getattr(instance, id_field)
            model_cls = instance.__class__
            if attempt < 4 and current_val and model_cls.objects.filter(**{id_field: current_val}).exists():
                setattr(instance, id_field, generator_fn())
                continue
            raise


def WorkflowTemplate_I():
    return _generate_workflow_code(WorkflowTemplate, 'WorkflowTemplate_Id', 'WFT', 9)


def WorkflowStage_I():
    return _generate_workflow_code(WorkflowStage, 'WorkflowStage_Id', 'WFS', 9)


def ApprovalRule_I():
    return _generate_workflow_code(ApprovalRule, 'ApprovalRule_Id', 'APR', 9)


def ApprovalLevel_I():
    return _generate_workflow_code(ApprovalLevel, 'ApprovalLevel_Id', 'APL', 9)


def WorkflowInstance_I():
    return _generate_workflow_code(WorkflowInstance, 'WorkflowInstance_Id', 'WFI', 9)


def WorkflowInstanceStage_I():
    return _generate_workflow_code(WorkflowInstanceStage, 'WorkflowInstanceStage_Id', 'WIS', 9)


def WorkflowApprovalAction_I():
    return _generate_workflow_code(WorkflowApprovalAction, 'WorkflowApprovalAction_Id', 'WAA', 9)


class WorkflowTemplate(models.Model):
    WORKFLOW_TYPE_CHOICES = (
        ('Approval Workflow', 'Approval Workflow'),
        ('Review Workflow', 'Review Workflow'),
        ('Process Workflow', 'Process Workflow'),
    )
    BUSINESS_PROCESS_CHOICES = (
        ('Procurement', 'Procurement'),
        ('Sales', 'Sales'),
        ('Finance', 'Finance'),
        ('HR', 'HR'),
        ('Support', 'Support'),
        ('Projects', 'Projects'),
        ('Customer Management', 'Customer Management'),
    )
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
        ('Archived', 'Archived'),
    )

    WorkflowTemplate_Id = models.CharField(max_length=50, unique=True, default=WorkflowTemplate_I)
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='workflow_templates',
        blank=True,
        null=True,
    )
    Template_Name = models.CharField(max_length=200)
    Template_Code = models.CharField(max_length=100,blank=True,null=True)
    Business_Process = models.CharField(max_length=50, choices=BUSINESS_PROCESS_CHOICES)
    Workflow_Type = models.CharField(max_length=50, choices=WORKFLOW_TYPE_CHOICES, default='Approval Workflow')
    Applies_To = models.JSONField(default=list, blank=True)
    Description = models.TextField(blank=True, null=True)
    Is_Reusable = models.BooleanField(default=True)
    Version = models.PositiveIntegerField(default=1)
    Effective_From = models.DateField(blank=True, null=True)
    Effective_To = models.DateField(blank=True, null=True)
    Tags = models.JSONField(default=list, blank=True)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Draft', db_index=True)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, db_index=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_workflow_templates',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_workflow_templates',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'WorkflowTemplate'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(
                fields=['Organization_Id', 'Template_Code', 'Version'],
                condition=models.Q(Is_Deleted=False),
                name='unique_active_wf_template_code_version_per_org',
            ),
        ]
        indexes = [
            models.Index(fields=['Organization_Id', 'Status', 'Is_Deleted'], name='wft_org_status_del_idx'),
            models.Index(fields=['Business_Process', 'Workflow_Type'], name='wft_proc_type_idx'),
        ]

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'WorkflowTemplate_Id', WorkflowTemplate_I, *args, **kwargs)

    def __str__(self):
        return f"{self.Template_Name} (v{self.Version})"


class WorkflowStage(models.Model):
    STAGE_TYPE_CHOICES = (
        ('Start', 'Start'),
        ('Approval', 'Approval'),
        ('Review', 'Review'),
        ('Task', 'Task'),
        ('Notification', 'Notification'),
        ('Condition', 'Condition'),
        ('Final Approval', 'Final Approval'),
        ('End', 'End'),
    )
    SLA_UNIT_CHOICES = (
        ('Minutes', 'Minutes'),
        ('Hours', 'Hours'),
        ('Days', 'Days'),
        ('Business Days', 'Business Days'),
    )

    WorkflowStage_Id = models.CharField(max_length=50, unique=True, default=WorkflowStage_I)
    WorkflowTemplate_Id = models.ForeignKey(
        WorkflowTemplate,
        on_delete=models.CASCADE,
        related_name='stages',
    )
    Stage_Name = models.CharField(max_length=200)
    Stage_Code = models.CharField(max_length=100, blank=True, null=True)
    Sequence_No = models.PositiveIntegerField()
    Stage_Type = models.CharField(max_length=30, choices=STAGE_TYPE_CHOICES)
    Description = models.TextField(blank=True, null=True)
    Assigned_Role = models.CharField(max_length=150, blank=True, null=True)
    Assigned_User = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='assigned_workflow_stages',
        blank=True,
        null=True,
    )
    Is_Approval_Required = models.BooleanField(default=False)
    Is_Mandatory = models.BooleanField(default=True)
    Can_Reject = models.BooleanField(default=True)
    Can_Skip = models.BooleanField(default=False)
    Conditions = models.JSONField(default=dict, blank=True)
    Stage_Settings = models.JSONField(default=dict, blank=True)
    SLA_Duration = models.PositiveIntegerField(blank=True, null=True)
    SLA_Unit = models.CharField(max_length=20, choices=SLA_UNIT_CHOICES, blank=True, null=True)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, db_index=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_workflow_stages',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_workflow_stages',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'WorkflowStage'
        ordering = ['Sequence_No', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['WorkflowTemplate_Id', 'Sequence_No'],
                condition=models.Q(Is_Deleted=False),
                name='unique_wf_stage_sequence_per_template',
            ),
        ]

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'WorkflowStage_Id', WorkflowStage_I, *args, **kwargs)

    def __str__(self):
        return f"{self.WorkflowTemplate_Id_id} - #{self.Sequence_No} {self.Stage_Name}"


class ApprovalRule(models.Model):
    APPLICABLE_MODULE_CHOICES = (
        ('Procurement', 'Procurement'),
        ('HR', 'HR'),
        ('Sales', 'Sales'),
        ('Finance', 'Finance'),
        ('CRM', 'CRM'),
        ('Support', 'Support'),
        ('Projects', 'Projects'),
        ('Customer Management', 'Customer Management'),
    )
    APPROVAL_TYPE_CHOICES = (
        ('Sequential', 'Sequential'),
        ('Parallel Any', 'Parallel Any'),
        ('Parallel All', 'Parallel All'),
        ('Conditional', 'Conditional'),
    )
    STATUS_CHOICES = WorkflowTemplate.STATUS_CHOICES

    ApprovalRule_Id = models.CharField(max_length=50, unique=True, default=ApprovalRule_I)
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='approval_rules',
        blank=True,
        null=True,
    )
    Rule_Name = models.CharField(max_length=200)
    Rule_Code = models.CharField(max_length=100)
    Applicable_Module = models.CharField(max_length=50, choices=APPLICABLE_MODULE_CHOICES)
    Transaction_Type = models.CharField(max_length=100)
    Description = models.TextField(blank=True, null=True)
    Approval_Type = models.CharField(max_length=30, choices=APPROVAL_TYPE_CHOICES, default='Sequential')
    Conditions = models.JSONField(default=list, blank=True)
    Priority = models.PositiveIntegerField(default=1)
    Effective_From = models.DateField(blank=True, null=True)
    Effective_To = models.DateField(blank=True, null=True)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Draft', db_index=True)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, db_index=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_approval_rules',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_approval_rules',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'ApprovalRule'
        ordering = ['Priority', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['Organization_Id', 'Rule_Code'],
                condition=models.Q(Is_Deleted=False),
                name='unique_active_approval_rule_code_per_org',
            ),
        ]
        indexes = [
            models.Index(fields=['Organization_Id', 'Status', 'Is_Deleted'], name='apr_org_status_del_idx'),
            models.Index(fields=['Applicable_Module', 'Transaction_Type'], name='apr_mod_tx_idx'),
        ]

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'ApprovalRule_Id', ApprovalRule_I, *args, **kwargs)

    def __str__(self):
        return f"{self.Rule_Name} ({self.Rule_Code})"


class ApprovalLevel(models.Model):
    APPROVER_TYPE_CHOICES = (
        ('Specific User', 'Specific User'),
        ('Role Based', 'Role Based'),
        ('Reporting Manager', 'Reporting Manager'),
        ('Department Head', 'Department Head'),
        ('Dynamic Assignment', 'Dynamic Assignment'),
    )
    TIMEOUT_UNIT_CHOICES = (
        ('Minutes', 'Minutes'),
        ('Hours', 'Hours'),
        ('Days', 'Days'),
    )

    ApprovalLevel_Id = models.CharField(max_length=50, unique=True, default=ApprovalLevel_I)
    ApprovalRule_Id = models.ForeignKey(
        ApprovalRule,
        on_delete=models.CASCADE,
        related_name='levels',
    )
    Level_Name = models.CharField(max_length=200)
    Level_No = models.PositiveIntegerField()
    Approver_Type = models.CharField(max_length=30, choices=APPROVER_TYPE_CHOICES)
    Approver_Role = models.CharField(max_length=150, blank=True, null=True)
    Approver_User = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='assigned_approval_levels',
        blank=True,
        null=True,
    )
    Approval_Condition = models.JSONField(default=dict, blank=True)
    Is_Mandatory = models.BooleanField(default=True)
    Can_Delegate = models.BooleanField(default=False)
    Can_Reject = models.BooleanField(default=True)
    Can_Request_Changes = models.BooleanField(default=True)
    Approval_Timeout = models.PositiveIntegerField(blank=True, null=True)
    Timeout_Unit = models.CharField(max_length=20, choices=TIMEOUT_UNIT_CHOICES, blank=True, null=True)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, db_index=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_approval_levels',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_approval_levels',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'ApprovalLevel'
        ordering = ['Level_No', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['ApprovalRule_Id', 'Level_No'],
                condition=models.Q(Is_Deleted=False),
                name='unique_approval_level_no_per_rule',
            ),
        ]

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'ApprovalLevel_Id', ApprovalLevel_I, *args, **kwargs)

    def __str__(self):
        return f"{self.ApprovalRule_Id_id} - L{self.Level_No} {self.Level_Name}"


class WorkflowInstance(models.Model):
    SOURCE_MODULE_CHOICES = (
        ('Procurement', 'Procurement'),
        ('Sales', 'Sales'),
        ('HR', 'HR'),
        ('Finance', 'Finance'),
        ('CRM', 'CRM'),
        ('Support', 'Support'),
        ('Projects', 'Projects'),
        ('Customer Management', 'Customer Management'),
        ('Partner', 'Partner'),
        ('Tenant', 'Tenant'),
    )
    WORKFLOW_STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Pending', 'Pending'),
        ('In Progress', 'In Progress'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Cancelled', 'Cancelled'),
        ('On Hold', 'On Hold'),
        ('Failed', 'Failed'),
    )

    WorkflowInstance_Id = models.CharField(max_length=50, unique=True, default=WorkflowInstance_I)
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.PROTECT,
        related_name='workflow_instances',
        blank=True,
        null=True,
    )
    WorkflowTemplate_Id = models.ForeignKey(
        WorkflowTemplate,
        on_delete=models.PROTECT,
        related_name='instances',
    )
    ApprovalRule_Id = models.ForeignKey(
        ApprovalRule,
        on_delete=models.PROTECT,
        related_name='instances',
        blank=True,
        null=True,
    )
    Instance_Name = models.CharField(max_length=250)
    Instance_Code = models.CharField(max_length=100, blank=True, null=True)
    Source_Module = models.CharField(max_length=50, choices=SOURCE_MODULE_CHOICES)
    Source_Record_Id = models.CharField(max_length=100, db_index=True)
    Source_Record_Display = models.CharField(max_length=250, blank=True, null=True)
    Template_Version = models.PositiveIntegerField(default=1)
    Current_Stage = models.ForeignKey(
        WorkflowStage,
        on_delete=models.SET_NULL,
        related_name='current_instances',
        blank=True,
        null=True,
    )
    Current_Stage_No = models.PositiveIntegerField(blank=True, null=True)
    Workflow_Status = models.CharField(max_length=30, choices=WORKFLOW_STATUS_CHOICES, default='Draft', db_index=True)
    Started_Date = models.DateTimeField(blank=True, null=True)
    Completed_Date = models.DateTimeField(blank=True, null=True)
    Rejected_Date = models.DateTimeField(blank=True, null=True)
    Cancelled_Date = models.DateTimeField(blank=True, null=True)
    Initiated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='initiated_workflow_instances',
        blank=True,
        null=True,
    )
    Remarks = models.TextField(blank=True, null=True)
    Context_Data = models.JSONField(default=dict, blank=True)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, db_index=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_workflow_instances',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_workflow_instances',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'WorkflowInstance'
        ordering = ['-id']
        indexes = [
            models.Index(fields=['Organization_Id', 'Workflow_Status'], name='wfi_org_status_idx'),
            models.Index(fields=['Source_Module', 'Source_Record_Id'], name='wfi_src_mod_rec_idx'),
        ]

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'WorkflowInstance_Id', WorkflowInstance_I, *args, **kwargs)

    def __str__(self):
        return f"{self.WorkflowInstance_Id} - {self.Instance_Name}"


class WorkflowInstanceStage(models.Model):
    STAGE_STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('In Progress', 'In Progress'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Skipped', 'Skipped'),
        ('Cancelled', 'Cancelled'),
        ('On Hold', 'On Hold'),
    )
    APPROVAL_DECISION_CHOICES = (
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Changes Requested', 'Changes Requested'),
    )

    WorkflowInstanceStage_Id = models.CharField(max_length=50, unique=True, default=WorkflowInstanceStage_I)
    WorkflowInstance_Id = models.ForeignKey(
        WorkflowInstance,
        on_delete=models.PROTECT,
        related_name='instance_stages',
    )
    WorkflowStage_Id = models.ForeignKey(
        WorkflowStage,
        on_delete=models.SET_NULL,
        related_name='instance_stages',
        blank=True,
        null=True,
    )
    Stage_Name = models.CharField(max_length=200)
    Stage_No = models.PositiveIntegerField()
    Stage_Status = models.CharField(max_length=30, choices=STAGE_STATUS_CHOICES, default='Pending', db_index=True)
    Assigned_To = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='assigned_workflow_instance_stages',
        blank=True,
        null=True,
    )
    Assigned_Role = models.CharField(max_length=150, blank=True, null=True)
    Started_Date = models.DateTimeField(blank=True, null=True)
    Due_Date = models.DateTimeField(blank=True, null=True)
    Completed_Date = models.DateTimeField(blank=True, null=True)
    Approval_Decision = models.CharField(max_length=30, choices=APPROVAL_DECISION_CHOICES, default='Pending')
    Remarks = models.TextField(blank=True, null=True)
    Stage_Snapshot = models.JSONField(default=dict, blank=True)
    Is_Active = models.BooleanField(default=True)
    Is_Deleted = models.BooleanField(default=False, db_index=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_workflow_instance_stages',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_workflow_instance_stages',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'WorkflowInstanceStage'
        ordering = ['Stage_No', 'id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'WorkflowInstanceStage_Id', WorkflowInstanceStage_I, *args, **kwargs)

    def __str__(self):
        return f"{self.WorkflowInstanceStage_Id} - {self.Stage_Name} ({self.Stage_Status})"


class WorkflowApprovalAction(models.Model):
    ACTION_TYPE_CHOICES = (
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Changes Requested', 'Changes Requested'),
        ('Delegated', 'Delegated'),
        ('Reassigned', 'Reassigned'),
        ('Cancelled', 'Cancelled'),
    )

    WorkflowApprovalAction_Id = models.CharField(max_length=50, unique=True, default=WorkflowApprovalAction_I)
    WorkflowInstance_Id = models.ForeignKey(
        WorkflowInstance,
        on_delete=models.PROTECT,
        related_name='approval_actions',
    )
    WorkflowInstanceStage_Id = models.ForeignKey(
        WorkflowInstanceStage,
        on_delete=models.PROTECT,
        related_name='approval_actions',
    )
    ApprovalLevel_Id = models.ForeignKey(
        ApprovalLevel,
        on_delete=models.SET_NULL,
        related_name='approval_actions',
        blank=True,
        null=True,
    )
    Approver_User = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='workflow_approval_actions',
        blank=True,
        null=True,
    )
    Action_Type = models.CharField(max_length=30, choices=ACTION_TYPE_CHOICES)
    Action_Date = models.DateTimeField(default=timezone.now)
    Remarks = models.TextField(blank=True, default='')
    Previous_Status = models.CharField(max_length=30)
    New_Status = models.CharField(max_length=30)
    Created_Date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'WorkflowApprovalAction'
        ordering = ['Action_Date', 'id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'WorkflowApprovalAction_Id', WorkflowApprovalAction_I, *args, **kwargs)

    def __str__(self):
        return f"{self.WorkflowApprovalAction_Id} - {self.Action_Type}"


# ==============================================================================
# Phase 2 Workflow Settings & Automation:
# SLAs & Escalations, Workflow Defaults, Task Defaults, Assignment Rules
# ==============================================================================

def SLAPolicy_I():
    return _generate_workflow_code(SLAPolicy, 'SLAPolicy_Id', 'SLA', 9)


def SLAEscalationLevel_I():
    return _generate_workflow_code(SLAEscalationLevel, 'SLAEscalationLevel_Id', 'SLE', 9)


def WorkflowDefault_I():
    return _generate_workflow_code(WorkflowDefault, 'WorkflowDefault_Id', 'WFD', 9)


def TaskDefault_I():
    return _generate_workflow_code(TaskDefault, 'TaskDefault_Id', 'TDF', 9)


def AutoTaskRule_I():
    return _generate_workflow_code(AutoTaskRule, 'AutoTaskRule_Id', 'ATR', 9)


def AssignmentRule_I():
    return _generate_workflow_code(AssignmentRule, 'AssignmentRule_Id', 'ASR', 9)


def SLARule_I():
    return _generate_workflow_code(SLARule, 'SLARule_Id', 'SLR', 9)


def SLABusinessHours_I():
    return _generate_workflow_code(SLABusinessHours, 'SLABusinessHours_Id', 'SBH', 9)


def SLAHoliday_I():
    return _generate_workflow_code(SLAHoliday, 'SLAHoliday_Id', 'SLH', 9)


class SLAPolicy(models.Model):
    PRIORITY_CHOICES = (
        ('Critical', 'Critical'),
        ('High', 'High'),
        ('Medium', 'Medium'),
        ('Low', 'Low'),
    )
    TIME_UNIT_CHOICES = (
        ('Minutes', 'Minutes'),
        ('Hours', 'Hours'),
        ('Days', 'Days'),
        ('Business Days', 'Business Days'),
    )
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
        ('Archived', 'Archived'),
    )

    SLAPolicy_Id = models.CharField(
        max_length=50,
        unique=True,
        default=SLAPolicy_I,
    )
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='sla_policies',
        blank=True,
        null=True,
    )
    Policy_Name = models.CharField(max_length=200)
    Policy_Code = models.CharField(max_length=100, blank=True, null=True)
    Module = models.CharField(max_length=100, blank=True, null=True)
    Applies_To = models.CharField(max_length=100, blank=True, null=True)
    Priority = models.CharField(max_length=30, choices=PRIORITY_CHOICES, default='Medium')
    Response_Time = models.PositiveIntegerField(default=30)
    Response_Unit = models.CharField(max_length=20, choices=TIME_UNIT_CHOICES, default='Minutes')
    Resolution_Time = models.PositiveIntegerField(default=4)
    Resolution_Unit = models.CharField(max_length=20, choices=TIME_UNIT_CHOICES, default='Hours')
    Business_Hours_Label = models.CharField(max_length=150, blank=True, null=True)
    Business_Hours_Id = models.ForeignKey(
        'CRMUserAdmin.Business_Hours',
        on_delete=models.SET_NULL,
        related_name='sla_policies',
        blank=True,
        null=True,
    )
    Role_Id = models.ForeignKey(
        'authapp.RoleMaster',
        on_delete=models.SET_NULL,
        related_name='sla_policies',
        blank=True,
        null=True,
    )
    Notify_On_SLA_Breach = models.BooleanField(default=True, blank=True, null=True)
    Notify_Before_Breach = models.BooleanField(default=True, blank=True, null=True)
    Warning_Minutes = models.PositiveIntegerField(default=15, blank=True, null=True)
    Auto_Escalate_On_Breach = models.BooleanField(default=True, blank=True, null=True)
    SLA_Compliance_Dashboard = models.BooleanField(default=True, blank=True, null=True)
    Include_SLA_In_Reports = models.BooleanField(default=True, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_sla_policy_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_sla_policy_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'SLAPolicy'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'SLAPolicy_Id', SLAPolicy_I, *args, **kwargs)

    def __str__(self):
        return self.Policy_Name or self.SLAPolicy_Id


class SLAEscalationLevel(models.Model):
    AFTER_BREACH_UNIT_CHOICES = (
        ('Minutes', 'Minutes'),
        ('Hours', 'Hours'),
        ('Days', 'Days'),
    )

    SLAEscalationLevel_Id = models.CharField(
        max_length=50,
        unique=True,
        default=SLAEscalationLevel_I,
    )
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='sla_escalation_levels',
        blank=True,
        null=True,
    )
    SLAPolicy_Id = models.ForeignKey(
        SLAPolicy,
        on_delete=models.CASCADE,
        related_name='escalation_levels',
    )
    Level_No = models.PositiveIntegerField(default=1)
    Level_Code = models.CharField(max_length=20, blank=True, null=True)
    Escalate_To_Role = models.CharField(max_length=150, blank=True, null=True)
    Escalate_To_User = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='sla_escalation_targets',
        blank=True,
        null=True,
    )
    After_Breach_Value = models.PositiveIntegerField(default=15)
    After_Breach_Unit = models.CharField(max_length=20, choices=AFTER_BREACH_UNIT_CHOICES, default='Minutes')
    Notify_Channels = models.JSONField(default=list, blank=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_sla_escalation_level_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_sla_escalation_level_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'SLAEscalationLevel'
        ordering = ['Level_No', '-id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'SLAEscalationLevel_Id', SLAEscalationLevel_I, *args, **kwargs)

    def __str__(self):
        return f"{self.SLAPolicy_Id_id} - {self.Level_Code or self.Level_No}"


class WorkflowDefault(models.Model):
    APPROVAL_MODE_CHOICES = (
        ('Sequential', 'Sequential'),
        ('Parallel', 'Parallel'),
        ('Conditional', 'Conditional'),
    )
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Published', 'Published'),
        ('Inactive', 'Inactive'),
    )

    WorkflowDefault_Id = models.CharField(
        max_length=50,
        unique=True,
        default=WorkflowDefault_I,
    )
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='workflow_defaults',
        blank=True,
        null=True,
    )
    Default_Workflow_Id = models.ForeignKey(
        WorkflowTemplate,
        on_delete=models.SET_NULL,
        related_name='default_configs',
        blank=True,
        null=True,
    )
    Fallback_Template_Id = models.ForeignKey(
        WorkflowTemplate,
        on_delete=models.SET_NULL,
        related_name='fallback_default_configs',
        blank=True,
        null=True,
    )
    Default_Assignee_Type = models.CharField(max_length=100, blank=True, null=True)
    Default_Assignee_Role = models.CharField(max_length=150, blank=True, null=True)
    Default_Assignee_User = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='default_workflow_assignee_set',
        blank=True,
        null=True,
    )
    Approval_Mode = models.CharField(max_length=30, choices=APPROVAL_MODE_CHOICES, default='Sequential')
    Auto_Start_Workflow = models.BooleanField(default=True, blank=True, null=True)
    Auto_Task_Creation = models.BooleanField(default=True, blank=True, null=True)
    Default_SLA_Id = models.ForeignKey(
        SLAPolicy,
        on_delete=models.SET_NULL,
        related_name='workflow_default_configs',
        blank=True,
        null=True,
    )
    Reminder_Before_Due_Value = models.PositiveIntegerField(default=1, blank=True, null=True)
    Reminder_Before_Due_Unit = models.CharField(max_length=20, blank=True, null=True)
    Escalation_After_Due = models.CharField(max_length=150, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Draft', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_workflow_default_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_workflow_default_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'WorkflowDefault'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'WorkflowDefault_Id', WorkflowDefault_I, *args, **kwargs)

    def __str__(self):
        return self.WorkflowDefault_Id


class TaskDefault(models.Model):
    PRIORITY_CHOICES = (
        ('Critical', 'Critical'),
        ('High', 'High'),
        ('Medium', 'Medium'),
        ('Normal', 'Normal'),
        ('Low', 'Low'),
    )
    DUE_UNIT_CHOICES = (
        ('Minutes', 'Minutes'),
        ('Hours', 'Hours'),
        ('Days', 'Days'),
        ('Business Days', 'Business Days'),
    )
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
        ('Archived', 'Archived'),
    )

    TaskDefault_Id = models.CharField(
        max_length=50,
        unique=True,
        default=TaskDefault_I,
    )
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='task_defaults',
        blank=True,
        null=True,
    )
    Task_Type = models.CharField(max_length=150)
    Task_Code = models.CharField(max_length=100, blank=True, null=True)
    Module = models.CharField(max_length=100, blank=True, null=True)
    Default_Owner_Type = models.CharField(max_length=100, blank=True, null=True)
    Default_Owner_Role = models.CharField(max_length=150, blank=True, null=True)
    Default_Owner_User = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='task_default_owner_set',
        blank=True,
        null=True,
    )
    Default_Priority = models.CharField(max_length=30, choices=PRIORITY_CHOICES, default='Medium')
    Default_Due_In = models.PositiveIntegerField(default=3, blank=True, null=True)
    Due_Unit = models.CharField(max_length=20, choices=DUE_UNIT_CHOICES, default='Days')
    SLA_Enabled = models.BooleanField(default=True, blank=True, null=True)
    SLA_Policy_Id = models.ForeignKey(
        SLAPolicy,
        on_delete=models.SET_NULL,
        related_name='task_defaults',
        blank=True,
        null=True,
    )
    Default_Status_Flow = models.JSONField(default=list, blank=True)
    Auto_Assign_On_Creation = models.BooleanField(default=True, blank=True, null=True)
    Allow_Task_Reassignment = models.BooleanField(default=True, blank=True, null=True)
    Time_Tracking = models.BooleanField(default=True, blank=True, null=True)
    Default_Reminder_Value = models.PositiveIntegerField(default=1, blank=True, null=True)
    Default_Reminder_Unit = models.CharField(max_length=20, blank=True, null=True)
    Auto_Close_Task = models.BooleanField(default=True, blank=True, null=True)
    Completion_Criteria = models.CharField(max_length=150, blank=True, null=True)
    Allow_Reopen = models.BooleanField(default=True, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_task_default_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_task_default_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'TaskDefault'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'TaskDefault_Id', TaskDefault_I, *args, **kwargs)

    def __str__(self):
        return self.Task_Type or self.TaskDefault_Id


class AutoTaskRule(models.Model):
    STATUS_CHOICES = TaskDefault.STATUS_CHOICES

    AutoTaskRule_Id = models.CharField(
        max_length=50,
        unique=True,
        default=AutoTaskRule_I,
    )
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='auto_task_rules',
        blank=True,
        null=True,
    )
    Rule_Name = models.CharField(max_length=200)
    Rule_Code = models.CharField(max_length=100, blank=True, null=True)
    Module = models.CharField(max_length=100, blank=True, null=True)
    Trigger_Event = models.CharField(max_length=150)
    Conditions = models.JSONField(default=list, blank=True)
    TaskDefault_Id = models.ForeignKey(
        TaskDefault,
        on_delete=models.SET_NULL,
        related_name='auto_task_rules',
        blank=True,
        null=True,
    )
    Task_To_Create = models.CharField(max_length=150, blank=True, null=True)
    Assign_To_Type = models.CharField(max_length=100, blank=True, null=True)
    Assign_To_Role = models.CharField(max_length=150, blank=True, null=True)
    Assign_To_User = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='auto_task_rule_assignees',
        blank=True,
        null=True,
    )
    Priority = models.CharField(max_length=30, choices=TaskDefault.PRIORITY_CHOICES, default='Medium')
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_auto_task_rule_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_auto_task_rule_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'AutoTaskRule'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'AutoTaskRule_Id', AutoTaskRule_I, *args, **kwargs)

    def __str__(self):
        return self.Rule_Name or self.AutoTaskRule_Id


class AssignmentRule(models.Model):
    ASSIGNMENT_TYPE_CHOICES = (
        ('Round Robin', 'Round Robin'),
        ('Load Balance', 'Load Balance'),
        ('Criteria-based', 'Criteria-based'),
    )
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
        ('Archived', 'Archived'),
    )

    AssignmentRule_Id = models.CharField(
        max_length=50,
        unique=True,
        default=AssignmentRule_I,
    )
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='assignment_rules',
        blank=True,
        null=True,
    )
    Rule_Name = models.CharField(max_length=200)
    Rule_Code = models.CharField(max_length=100, blank=True, null=True)
    Applies_To = models.CharField(max_length=100)
    Assignment_Type = models.CharField(max_length=30, choices=ASSIGNMENT_TYPE_CHOICES, default='Round Robin')
    Criteria = models.JSONField(default=list, blank=True)
    Criteria_Summary = models.CharField(max_length=250, blank=True, null=True)
    Assign_To_Team = models.CharField(max_length=150, blank=True, null=True)
    Assignee_Users = models.JSONField(default=list, blank=True)
    Fallback_Assignee_Role = models.CharField(max_length=150, blank=True, null=True)
    Fallback_User = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='assignment_rule_fallbacks',
        blank=True,
        null=True,
    )
    Last_Assigned_Index = models.IntegerField(default=-1, blank=True, null=True)
    Priority = models.PositiveIntegerField(default=1)
    Enable_Reassignment = models.BooleanField(default=True, blank=True, null=True)
    Consider_User_Workload = models.BooleanField(default=True, blank=True, null=True)
    Skip_Inactive_Users = models.BooleanField(default=True, blank=True, null=True)
    Notify_Assignee = models.BooleanField(default=True, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_assignment_rule_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_assignment_rule_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'AssignmentRule'
        ordering = ['Priority', '-id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'AssignmentRule_Id', AssignmentRule_I, *args, **kwargs)

    def __str__(self):
        return self.Rule_Name or self.AssignmentRule_Id


class SLABusinessHours(models.Model):
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    )

    SLABusinessHours_Id = models.CharField(
        max_length=50,
        unique=True,
        default=SLABusinessHours_I,
    )
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='sla_business_hours',
        blank=True,
        null=True,
    )
    Legacy_Business_Hours_Id = models.ForeignKey(
        'CRMUserAdmin.Business_Hours',
        on_delete=models.SET_NULL,
        related_name='sla_business_hours',
        blank=True,
        null=True,
    )
    Schedule_Name = models.CharField(max_length=200)
    Timezone = models.CharField(max_length=100, default='Asia/Kolkata')
    Weekly_Schedule = models.JSONField(default=list, blank=True)
    Is_24x7_Critical = models.BooleanField(default=True, blank=True, null=True)
    Is_Default = models.BooleanField(default=False, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_sla_business_hours_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_sla_business_hours_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'SLABusinessHours'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'SLABusinessHours_Id', SLABusinessHours_I, *args, **kwargs)

    def __str__(self):
        return self.Schedule_Name or self.SLABusinessHours_Id


class SLAHoliday(models.Model):
    SLAHoliday_Id = models.CharField(
        max_length=50,
        unique=True,
        default=SLAHoliday_I,
    )
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='sla_holidays',
        blank=True,
        null=True,
    )
    Business_Hours_Id = models.ForeignKey(
        SLABusinessHours,
        on_delete=models.SET_NULL,
        related_name='holidays',
        blank=True,
        null=True,
    )
    Holiday_Name = models.CharField(max_length=200)
    Holiday_Date = models.DateField()
    Region = models.CharField(max_length=150, default='India (All Tenants)', blank=True, null=True)
    Is_Recurring = models.BooleanField(default=False, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_sla_holiday_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_sla_holiday_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'SLAHoliday'
        ordering = ['Holiday_Date', '-id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'SLAHoliday_Id', SLAHoliday_I, *args, **kwargs)

    def __str__(self):
        return f"{self.Holiday_Name} ({self.Holiday_Date})"


class SLARule(models.Model):
    PRIORITY_CHOICES = (
        ('All', 'All'),
        ('Critical', 'Critical'),
        ('High', 'High'),
        ('Medium', 'Medium'),
        ('Low', 'Low'),
    )
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    )

    SLARule_Id = models.CharField(
        max_length=50,
        unique=True,
        default=SLARule_I,
    )
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='sla_rules',
        blank=True,
        null=True,
    )
    SLAPolicy_Id = models.ForeignKey(
        SLAPolicy,
        on_delete=models.CASCADE,
        related_name='sla_rules',
    )
    Business_Hours_Id = models.ForeignKey(
        SLABusinessHours,
        on_delete=models.SET_NULL,
        related_name='sla_rules',
        blank=True,
        null=True,
    )
    Rule_Name = models.CharField(max_length=200)
    Rule_Code = models.CharField(max_length=100, blank=True, null=True)
    Module = models.CharField(max_length=100, default='Support', blank=True, null=True)
    Applies_To = models.CharField(max_length=100, default='All Products', blank=True, null=True)
    Ticket_Category = models.CharField(max_length=150, blank=True, null=True)
    Priority = models.CharField(max_length=30, choices=PRIORITY_CHOICES, default='All')
    Conditions = models.JSONField(default=list, blank=True)
    Execution_Order = models.PositiveIntegerField(default=1)
    Stop_Processing_On_Match = models.BooleanField(default=False, blank=True, null=True)
    Description = models.TextField(blank=True, null=True)
    Status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active', blank=True, null=True)
    Is_Active = models.BooleanField(default=True, blank=True, null=True)
    Is_Deleted = models.BooleanField(default=False, blank=True, null=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='created_sla_rule_set',
        blank=True,
        null=True,
    )
    Created_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='updated_sla_rule_set',
        blank=True,
        null=True,
    )
    Updated_Date = models.DateTimeField(default=timezone.now, blank=True, null=True)

    class Meta:
        db_table = 'SLARule'
        ordering = ['Execution_Order', '-id']

    def save(self, *args, **kwargs):
        return _save_with_generated_id(self, super().save, 'SLARule_Id', SLARule_I, *args, **kwargs)

    def __str__(self):
        return self.Rule_Name or self.SLARule_Id

