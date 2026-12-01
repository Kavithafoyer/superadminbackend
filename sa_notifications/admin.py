from django.contrib import admin

from sa_notifications.models import (
    ApprovalHistory,
    ApprovalRequest,
    Notification,
    NotificationCondition,
    NotificationEvent,
    NotificationLog,
    NotificationRecipient,
    NotificationTemplate,
    NotificationWorkflow,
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
