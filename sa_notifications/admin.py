from django.contrib import admin

from sa_notifications.models import (
    ApprovalHistory,
    ApprovalLevel,
    ApprovalRequest,
    ApprovalRule,
    Notification,
    NotificationCondition,
    NotificationEvent,
    NotificationLog,
    NotificationRecipient,
    NotificationTemplate,
    NotificationWorkflow,
    WorkflowApprovalAction,
    WorkflowInstance,
    WorkflowInstanceStage,
    WorkflowStage,
    WorkflowTemplate,
)

admin.site.register(NotificationEvent)
admin.site.register(NotificationWorkflow)
admin.site.register(NotificationCondition)
admin.site.register(NotificationRecipient)
admin.site.register(NotificationTemplate)
admin.site.register(ApprovalRequest)
admin.site.register(ApprovalHistory)
admin.site.register(Notification)
admin.site.register(NotificationLog)
admin.site.register(WorkflowTemplate)
admin.site.register(WorkflowStage)
admin.site.register(ApprovalRule)
admin.site.register(ApprovalLevel)
admin.site.register(WorkflowInstance)
admin.site.register(WorkflowInstanceStage)
admin.site.register(WorkflowApprovalAction)
