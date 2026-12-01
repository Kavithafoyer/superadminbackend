import asyncio
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.db import transaction
from django.template import Template
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from sa_notifications.models import (
    ApprovableMixin,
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
from sa_notifications.publishers import EventPublisher
from sa_notifications.routing import websocket_urlpatterns
from sa_notifications.services import NotificationService, TolerantContext
from sa_notifications.signals import approval_decision_recorded

User = get_user_model()

TEST_CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels.layers.InMemoryChannelLayer',
    }
}

TEST_SA_SETTINGS = {
    'EMAIL_ENABLED': True,
    'DEFAULT_FROM_EMAIL': 'noreply@example.com',
    'FRONTEND_APPROVAL_URL': '',
    'ASYNC_EMAIL': False,
    'CHANNEL_GROUP_PREFIX': 'sa_user_',
}


class ConditionAndTemplateTests(TestCase):
    """Tests condition evaluation operators and TolerantContext rendering."""

    def test_condition_operators_and_logical_chaining(self):
        service = NotificationService()
        event = NotificationEvent.objects.create(
            event_code='TEST_COND_EVENT',
            event_name='Test Condition Event',
            app_name='sa_notifications',
            model_name='NotificationEvent',
        )
        wf = NotificationWorkflow.objects.create(
            event=event,
            workflow_name='Condition Check WF',
            workflow_type='NOTIFICATION',
        )
        NotificationCondition.objects.create(
            workflow=wf,
            field_name='amount',
            operator='>=',
            value='100',
            logical_operator='AND',
            display_order=1,
        )
        NotificationCondition.objects.create(
            workflow=wf,
            field_name='amount',
            operator='<',
            value='500',
            logical_operator='AND',
            display_order=2,
        )
        NotificationCondition.objects.create(
            workflow=wf,
            field_name='tier',
            operator='!=',
            value='FREE',
            logical_operator='AND',
            display_order=3,
        )
        NotificationCondition.objects.create(
            workflow=wf,
            field_name='notes',
            operator='contains',
            value='urgent',
            logical_operator='OR',
            display_order=4,
        )

        self.assertTrue(
            service.evaluate_conditions(
                wf.conditions.all(),
                {'amount': Decimal('250.00'), 'tier': 'ENTERPRISE', 'notes': 'normal'},
            )
        )
        self.assertFalse(
            service.evaluate_conditions(
                wf.conditions.all(),
                {'amount': 50, 'tier': 'ENTERPRISE', 'notes': 'normal'},
            )
        )
        # OR condition overrides earlier false when notes contains 'urgent'
        self.assertTrue(
            service.evaluate_conditions(
                wf.conditions.all(),
                {'amount': 10, 'tier': 'FREE', 'notes': 'URGENT renewal'},
            )
        )

        eq_cond = NotificationCondition(field_name='status', operator='=', value='PAID')
        gt_cond = NotificationCondition(field_name='seats', operator='>', value='5')
        le_cond = NotificationCondition(field_name='seats', operator='<=', value='10')
        self.assertTrue(
            service.evaluate_conditions(
                [eq_cond, gt_cond, le_cond],
                {'status': 'paid', 'seats': 10},
            )
        )
        self.assertFalse(
            service.evaluate_conditions(
                [eq_cond, gt_cond, le_cond],
                {'status': 'paid', 'seats': 11},
            )
        )

    def test_tolerant_context_ignores_missing_keys(self):
        tpl = Template("Hello {{ user_name }}! Missing={{ missing_key.nested }} Done")
        rendered = tpl.render(TolerantContext({'user_name': 'Alice'}))
        self.assertEqual(rendered, "Hello Alice! Missing= Done")

    def test_approvable_mixin_and_target_field_updates(self):
        self.assertTrue(ApprovableMixin._meta.abstract)
        field_names = {f.name for f in ApprovableMixin._meta.get_fields()}
        self.assertIn('approvalflow', field_names)
        self.assertIn('approvalstatus', field_names)

        target = SimpleNamespace(approvalflow=False, approvalstatus='NEW', save=MagicMock())
        NotificationService()._update_target_approval_fields(
            target, approvalflow=True, approvalstatus='PENDING'
        )
        self.assertTrue(target.approvalflow)
        self.assertEqual(target.approvalstatus, 'PENDING')
        target.save.assert_called_once_with(update_fields=['approvalflow', 'approvalstatus'])


@override_settings(
    CHANNEL_LAYERS=TEST_CHANNEL_LAYERS,
    SA_NOTIFICATIONS=TEST_SA_SETTINGS,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class WorkflowAndApprovalFlowTests(TestCase):
    """Tests EventPublisher, multi-step approval flow, emails, signals, and REST APIs."""

    def setUp(self):
        self.superadmin = User.objects.create_user(
            username='sa_admin',
            email='sa_admin@example.com',
            password='Password123',
            UserType='SuperAdmin',
            is_staff=True,
        )
        self.approver1 = User.objects.create_user(
            username='approver_step1',
            email='step1@example.com',
            password='Password123',
            UserType='Admin',
        )
        self.approver2 = User.objects.create_user(
            username='approver_step2',
            email='step2@example.com',
            password='Password123',
            UserType='Admin',
        )
        self.observer = User.objects.create_user(
            username='observer_user',
            email='observer@example.com',
            password='Password123',
            UserType='User',
        )
        self.client = APIClient()

        self.event = NotificationEvent.objects.create(
            event_code='ACTIVATION_APPROVAL_REQUIRED',
            event_name='Activation Queue Approval',
            app_name='sa_notifications',
            model_name='NotificationEvent',
        )
        self.workflow = NotificationWorkflow.objects.create(
            event=self.event,
            workflow_name='Two-Step Activation Approval',
            workflow_type='APPROVAL',
            priority=1,
            stop_after_match=True,
        )
        NotificationCondition.objects.create(
            workflow=self.workflow,
            field_name='event_code',
            operator='=',
            value='TARGET_MODEL_ITEM',
            logical_operator='AND',
            display_order=1,
        )
        NotificationRecipient.objects.create(
            workflow=self.workflow,
            user=self.approver1,
            recipient_type='TO',
            step_number=1,
        )
        NotificationRecipient.objects.create(
            workflow=self.workflow,
            user=self.approver2,
            recipient_type='TO',
            step_number=2,
        )
        NotificationTemplate.objects.create(
            workflow=self.workflow,
            subject='Approval needed for {{ event_code }} (Step {{ current_step }})',
            body_template='<p>Review link: {{ approval_link }} | Missing={{ nonexistent }}</p>',
            html_enabled=True,
        )
        # Use another NotificationEvent row as the target ContentType object
        self.target_obj = NotificationEvent.objects.create(
            event_code='TARGET_MODEL_ITEM',
            event_name='Sample Target Item',
            app_name='CRMSuperAdmin',
            model_name='ActivationQueueRequest',
        )

    def test_event_publisher_creates_step1_cancels_prior_and_dispatches_mail_and_bell(self):
        ct = ContentType.objects.get_for_model(NotificationEvent)
        prior_req = ApprovalRequest.objects.create(
            workflow=self.workflow,
            content_type=ct,
            object_id=str(self.target_obj.pk),
            status='PENDING',
            current_step=1,
        )

        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            EventPublisher.publish(
                'ACTIVATION_APPROVAL_REQUIRED',
                self.target_obj,
                user=self.superadmin,
                extra_data={'amount': 2500},
            )

        prior_req.refresh_from_db()
        self.assertEqual(prior_req.status, 'CANCELLED')
        self.assertTrue(
            ApprovalHistory.objects.filter(request=prior_req, action='CANCELLED').exists()
        )

        active_reqs = ApprovalRequest.objects.filter(
            content_type=ct,
            object_id=str(self.target_obj.pk),
            status='PENDING',
        )
        self.assertEqual(active_reqs.count(), 1)
        req = active_reqs.first()
        self.assertEqual(req.current_step, 1)

        # Only Step 1 recipient is notified initially
        self.assertEqual(Notification.objects.filter(user=self.approver1).count(), 1)
        self.assertEqual(Notification.objects.filter(user=self.approver2).count(), 0)
        notif = Notification.objects.get(user=self.approver1)
        self.assertIn(str(req.secure_token), notif.link)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['step1@example.com'])
        self.assertEqual(NotificationLog.objects.filter(status='SENT').count(), 1)

    def test_multistep_approval_progression_signal_inbox_and_feed_endpoints(self):
        signal_calls = []

        def _signal_receiver(sender, **kwargs):
            signal_calls.append(kwargs)

        approval_decision_recorded.connect(_signal_receiver)
        try:
            with self.captureOnCommitCallbacks(execute=True):
                EventPublisher.publish(
                    'ACTIVATION_APPROVAL_REQUIRED',
                    self.target_obj,
                    user=self.superadmin,
                )

            req = ApprovalRequest.objects.get(status='PENDING')

            # Inbox for Step 1 approver shows the request; Step 2 approver sees none yet
            self.client.force_authenticate(user=self.approver2)
            resp_step2_inbox = self.client.get('/api/sa/notifications/approvals/')
            self.assertEqual(resp_step2_inbox.status_code, status.HTTP_200_OK)
            self.assertEqual(len(resp_step2_inbox.data['results']), 0)

            # Non-current-step recipient cannot approve Step 1
            resp_forbidden = self.client.post(
                '/api/sa/notifications/approvals/action/',
                {'request_id': req.pk, 'action': 'APPROVE', 'comments': 'Premature'},
                format='json',
            )
            self.assertEqual(resp_forbidden.status_code, status.HTTP_403_FORBIDDEN)

            # Step 1 approver approves -> advances to Step 2, signal NOT fired yet
            self.client.force_authenticate(user=self.approver1)
            resp_inbox1 = self.client.get('/api/sa/notifications/approvals/')
            self.assertEqual(len(resp_inbox1.data['results']), 1)

            resp_step1 = self.client.post(
                '/api/sa/notifications/approvals/action/',
                {'request_id': req.pk, 'action': 'APPROVE', 'comments': 'Step 1 ok'},
                format='json',
            )
            self.assertEqual(resp_step1.status_code, status.HTTP_200_OK)
            req.refresh_from_db()
            self.assertEqual(req.status, 'PENDING')
            self.assertEqual(req.current_step, 2)
            self.assertEqual(len(signal_calls), 0)
            self.assertEqual(Notification.objects.filter(user=self.approver2).count(), 1)

            # Step 2 approves via secure-action token endpoint -> final APPROVED + signal fired
            resp_secure = self.client.post(
                '/api/sa/notifications/approvals/secure-action/',
                {
                    'token': str(req.secure_token),
                    'action': 'APPROVE',
                    'comments': 'Final token approval',
                    'recipient_user_id': self.approver2.pk,
                },
                format='json',
            )
            self.assertEqual(resp_secure.status_code, status.HTTP_200_OK)
            req.refresh_from_db()
            self.assertEqual(req.status, 'APPROVED')
            self.assertEqual(len(signal_calls), 1)
            self.assertEqual(signal_calls[0]['decision'], 'APPROVED')
            self.assertEqual(signal_calls[0]['approval_request'].pk, req.pk)
            self.assertEqual(req.history.count(), 2)

            # Bell feed endpoints for approver1
            self.client.force_authenticate(user=self.approver1)
            feed_resp = self.client.get('/api/sa/notifications/feed/')
            self.assertEqual(feed_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(feed_resp.data['unread_count'], 1)
            notif_id = feed_resp.data['results'][0]['id']

            read_resp = self.client.patch(f'/api/sa/notifications/feed/{notif_id}/read/')
            self.assertEqual(read_resp.status_code, status.HTTP_200_OK)
            self.assertTrue(read_resp.data['data']['is_read'])

            Notification.objects.create(
                user=self.approver1,
                title='Extra bell item',
                message='Test unread item',
            )
            mark_all_resp = self.client.post('/api/sa/notifications/feed/mark-all-read/')
            self.assertEqual(mark_all_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(mark_all_resp.data['marked_read'], 1)
        finally:
            approval_decision_recorded.disconnect(_signal_receiver)

    def test_step1_rejection_marks_rejected_and_emits_signal(self):
        signal_calls = []

        def _signal_receiver(sender, **kwargs):
            signal_calls.append(kwargs)

        approval_decision_recorded.connect(_signal_receiver)
        try:
            with self.captureOnCommitCallbacks(execute=True):
                EventPublisher.publish('ACTIVATION_APPROVAL_REQUIRED', self.target_obj)

            req = ApprovalRequest.objects.get(status='PENDING')
            self.client.force_authenticate(user=self.approver1)
            resp = self.client.post(
                '/api/sa/notifications/approvals/action/',
                {'request_id': req.pk, 'action': 'REJECT', 'comments': 'Invalid invoice'},
                format='json',
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            req.refresh_from_db()
            self.assertEqual(req.status, 'REJECTED')
            self.assertEqual(len(signal_calls), 1)
            self.assertEqual(signal_calls[0]['decision'], 'REJECTED')
        finally:
            approval_decision_recorded.disconnect(_signal_receiver)

    def test_superadmin_crud_permissions(self):
        self.client.force_authenticate(user=self.observer)
        denied = self.client.get('/api/sa/notifications/events/')
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.superadmin)
        allowed = self.client.get('/api/sa/notifications/events/')
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)


@override_settings(CHANNEL_LAYERS=TEST_CHANNEL_LAYERS)
class WebSocketConsumerTests(TransactionTestCase):
    """Tests WebSocket auth, ping/pong keepalive, and live notification pushes."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='ws_user',
            email='ws_user@example.com',
            password='Password123',
            UserType='SuperAdmin',
        )
        self.application = URLRouter(websocket_urlpatterns)

    def test_websocket_rejects_anonymous_and_accepts_jwt_with_ping_and_push(self):
        token = str(AccessToken.for_user(self.user))

        async def _run():
            # Unauthenticated connection is closed
            anon_comm = WebsocketCommunicator(self.application, '/ws/sa/notifications/')
            connected, close_code = await anon_comm.connect()
            self.assertFalse(connected)

            # JWT authenticated connection works
            auth_comm = WebsocketCommunicator(
                self.application,
                f'/ws/sa/notifications/?token={token}',
            )
            connected, _ = await auth_comm.connect()
            self.assertTrue(connected)

            await auth_comm.send_to(text_data='ping')
            pong_resp = await auth_comm.receive_json_from()
            self.assertEqual(pong_resp, {'type': 'pong'})

            await auth_comm.send_json_to({'type': 'ping'})
            pong_json_resp = await auth_comm.receive_json_from()
            self.assertEqual(pong_json_resp, {'type': 'pong'})

            channel_layer = get_channel_layer()
            await channel_layer.group_send(
                f'sa_user_{self.user.pk}',
                {
                    'type': 'sa_notification',
                    'payload': {'id': 99, 'title': 'Live Alert'},
                },
            )
            pushed = await auth_comm.receive_json_from()
            self.assertEqual(pushed['type'], 'notification')
            self.assertEqual(pushed['data']['title'], 'Live Alert')

            await auth_comm.disconnect()

            # Session-authenticated scope['user'] fallback also works
            session_comm = WebsocketCommunicator(self.application, '/ws/sa/notifications/')
            session_comm.scope['user'] = self.user
            connected_session, _ = await session_comm.connect()
            self.assertTrue(connected_session)
            await session_comm.disconnect()

        asyncio.run(_run())
