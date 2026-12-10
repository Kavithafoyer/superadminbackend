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


class NotificationEventViewSet(_SuperAdminModelViewSet):
    queryset = NotificationEvent.objects.all()
    serializer_class = NotificationEventSerializer


class NotificationWorkflowViewSet(_SuperAdminModelViewSet):
    queryset = NotificationWorkflow.objects.select_related('event', 'template').prefetch_related('conditions', 'recipients__user')
    serializer_class = NotificationWorkflowSerializer


class NotificationConditionViewSet(_SuperAdminModelViewSet):
    queryset = NotificationCondition.objects.select_related('workflow')
    serializer_class = NotificationConditionSerializer


class NotificationRecipientViewSet(_SuperAdminModelViewSet):
    queryset = NotificationRecipient.objects.select_related('workflow', 'user')
    serializer_class = NotificationRecipientSerializer


class NotificationTemplateViewSet(_SuperAdminModelViewSet):
    queryset = NotificationTemplate.objects.select_related('workflow')
    serializer_class = NotificationTemplateSerializer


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


from sa_notifications.workflow_views import (  # noqa: E402, F401
    ApprovalLevelBulkSave,
    ApprovalLevelCRUD,
    ApprovalLevelExportAPI,
    ApprovalLevelFilter,
    ApprovalLevelListwithPagination,
    ApprovalLevelReorder,
    ApprovalLevelSearch,
    ApprovalLevellistwithoutpaginaton,
    ApprovalRuleActivate,
    ApprovalRuleCRUD,
    ApprovalRuleDeactivate,
    ApprovalRuleExportAPI,
    ApprovalRuleFilter,
    ApprovalRuleListwithPagination,
    ApprovalRuleSearch,
    ApprovalRulelistwithoutpaginaton,
    WorkflowApprovalActionCRUD,
    WorkflowApprovalActionExportAPI,
    WorkflowApprovalActionFilter,
    WorkflowApprovalActionListwithPagination,
    WorkflowApprovalActionSearch,
    WorkflowApprovalActionlistwithoutpaginaton,
    WorkflowInstanceApprove,
    WorkflowInstanceCRUD,
    WorkflowInstanceCancel,
    WorkflowInstanceDelegate,
    WorkflowInstanceExportAPI,
    WorkflowInstanceFilter,
    WorkflowInstanceHold,
    WorkflowInstanceListwithPagination,
    WorkflowInstanceMyInitiated,
    WorkflowInstanceMyPendingApprovals,
    WorkflowInstanceReassign,
    WorkflowInstanceReject,
    WorkflowInstanceRequestChanges,
    WorkflowInstanceResume,
    WorkflowInstanceSearch,
    WorkflowInstanceStageCRUD,
    WorkflowInstanceStageExportAPI,
    WorkflowInstanceStageFilter,
    WorkflowInstanceStageListwithPagination,
    WorkflowInstanceStageSearch,
    WorkflowInstanceStagelistwithoutpaginaton,
    WorkflowInstanceStart,
    WorkflowInstancelistwithoutpaginaton,
    WorkflowStageBulkSave,
    WorkflowStageCRUD,
    WorkflowStageExportAPI,
    WorkflowStageFilter,
    WorkflowStageListwithPagination,
    WorkflowStageReorder,
    WorkflowStageSearch,
    WorkflowStagelistwithoutpaginaton,
    WorkflowTemplateActivate,
    WorkflowTemplateArchive,
    WorkflowTemplateCRUD,
    WorkflowTemplateDeactivate,
    WorkflowTemplateDuplicate,
    WorkflowTemplateExportAPI,
    WorkflowTemplateFilter,
    WorkflowTemplateListwithPagination,
    WorkflowTemplateSearch,
    WorkflowTemplatelistwithoutpaginaton,
)
