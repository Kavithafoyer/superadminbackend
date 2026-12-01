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
    event_code = models.CharField(max_length=100, unique=True, db_index=True)
    event_name = models.CharField(max_length=255)
    app_name = models.CharField(max_length=100)
    model_name = models.CharField(max_length=100)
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

    workflow = models.ForeignKey(
        NotificationWorkflow,
        on_delete=models.CASCADE,
        related_name='recipients',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sa_notification_recipients',
    )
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
        return f"{self.workflow_id} Step {self.step_number} -> {self.user_id} ({self.recipient_type})"


class NotificationTemplate(models.Model):
    workflow = models.OneToOneField(
        NotificationWorkflow,
        on_delete=models.CASCADE,
        related_name='template',
    )
    subject = models.CharField(max_length=255)
    body_template = models.TextField()
    html_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'sa_notification_template'

    def __str__(self):
        return f"Template for {self.workflow_id}: {self.subject}"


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
