from rest_framework import serializers

from sa_notifications.models import (
    ApprovalHistory,
    ApprovalLevel,
    ApprovalRequest,
    ApprovalRule,
    AssignmentRule,
    AutoTaskRule,
    Notification,
    NotificationCondition,
    NotificationEvent,
    NotificationLog,
    NotificationRecipient,
    NotificationTemplate,
    NotificationWorkflow,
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


class NotificationEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationEvent
        fields = '__all__'


class NotificationConditionSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationCondition
        fields = '__all__'


class NotificationRecipientSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True, default=None)
    email = serializers.EmailField(source='user.email', read_only=True, default=None)
    role_name = serializers.CharField(source='role.Role_Name', read_only=True, default=None)

    class Meta:
        model = NotificationRecipient
        fields = '__all__'


class NotificationTemplateSerializer(serializers.ModelSerializer):
    event_code = serializers.CharField(source='event.event_code', read_only=True, default=None)
    event_name = serializers.CharField(source='event.event_name', read_only=True, default=None)
    recipients = NotificationRecipientSerializer(many=True, read_only=True)

    class Meta:
        model = NotificationTemplate
        fields = '__all__'

    def _extract_recipients(self, data):
        if not hasattr(data, 'get'):
            return None
        if 'recipients' in data and isinstance(data.get('recipients'), list):
            return data.get('recipients')
        if 'recipient_ids' in data and isinstance(data.get('recipient_ids'), list):
            return [{'user': uid} for uid in data.get('recipient_ids') if uid not in (None, '')]
        return None

    def _sync_recipients(self, template_obj, raw_recipients):
        if raw_recipients is None:
            return
        template_obj.recipients.all().delete()
        for idx, rec in enumerate(raw_recipients, start=1):
            payload = dict(rec) if isinstance(rec, dict) else {'user': rec}
            payload['template'] = template_obj.pk
            if template_obj.event_id and not payload.get('event'):
                payload['event'] = template_obj.event_id
            payload.setdefault('recipient_type', 'TO')
            payload.setdefault('step_number', idx)
            payload.setdefault('is_active', True)
            rec_ser = NotificationRecipientSerializer(data=payload)
            rec_ser.is_valid(raise_exception=True)
            rec_ser.save()

    def create(self, validated_data):
        raw_recipients = self._extract_recipients(getattr(self, 'initial_data', {}))
        instance = super().create(validated_data)
        self._sync_recipients(instance, raw_recipients)
        return instance

    def update(self, instance, validated_data):
        raw_recipients = self._extract_recipients(getattr(self, 'initial_data', {}))
        instance = super().update(instance, validated_data)
        self._sync_recipients(instance, raw_recipients)
        return instance


class NotificationWorkflowSerializer(serializers.ModelSerializer):
    event_code = serializers.CharField(source='event.event_code', read_only=True)
    conditions = NotificationConditionSerializer(many=True, read_only=True)
    recipients = NotificationRecipientSerializer(many=True, read_only=True)
    template = NotificationTemplateSerializer(read_only=True)

    class Meta:
        model = NotificationWorkflow
        fields = '__all__'


class ApprovalHistorySerializer(serializers.ModelSerializer):
    approver_username = serializers.CharField(source='approver.username', read_only=True)

    class Meta:
        model = ApprovalHistory
        fields = '__all__'


class ApprovalRequestSerializer(serializers.ModelSerializer):
    workflow_name = serializers.CharField(source='workflow.workflow_name', read_only=True)
    event_code = serializers.CharField(source='workflow.event.event_code', read_only=True)
    content_type_label = serializers.SerializerMethodField()
    history = ApprovalHistorySerializer(many=True, read_only=True)

    class Meta:
        model = ApprovalRequest
        fields = '__all__'

    def get_content_type_label(self, obj):
        return f"{obj.content_type.app_label}.{obj.content_type.model}" if obj.content_type_id else ''


class ApprovalActionSerializer(serializers.Serializer):
    request_id = serializers.IntegerField(required=False)
    id = serializers.IntegerField(required=False)
    action = serializers.CharField()
    comments = serializers.CharField(required=False, allow_blank=True, default='')

    def validate(self, attrs):
        req_id = attrs.get('request_id') or attrs.get('id')
        if not req_id:
            raise serializers.ValidationError({'request_id': 'request_id is required.'})
        attrs['resolved_request_id'] = req_id
        return attrs


class ApprovalSecureActionSerializer(serializers.Serializer):
    token = serializers.UUIDField(required=False)
    secure_token = serializers.UUIDField(required=False)
    action = serializers.CharField()
    comments = serializers.CharField(required=False, allow_blank=True, default='')
    recipient_user_id = serializers.IntegerField(required=False, allow_null=True)

    def validate(self, attrs):
        tok = attrs.get('token') or attrs.get('secure_token')
        if not tok:
            raise serializers.ValidationError({'token': 'token is required.'})
        attrs['resolved_token'] = tok
        return attrs


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = '__all__'


class NotificationLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationLog
        fields = '__all__'


# ==============================================================================
# Workflow Management & Automation Serializers (Phase 1 & Phase 2)
# ==============================================================================

class WorkflowTemplateSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowTemplate
        fields = '__all__'


class WorkflowTemplateSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowTemplate
        fields = '__all__'
        depth = 1


class WorkflowStageSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowStage
        fields = '__all__'


class WorkflowStageSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowStage
        fields = '__all__'
        depth = 1


class ApprovalRuleSerializer(serializers.ModelSerializer):

    class Meta:
        model = ApprovalRule
        fields = '__all__'


class ApprovalRuleSerializers(serializers.ModelSerializer):

    class Meta:
        model = ApprovalRule
        fields = '__all__'
        depth = 1


class ApprovalLevelSerializer(serializers.ModelSerializer):

    class Meta:
        model = ApprovalLevel
        fields = '__all__'


class ApprovalLevelSerializers(serializers.ModelSerializer):

    class Meta:
        model = ApprovalLevel
        fields = '__all__'
        depth = 1


class WorkflowInstanceSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowInstance
        fields = '__all__'


class WorkflowInstanceSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowInstance
        fields = '__all__'
        depth = 1


class WorkflowInstanceStageSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowInstanceStage
        fields = '__all__'


class WorkflowInstanceStageSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowInstanceStage
        fields = '__all__'
        depth = 1


class WorkflowApprovalActionSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowApprovalAction
        fields = '__all__'


class WorkflowApprovalActionSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowApprovalAction
        fields = '__all__'
        depth = 1


class SLAPolicySerializer(serializers.ModelSerializer):

    class Meta:
        model = SLAPolicy
        fields = '__all__'


class SLAPolicySerializers(serializers.ModelSerializer):

    class Meta:
        model = SLAPolicy
        fields = '__all__'
        depth = 1


class SLAEscalationLevelSerializer(serializers.ModelSerializer):

    class Meta:
        model = SLAEscalationLevel
        fields = '__all__'


class SLAEscalationLevelSerializers(serializers.ModelSerializer):

    class Meta:
        model = SLAEscalationLevel
        fields = '__all__'
        depth = 1


class WorkflowDefaultSerializer(serializers.ModelSerializer):

    class Meta:
        model = WorkflowDefault
        fields = '__all__'


class WorkflowDefaultSerializers(serializers.ModelSerializer):

    class Meta:
        model = WorkflowDefault
        fields = '__all__'
        depth = 1


class TaskDefaultSerializer(serializers.ModelSerializer):

    class Meta:
        model = TaskDefault
        fields = '__all__'


class TaskDefaultSerializers(serializers.ModelSerializer):

    class Meta:
        model = TaskDefault
        fields = '__all__'
        depth = 1


class AutoTaskRuleSerializer(serializers.ModelSerializer):

    class Meta:
        model = AutoTaskRule
        fields = '__all__'


class AutoTaskRuleSerializers(serializers.ModelSerializer):

    class Meta:
        model = AutoTaskRule
        fields = '__all__'
        depth = 1


class AssignmentRuleSerializer(serializers.ModelSerializer):

    class Meta:
        model = AssignmentRule
        fields = '__all__'


class AssignmentRuleSerializers(serializers.ModelSerializer):

    class Meta:
        model = AssignmentRule
        fields = '__all__'
        depth = 1


class SLABusinessHoursSerializer(serializers.ModelSerializer):

    class Meta:
        model = SLABusinessHours
        fields = '__all__'


class SLABusinessHoursSerializers(serializers.ModelSerializer):

    class Meta:
        model = SLABusinessHours
        fields = '__all__'
        depth = 1


class SLAHolidaySerializer(serializers.ModelSerializer):

    class Meta:
        model = SLAHoliday
        fields = '__all__'


class SLAHolidaySerializers(serializers.ModelSerializer):

    class Meta:
        model = SLAHoliday
        fields = '__all__'
        depth = 1


class SLARuleSerializer(serializers.ModelSerializer):

    class Meta:
        model = SLARule
        fields = '__all__'


class SLARuleSerializers(serializers.ModelSerializer):

    class Meta:
        model = SLARule
        fields = '__all__'
        depth = 1
