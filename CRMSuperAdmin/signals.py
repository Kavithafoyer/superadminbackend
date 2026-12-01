import logging
from types import SimpleNamespace

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from CRMSuperAdmin.models import (
    ActivationQueueRequest,
    ActivationRecord,
    Payments,
    PurchaseActivation,
    PurchasePaymentTransaction,
)
from sa_notifications.models import (
    NotificationEvent,
    NotificationRecipient,
    NotificationTemplate,
    NotificationWorkflow,
)
from sa_notifications.publishers import EventPublisher
from sa_notifications.signals import approval_decision_recorded

logger = logging.getLogger(__name__)

PURCHASE_CREATED_EVENT = 'PURCHASE_CREATED'
ACTIVATION_CREATED_EVENT = 'ACTIVATION_CREATED'
ACTIVATION_QUEUE_CREATED_EVENT = 'ACTIVATION_QUEUE_CREATED'
PAYMENT_CREATED_EVENT = 'PAYMENT_CREATED'

SA_NOTIFICATION_DEFAULTS = (
    (
        PURCHASE_CREATED_EVENT,
        'Purchase Created',
        'CRMSuperAdmin',
        'PurchaseActivation',
        'New Purchase Notification',
        'New Purchase Created: {{ reference_code }} - {{ customer_name }}',
        '<p>Purchase <strong>{{ reference_code }}</strong> was created for <strong>{{ customer_name }}</strong> '
        '({{ product_name }} {{ plan_edition_name }}). Amount: {{ currency }} {{ amount }}, '
        'Payment Status: {{ payment_status }}, Activation Status: {{ activation_status }}.</p>',
    ),
    (
        ACTIVATION_CREATED_EVENT,
        'Activation Created',
        'CRMSuperAdmin',
        'ActivationRecord',
        'New Activation Notification',
        'Activation Created: {{ reference_code }} - {{ customer_name }}',
        '<p>Activation <strong>{{ reference_code }}</strong> was created for <strong>{{ customer_name }}</strong> '
        '({{ product_name }} {{ plan_edition_name }}). License: {{ license_key }}, '
        'Entitled Users: {{ entitled_users }}, Status: {{ status }}.</p>',
    ),
    (
        ACTIVATION_QUEUE_CREATED_EVENT,
        'Activation Queue Created',
        'CRMSuperAdmin',
        'ActivationQueueRequest',
        'Activation Queue Notification',
        'Activation Queue Request: {{ reference_code }} - {{ customer_name }}',
        '<p>Activation queue request <strong>{{ reference_code }}</strong> ({{ request_type }}) was created for '
        '<strong>{{ customer_name }}</strong> ({{ product_name }} {{ plan_edition_name }}). '
        'Priority: {{ priority }}, Approval Status: {{ approval_status }}.</p>',
    ),
    (
        PAYMENT_CREATED_EVENT,
        'Payment Created',
        'CRMSuperAdmin',
        'PurchasePaymentTransaction',
        'New Payment Notification',
        'Payment Recorded: {{ reference_code }} ({{ status }})',
        '<p>Payment <strong>{{ reference_code }}</strong> was recorded for <strong>{{ customer_name }}</strong> '
        '({{ product_name }} {{ plan_edition_name }}). Amount: {{ currency }} {{ amount }}, '
        'Method: {{ payment_method }}, Ref: {{ payment_ref_no }}, Status: {{ status }}.</p>',
    ),
)

SA_NOTIFICATION_EVENTS = tuple(item[:4] for item in SA_NOTIFICATION_DEFAULTS)


def ensure_purchase_notification_events(with_workflows=False, assign_superadmins=False, queue_approval=False):
    """Idempotently register NotificationEvent catalog rows (and optional starter workflows/templates)."""
    from django.contrib.auth import get_user_model
    from django.db.models import Q

    events = []
    superadmin_users = []
    if with_workflows and assign_superadmins:
        User = get_user_model()
        superadmin_users = list(
            User.objects.filter(is_active=True).filter(
                Q(is_superuser=True) | Q(is_staff=True) | Q(UserType__iexact='SuperAdmin')
            )
        )

    for code, name, app_name, model_name, wf_name, subject, body_tpl in SA_NOTIFICATION_DEFAULTS:
        event_obj, _ = NotificationEvent.objects.get_or_create(
            event_code=code,
            defaults={
                'event_name': name,
                'app_name': app_name,
                'model_name': model_name,
                'is_active': True,
            },
        )
        events.append(event_obj)

        if with_workflows:
            wf_type = 'APPROVAL' if (queue_approval and code == ACTIVATION_QUEUE_CREATED_EVENT) else 'NOTIFICATION'
            wf_obj, _ = NotificationWorkflow.objects.get_or_create(
                event=event_obj,
                workflow_name=wf_name,
                defaults={
                    'workflow_type': wf_type,
                    'priority': 1,
                    'stop_after_match': False,
                    'is_active': True,
                },
            )
            NotificationTemplate.objects.get_or_create(
                workflow=wf_obj,
                defaults={
                    'subject': subject,
                    'body_template': body_tpl,
                    'html_enabled': True,
                },
            )
            for user_obj in superadmin_users:
                NotificationRecipient.objects.get_or_create(
                    workflow=wf_obj,
                    user=user_obj,
                    step_number=1,
                    defaults={'recipient_type': 'TO', 'is_active': True},
                )
    return events


def _actor_ref(instance):
    """Build a lightweight actor stub from Created_By_id without extra DB queries."""
    uid = getattr(instance, 'Created_By_id', None)
    return SimpleNamespace(pk=uid) if uid else None


def _publish_created_event(event_code, instance, extra_data):
    """Safely publish a creation event so notification issues never break domain saves."""
    if getattr(instance, 'Is_Deleted', False):
        return
    try:
        EventPublisher.publish(
            event_code,
            instance,
            user=_actor_ref(instance),
            extra_data=extra_data,
        )
    except Exception as exc:  # pragma: no cover - defensive guard around signal dispatch
        logger.warning("Failed to publish %s for %s#%s: %s", event_code, instance.__class__.__name__, instance.pk, exc)


@receiver(post_save, sender=PurchaseActivation)
def notify_on_purchase_created(sender, instance, created, **kwargs):
    """Emit PURCHASE_CREATED notification/approval event when a PurchaseActivation is created."""
    if not created:
        return
    _publish_created_event(
        PURCHASE_CREATED_EVENT,
        instance,
        {
            'reference_code': instance.Purchase_Id or '',
            'customer_name': instance.Customer_Name or '',
            'product_name': instance.Product_Name or '',
            'plan_edition_name': instance.Plan_Edition_Name or '',
            'amount': float(instance.Amount or 0),
            'currency': instance.Currency or 'INR',
            'payment_status': instance.Payment_Status or '',
            'activation_status': instance.Activation_Status or '',
            'channel': instance.Purchase_Channel or '',
        },
    )


@receiver(post_save, sender=ActivationRecord)
def notify_on_activation_created(sender, instance, created, **kwargs):
    """Emit ACTIVATION_CREATED notification event when an ActivationRecord is created."""
    if not created:
        return
    _publish_created_event(
        ACTIVATION_CREATED_EVENT,
        instance,
        {
            'reference_code': instance.Activation_Id or '',
            'customer_name': instance.Customer_Name or '',
            'product_name': instance.Product_Name or '',
            'plan_edition_name': instance.Plan_Edition_Name or '',
            'license_key': instance.License_Key or '',
            'entitled_users': int(instance.Entitled_Users or 0),
            'status': instance.Status or '',
        },
    )


@receiver(post_save, sender=ActivationQueueRequest)
def notify_on_activation_queue_created(sender, instance, created, **kwargs):
    """Emit ACTIVATION_QUEUE_CREATED event when an ActivationQueueRequest enters the queue."""
    if not created:
        return
    _publish_created_event(
        ACTIVATION_QUEUE_CREATED_EVENT,
        instance,
        {
            'reference_code': instance.Request_Id or '',
            'customer_name': instance.Customer_Name or '',
            'product_name': instance.Product_Name or '',
            'plan_edition_name': instance.Plan_Edition_Name or '',
            'request_type': instance.Request_Type or '',
            'priority': instance.Priority or '',
            'status': instance.Status or '',
            'approval_status': instance.Approval_Status or '',
            'requested_by': instance.Requested_By or '',
        },
    )


@receiver(post_save, sender=PurchasePaymentTransaction)
def notify_on_payment_transaction_created(sender, instance, created, **kwargs):
    """Emit PAYMENT_CREATED notification event when a PurchasePaymentTransaction is created."""
    if not created:
        return
    if getattr(instance, 'Legacy_Payment_Id_id', None):
        return
    _publish_created_event(
        PAYMENT_CREATED_EVENT,
        instance,
        {
            'reference_code': instance.Transaction_Id or '',
            'order_id': instance.Order_Id or '',
            'customer_name': instance.Customer_Name or '',
            'product_name': instance.Product_Name or '',
            'plan_edition_name': instance.Plan_Edition_Name or '',
            'amount': float(instance.Amount or 0),
            'currency': instance.Currency or 'INR',
            'payment_method': instance.Payment_Method or '',
            'payment_ref_no': instance.Payment_Ref_No or '',
            'status': instance.Status or '',
        },
    )


@receiver(post_save, sender=Payments)
def notify_on_legacy_payment_created(sender, instance, created, **kwargs):
    """Emit PAYMENT_CREATED for legacy Payments when not already wrapped by PurchasePaymentTransaction."""
    if not created:
        return
    if PurchasePaymentTransaction.objects.filter(Legacy_Payment_Id=instance, Is_Deleted=False).exists():
        return
    product_name = getattr(instance.Product_Id, 'Product_Name', '') if getattr(instance, 'Product_Id_id', None) else ''
    _publish_created_event(
        PAYMENT_CREATED_EVENT,
        instance,
        {
            'reference_code': instance.Payment_Id or '',
            'customer_name': instance.Customer_Name or '',
            'product_name': product_name or '',
            'amount': float(instance.paid_amount or instance.NetAmount or 0),
            'currency': 'INR',
            'payment_method': instance.Payment_Mode or '',
            'payment_ref_no': instance.Transaction_No or '',
            'status': instance.status or '',
        },
    )


@receiver(approval_decision_recorded)
def sync_activation_queue_approval_decision(sender, approval_request, decision, actor, comments, content_object, **kwargs):
    """Update ActivationQueueRequest approval fields when an sa_notifications approval workflow finishes."""
    if not isinstance(content_object, ActivationQueueRequest):
        return

    now_dt = timezone.now()
    if decision == 'APPROVED':
        content_object.Status = 'Approved'
        content_object.Approval_Status = 'Approved'
        content_object.Is_Approved = True
        content_object.Reviewed_At = content_object.Reviewed_At or now_dt
        content_object.Processed_At = now_dt
    elif decision == 'REJECTED':
        content_object.Status = 'Rejected'
        content_object.Approval_Status = 'Rejected'
        content_object.Is_Approved = False
        content_object.Reviewed_At = content_object.Reviewed_At or now_dt
        content_object.Processed_At = now_dt
        if comments:
            content_object.Rejection_Reason = comments
    else:
        return

    if actor is not None and getattr(actor, 'pk', None):
        content_object.Updated_By = actor
        if content_object.Assigned_Reviewer_id is None:
            content_object.Assigned_Reviewer = actor

    content_object.Activation_Process = content_object.build_default_process()
    content_object.save()
