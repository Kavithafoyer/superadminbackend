from django.urls import include, path
from rest_framework.routers import DefaultRouter

from sa_notifications.views import (
    ApprovalActionView,
    ApprovalInboxView,
    ApprovalSecureActionView,
    NotificationConditionViewSet,
    NotificationEventViewSet,
    NotificationFeedView,
    NotificationMarkAllReadView,
    NotificationMarkReadView,
    NotificationRecipientViewSet,
    NotificationTemplateViewSet,
    NotificationWorkflowViewSet,
)

app_name = 'sa_notifications'

router = DefaultRouter()
router.register(r'events', NotificationEventViewSet, basename='event')
router.register(r'workflows', NotificationWorkflowViewSet, basename='workflow')
router.register(r'conditions', NotificationConditionViewSet, basename='condition')
router.register(r'recipients', NotificationRecipientViewSet, basename='recipient')
router.register(r'templates', NotificationTemplateViewSet, basename='template')

urlpatterns = [
    path('approvals/', ApprovalInboxView.as_view(), name='approval-inbox'),
    path('approvals/action/', ApprovalActionView.as_view(), name='approval-action'),
    path('approvals/secure-action/', ApprovalSecureActionView.as_view(), name='approval-secure-action'),
    path('feed/', NotificationFeedView.as_view(), name='notification-feed'),
    path('feed/<int:pk>/read/', NotificationMarkReadView.as_view(), name='notification-mark-read'),
    path('feed/mark-all-read/', NotificationMarkAllReadView.as_view(), name='notification-mark-all-read'),
    path('', include('sa_notifications.workflow_urls')),
    path('', include(router.urls)),
]
