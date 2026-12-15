import logging
import threading
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template import Context, Template
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

from sa_notifications.models import (
    ApprovalHistory,
    ApprovalRequest,
    Notification,
    NotificationEvent,
    NotificationLog,
    NotificationRecipient,
    NotificationWorkflow,
)
from sa_notifications.signals import approval_decision_recorded

KNOWLEDGE_BASE_APPROVAL_EVENT = "knowledge_base.approval_submitted"

try:
    from asgiref.sync import async_to_sync
    from channels.layers import get_channel_layer
except ImportError:  # pragma: no cover - optional if channels is not installed
    async_to_sync = None
    get_channel_layer = None

logger = logging.getLogger(__name__)


class _SilentMissing(str):
    """Empty string placeholder supporting chained attribute/index lookups."""

    def __new__(cls):
        return super().__new__(cls, '')

    def __getattr__(self, name):
        if name.startswith('__') and name.endswith('__'):
            raise AttributeError(name)
        return self

    def __html__(self):
        return ''

    def __getitem__(self, _key):
        return self

    def __bool__(self):
        return False


class TolerantContext(Context):
    """Template Context returning empty silent values when keys are absent."""

    def __getitem__(self, key):
        try:
            return super().__getitem__(key)
        except KeyError:
            return _SilentMissing()

    def get(self, key, otherwise=None):
        val = super().get(key, None)
        if val is None:
            return _SilentMissing() if otherwise is None else otherwise
        return val


def _get_sa_config():
    defaults = {
        'EMAIL_ENABLED': True,
        'DEFAULT_FROM_EMAIL': getattr(settings, 'EMAIL_HOST_USER', 'noreply@localhost'),
        'FRONTEND_APPROVAL_URL': '',
        'ASYNC_EMAIL': True,
        'CHANNEL_GROUP_PREFIX': 'sa_user_',
    }
    user_cfg = getattr(settings, 'SA_NOTIFICATIONS', {}) or {}
    defaults.update(user_cfg)
    return defaults


def _coerce_number(val):
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float, Decimal)):
        return Decimal(str(val))
    try:
        return Decimal(str(val).strip())
    except (InvalidOperation, ValueError, TypeError):
        return None


def _resolve_field_value(context_data, field_name):
    if not context_data or not field_name:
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


def _evaluate_single_condition(condition, context_data):
    actual = _resolve_field_value(context_data, condition.field_name)
    expected = condition.value
    op = condition.operator

    if op == 'contains':
        if actual is None:
            return False
        return str(expected).lower() in str(actual).lower()

    num_actual = _coerce_number(actual)
    num_expected = _coerce_number(expected)
    if num_actual is not None and num_expected is not None:
        if op == '=':
            return num_actual == num_expected
        if op == '!=':
            return num_actual != num_expected
        if op == '>':
            return num_actual > num_expected
        if op == '<':
            return num_actual < num_expected
        if op == '>=':
            return num_actual >= num_expected
        if op == '<=':
            return num_actual <= num_expected

    if isinstance(actual, bool) or str(expected).strip().lower() in ('true', 'false'):
        bool_actual = actual if isinstance(actual, bool) else str(actual).strip().lower() == 'true'
        bool_expected = str(expected).strip().lower() == 'true'
        if op == '=':
            return bool_actual == bool_expected
        if op == '!=':
            return bool_actual != bool_expected

    str_actual = '' if actual is None else str(actual).strip()
    str_expected = '' if expected is None else str(expected).strip()
    if op == '=':
        return str_actual.lower() == str_expected.lower()
    if op == '!=':
        return str_actual.lower() != str_expected.lower()
    if op == '>':
        return str_actual > str_expected
    if op == '<':
        return str_actual < str_expected
    if op == '>=':
        return str_actual >= str_expected
    if op == '<=':
        return str_actual <= str_expected
    return False


def _send_email_log_entry(log_id, subject, body, html_enabled, from_email, to_emails, cc_emails, bcc_emails):
    try:
        plain_body = strip_tags(body) if html_enabled else body
        msg = EmailMultiAlternatives(
            subject=subject,
            body=plain_body,
            from_email=from_email,
            to=to_emails,
            cc=cc_emails or None,
            bcc=bcc_emails or None,
        )
        if html_enabled:
            msg.attach_alternative(body, 'text/html')
        msg.send(fail_silently=False)
        NotificationLog.objects.filter(pk=log_id).update(
            status='SENT',
            sent_at=timezone.now(),
            error_message='',
        )
    except Exception as exc:  # pragma: no cover - network/SMTP failure path
        logger.warning("SA notification email send failed (log=%s): %s", log_id, exc)
        NotificationLog.objects.filter(pk=log_id).update(
            status='FAILED',
            error_message=str(exc),
        )


class NotificationService:
    """Evaluates workflows, dispatches notifications, and manages multi-step approvals."""

    def evaluate_conditions(self, conditions, context_data):
        cond_list = list(conditions)
        if not cond_list:
            return True

        result = _evaluate_single_condition(cond_list[0], context_data)
        for cond in cond_list[1:]:
            matched = _evaluate_single_condition(cond, context_data)
            if (cond.logical_operator or 'AND').upper() == 'OR':
                result = result or matched
            else:
                result = result and matched
        return bool(result)

    def render_template(self, workflow, context_data):
        template_obj = getattr(workflow, 'template', None)
        if template_obj is None:
            return (
                workflow.workflow_name,
                f"Notification triggered for {workflow.event.event_name}",
                False,
            )
        ctx = TolerantContext(context_data)
        subject = Template(template_obj.subject or workflow.workflow_name).render(ctx).strip()
        body = Template(template_obj.body_template or '').render(ctx)
        return subject or workflow.workflow_name, body, bool(template_obj.html_enabled)

    def build_approval_link(self, approval_request):
        path = reverse('sa_notifications:approval-secure-action')
        cfg = _get_sa_config()
        base = (cfg.get('FRONTEND_APPROVAL_URL') or '').rstrip('/')
        if base:
            return f"{base}?token={approval_request.secure_token}"
        return f"{path}?token={approval_request.secure_token}"

    def _update_target_approval_fields(self, instance, *, approvalflow=None, approvalstatus=None):
        if instance is None:
            return
        update_fields = []
        if approvalflow is not None and hasattr(instance, 'approvalflow'):
            setattr(instance, 'approvalflow', approvalflow)
            update_fields.append('approvalflow')
        if approvalstatus is not None and hasattr(instance, 'approvalstatus'):
            setattr(instance, 'approvalstatus', approvalstatus)
            update_fields.append('approvalstatus')
        if update_fields:
            instance.save(update_fields=update_fields)

    def _send_websocket_notification(self, user_id, payload):
        if get_channel_layer is None or async_to_sync is None:
            return
        try:
            channel_layer = get_channel_layer()
            if channel_layer is None:
                return
            cfg = _get_sa_config()
            group_name = f"{cfg['CHANNEL_GROUP_PREFIX']}{user_id}"
            async_to_sync(channel_layer.group_send)(
                group_name,
                {
                    'type': 'sa_notification',
                    'payload': payload,
                },
            )
        except Exception as exc:
            logger.warning("SA WebSocket dispatch failed for user %s: %s", user_id, exc)

    def _dispatch_to_recipients(self, workflow, recipients, subject, body, html_enabled, link='', approval_request=None, extra_payload=None):
        cfg = _get_sa_config()
        plain_message = strip_tags(body) if html_enabled else body

        to_emails, cc_emails, bcc_emails = [], [], []
        notified_users = set()

        for rec in recipients:
            user = rec.user
            if user.pk not in notified_users:
                notified_users.add(user.pk)
                notif = Notification.objects.create(
                    user=user,
                    workflow=workflow,
                    approval_request=approval_request,
                    title=subject,
                    message=plain_message,
                    link=link,
                    payload={
                        'event_code': workflow.event.event_code,
                        'workflow_id': workflow.pk,
                        'workflow_type': workflow.workflow_type,
                        'approval_request_id': approval_request.pk if approval_request else None,
                        'current_step': approval_request.current_step if approval_request else None,
                        **(extra_payload or {}),
                    },
                )
                self._send_websocket_notification(
                    user.pk,
                    {
                        'id': notif.pk,
                        'title': notif.title,
                        'message': notif.message,
                        'link': notif.link,
                        'is_read': notif.is_read,
                        'created_at': notif.created_at.isoformat(),
                        'payload': notif.payload,
                    },
                )

            email = (getattr(user, 'email', '') or '').strip()
            if not email:
                continue
            if rec.recipient_type == 'CC':
                cc_emails.append(email)
            elif rec.recipient_type == 'BCC':
                bcc_emails.append(email)
            else:
                to_emails.append(email)

        if not (to_emails or cc_emails or bcc_emails):
            return

        email_targets = [
            ('TO', e) for e in to_emails
        ] + [
            ('CC', e) for e in cc_emails
        ] + [
            ('BCC', e) for e in bcc_emails
        ]

        if not cfg.get('EMAIL_ENABLED', True):
            for r_type, addr in email_targets:
                NotificationLog.objects.create(
                    workflow=workflow,
                    event_code=workflow.event.event_code,
                    recipient_email=addr,
                    recipient_type=r_type,
                    subject=subject,
                    body=body,
                    status='SKIPPED',
                )
            return

        from_email = cfg.get('DEFAULT_FROM_EMAIL') or getattr(settings, 'EMAIL_HOST_USER', 'noreply@localhost')
        created_logs = []
        for r_type, addr in email_targets:
            log_row = NotificationLog.objects.create(
                workflow=workflow,
                event_code=workflow.event.event_code,
                recipient_email=addr,
                recipient_type=r_type,
                subject=subject,
                body=body,
                status='PENDING',
            )
            created_logs.append(log_row)

        for log_row in created_logs:
            send_args = (
                log_row.pk,
                subject,
                body,
                html_enabled,
                from_email,
                [log_row.recipient_email] if log_row.recipient_type == 'TO' else [],
                [log_row.recipient_email] if log_row.recipient_type == 'CC' else [],
                [log_row.recipient_email] if log_row.recipient_type == 'BCC' else [],
            )
            if cfg.get('ASYNC_EMAIL', True):
                threading.Thread(target=_send_email_log_entry, args=send_args, daemon=True).start()
            else:
                _send_email_log_entry(*send_args)

    def _resolve_target_object(self, content_type_id, object_id, context_data):
        ct = None
        if content_type_id:
            ct = ContentType.objects.filter(pk=content_type_id).first()
        elif context_data.get('app_label') and context_data.get('model_name'):
            ct = ContentType.objects.filter(
                app_label=context_data['app_label'],
                model=str(context_data['model_name']).lower(),
            ).first()
        obj = None
        if ct and object_id is not None:
            model_cls = ct.model_class()
            if model_cls is not None:
                obj = model_cls.objects.filter(pk=object_id).first()
        return ct, obj

    def process_event(
        self,
        event_type,
        context_data=None,
        user_id=None,
        extra_data=None,
        content_type_id=None,
        object_id=None,
        configured_approval=False,
        notify=True,
    ):
        event = NotificationEvent.objects.filter(event_code=event_type, is_active=True).first()
        if not event:
            return []

        ctx_data = dict(context_data or {})
        extra = dict(extra_data or {})
        eval_ctx = {**ctx_data, **extra}
        actor = None
        if user_id:
            actor = get_user_model().objects.filter(pk=user_id).first()

        workflows = (
            NotificationWorkflow.objects.filter(event=event, is_active=True)
            .select_related('event', 'template')
            .prefetch_related('conditions', 'recipients__user')
            .order_by('priority', 'id')
        )

        if configured_approval:
            workflows = workflows.filter(workflow_type='APPROVAL')
        created_requests = []
        for wf in workflows:
            if not self.evaluate_conditions(wf.conditions.all(), eval_ctx):
                continue

            render_ctx = {
                **ctx_data,
                **extra,
                'instance': ctx_data,
                'extra': extra,
                'event_code': event.event_code,
                'event_name': event.event_name,
                'workflow_name': wf.workflow_name,
                'actor': getattr(actor, 'username', '') if actor else '',
            }

            if wf.workflow_type == 'APPROVAL':
                ct, target_obj = self._resolve_target_object(content_type_id, object_id, ctx_data)
                if ct is None or object_id is None:
                    logger.warning("Approval workflow %s skipped: missing content_type/object_id", wf.pk)
                    continue

                approval_extra = extra
                if configured_approval:
                    from sa_notifications.views import IsSuperAdminPermission
                    from types import SimpleNamespace

                    recipients = [r for r in wf.recipients.all() if r.is_active]
                    first_reviewer = next((r for r in recipients if r.step_number == 1), None)
                    if first_reviewer is None or any(
                        not r.user.is_active or r.user_id == user_id
                        or not IsSuperAdminPermission().has_permission(SimpleNamespace(user=r.user), None)
                        for r in recipients
                    ):
                        continue
                    approval_extra = {**extra, 'first_reviewer_id': first_reviewer.user_id}

                prior_pending = ApprovalRequest.objects.filter(
                    content_type=ct,
                    object_id=str(object_id),
                    status='PENDING',
                )
                for old_req in prior_pending:
                    old_req.status = 'CANCELLED'
                    old_req.save(update_fields=['status', 'updated_at'])
                    ApprovalHistory.objects.create(
                        request=old_req,
                        approver=actor,
                        step_number=old_req.current_step,
                        action='CANCELLED',
                        comments='Superseded by new approval workflow trigger',
                    )

                approval_req = ApprovalRequest.objects.create(
                    workflow=wf,
                    content_type=ct,
                    object_id=str(object_id),
                    status='PENDING',
                    current_step=1,
                    requested_by=actor,
                    extra_data=approval_extra,
                )
                created_requests.append(approval_req)
                self._update_target_approval_fields(target_obj, approvalflow=True, approvalstatus='PENDING')

                approval_link = self.build_approval_link(approval_req)
                render_ctx.update(
                    {
                        'approval_request_id': approval_req.pk,
                        'secure_token': str(approval_req.secure_token),
                        'approval_link': approval_link,
                        'current_step': 1,
                    }
                )
                subject, body, html_enabled = self.render_template(wf, render_ctx)
                step1_recipients = [
                    r for r in wf.recipients.all() if r.is_active and r.step_number == 1
                ]
                dispatch_kwargs = {
                    'link': approval_link,
                    'approval_request': approval_req,
                    'extra_payload': {'secure_token': str(approval_req.secure_token)},
                }
                if configured_approval:
                    if notify:
                        transaction.on_commit(
                            lambda: self._dispatch_to_recipients(
                                wf, step1_recipients, subject, body, html_enabled, **dispatch_kwargs,
                            ),
                            robust=True,
                        )
                    break
                self._dispatch_to_recipients(
                    wf, step1_recipients, subject, body, html_enabled, **dispatch_kwargs,
                )
            else:
                subject, body, html_enabled = self.render_template(wf, render_ctx)
                active_recipients = [r for r in wf.recipients.all() if r.is_active]
                self._dispatch_to_recipients(wf, active_recipients, subject, body, html_enabled)

            if wf.stop_after_match:
                break

        return created_requests

    @transaction.atomic
    def record_approval_decision(
        self,
        approval_request_id=None,
        secure_token=None,
        action='',
        actor=None,
        comments='',
        require_current_step_recipient=True,
        recipient_user_id=None,
    ):
        qs = ApprovalRequest.objects.select_for_update()
        if approval_request_id is not None:
            locked_req = qs.get(pk=approval_request_id)
        elif secure_token is not None:
            locked_req = qs.get(secure_token=secure_token)
        else:
            raise ValueError("approval_request_id or secure_token is required")
        req = ApprovalRequest.objects.select_related(
            'workflow__event', 'workflow__template', 'content_type'
        ).get(pk=locked_req.pk)

        if req.status != 'PENDING':
            raise ValueError(f"Approval request is already {req.status}")

        normalized = str(action or '').strip().upper()
        if normalized in ('APPROVE', 'APPROVED'):
            decision = 'APPROVED'
        elif normalized in ('REJECT', 'REJECTED'):
            decision = 'REJECTED'
        else:
            raise ValueError("action must be APPROVE or REJECT")

        step_recipients = list(
            NotificationRecipient.objects.filter(
                workflow=req.workflow,
                step_number=req.current_step,
                is_active=True,
            ).select_related('user')
        )

        managed_kb = req.content_type.app_label.lower() == 'crmsuperadmin' and (
            req.content_type.model == 'knowledgebaseapproval'
        )
        if managed_kb:
            from sa_notifications.views import IsSuperAdminPermission
            from types import SimpleNamespace

            if (actor is None or not actor.is_active or actor.pk == req.requested_by_id
                    or not IsSuperAdminPermission().has_permission(SimpleNamespace(user=actor), None)):
                raise PermissionError("Sign in as an authorized Knowledge Base reviewer.")
            require_current_step_recipient = True
            if decision == 'REJECTED' and not (comments or '').strip():
                raise ValueError("A rejection reason is required.")
            if len(comments or '') > 4000:
                raise ValueError("Approval remarks must be at most 4000 characters.")

        if require_current_step_recipient:
            if actor is None or not any(r.user_id == actor.pk for r in step_recipients):
                raise PermissionError("User is not an active recipient for the current approval step")
        elif actor is None:
            if recipient_user_id is not None:
                matched = next((r.user for r in step_recipients if str(r.user_id) == str(recipient_user_id)), None)
                if matched is None:
                    raise PermissionError("Provided recipient_user_id is not assigned to current step")
                actor = matched
            else:
                to_rec = next((r for r in step_recipients if r.recipient_type == 'TO'), None)
                actor = to_rec.user if to_rec else (step_recipients[0].user if step_recipients else None)

        ApprovalHistory.objects.create(
            request=req,
            approver=actor,
            step_number=req.current_step,
            action=decision,
            comments=comments or '',
        )

        target_obj = None
        model_cls = req.content_type.model_class()
        if model_cls is not None:
            target_obj = model_cls.objects.filter(pk=req.object_id).first()

        if decision == 'REJECTED':
            req.status = 'REJECTED'
            req.save(update_fields=['status', 'updated_at'])
            self._update_target_approval_fields(target_obj, approvalstatus='REJECTED')
            approval_decision_recorded.send(
                sender=ApprovalRequest,
                approval_request=req,
                decision='REJECTED',
                actor=actor,
                comments=comments or '',
                content_object=target_obj,
            )
            return req

        # Check if there is a next active step
        next_step = (
            NotificationRecipient.objects.filter(
                workflow=req.workflow,
                step_number__gt=req.current_step,
                is_active=True,
            )
            .order_by('step_number')
            .values_list('step_number', flat=True)
            .first()
        )

        if next_step is not None:
            req.current_step = next_step
            req.save(update_fields=['current_step', 'updated_at'])
            next_recipients = list(
                NotificationRecipient.objects.filter(
                    workflow=req.workflow,
                    step_number=next_step,
                    is_active=True,
                ).select_related('user')
            )
            from sa_notifications.publishers import EventPublisher

            inst_data = EventPublisher.serialize_instance(target_obj) if target_obj is not None else {}
            approval_link = self.build_approval_link(req)
            render_ctx = {
                **inst_data,
                **(req.extra_data or {}),
                'instance': inst_data,
                'extra': req.extra_data or {},
                'event_code': req.workflow.event.event_code,
                'event_name': req.workflow.event.event_name,
                'workflow_name': req.workflow.workflow_name,
                'approval_request_id': req.pk,
                'secure_token': str(req.secure_token),
                'approval_link': approval_link,
                'current_step': next_step,
            }
            subject, body, html_enabled = self.render_template(req.workflow, render_ctx)
            dispatch_kwargs = {
                'link': approval_link,
                'approval_request': req,
                'extra_payload': {'secure_token': str(req.secure_token)},
            }
            if managed_kb:
                if (req.extra_data or {}).get('notify_reviewers', True):
                    transaction.on_commit(
                        lambda: self._dispatch_to_recipients(
                            req.workflow, next_recipients, subject, body, html_enabled, **dispatch_kwargs,
                        ),
                        robust=True,
                    )
            else:
                self._dispatch_to_recipients(
                    req.workflow, next_recipients, subject, body, html_enabled, **dispatch_kwargs,
                )
            return req

        # Final step approved
        req.status = 'APPROVED'
        req.save(update_fields=['status', 'updated_at'])
        self._update_target_approval_fields(target_obj, approvalstatus='APPROVED')
        approval_decision_recorded.send(
            sender=ApprovalRequest,
            approval_request=req,
            decision='APPROVED',
            actor=actor,
            comments=comments or '',
            content_object=target_obj,
        )
        return req
