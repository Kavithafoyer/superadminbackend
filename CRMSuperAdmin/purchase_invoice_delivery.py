from decimal import Decimal
from urllib.parse import urlencode, urlsplit
from uuid import uuid4
import hashlib
import hmac
import json
import logging

import razorpay
from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db import transaction
from django.http import HttpResponse, HttpResponseRedirect
from django.template.loader import render_to_string
from django.views.decorators.http import require_safe, require_POST
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone

from .models import PurchaseInvoice, PurchasePaymentTransaction
from .purchase_billing import invoice_billing_block_reason, invoice_paid_amount, lock_invoice

logger = logging.getLogger(__name__)
SALT = 'purchase-invoice-checkout'
HOSTED_METHOD = 'Razorpay Invoice Checkout'
TEST_METHOD = 'Local Test Payment'


def outstanding(invoice):
    if (invoice.Status or '').lower() in ('paid', 'cancelled'):
        return Decimal('0')
    return max(Decimal('0'), (invoice.Total_Amount or Decimal('0')) - invoice_paid_amount(invoice))


def gateway_configured():
    return all((
        settings.PURCHASE_INVOICE_RAZORPAY_KEY,
        settings.PURCHASE_INVOICE_RAZORPAY_SECRET,
        settings.PURCHASE_INVOICE_WEBHOOK_SECRET,
    ))


def local_test_payment_enabled(request):
    return (
        settings.DEBUG
        and settings.PURCHASE_INVOICE_LOCAL_TEST_PAYMENTS
        and request.META.get('REMOTE_ADDR') in ('127.0.0.1', '::1')
        and request.get_host() in ('127.0.0.1:8000', 'localhost:8000')
    )


def invoice_link_origin(request):
    configured = settings.PURCHASE_INVOICE_PUBLIC_ORIGIN.rstrip('/')
    if configured:
        return configured
    if settings.DEBUG and request.get_host() in ('127.0.0.1:8000', 'localhost:8000'):
        return f'{request.scheme}://{request.get_host()}'
    return ''


def send_invoice_email(invoice, checkout_path, fallback_origin=''):
    recipient = (getattr(invoice.Customer_Id, 'Mail', None) or '').strip()
    if not recipient:
        raise ValueError('Add an email address to the customer account before sending the invoice.')
    try:
        validate_email(recipient)
    except ValidationError as exc:
        raise ValueError("The customer account has an invalid email address.") from exc
    balance = outstanding(invoice)
    pay_url = None
    payment_link_reason = None
    if balance:
        base_url = (settings.PURCHASE_INVOICE_PUBLIC_ORIGIN or fallback_origin).rstrip('/')
        origin = urlsplit(base_url)
        if origin.scheme in ('http', 'https') and origin.netloc:
            token = signing.dumps(invoice.pk, salt=SALT)
            pay_url = f'{base_url}{checkout_path}?token={token}'
        else:
            payment_link_reason = 'Set the billing URL to include Pay Now in invoice emails.'

    purchase = invoice.Purchase_Id
    addons = list(purchase.Allocated_Addons.filter(Is_Deleted=False).values_list('Addon_Name', flat=True)) if purchase else []
    context = {
        'invoice': invoice, 'balance': balance, 'pay_url': pay_url, 'addons': addons,
        'customer_name': invoice.Customer_Name or getattr(invoice.Customer_Id, 'Organization_Name', None) or 'Customer',
        'subscription': getattr(purchase.Subscription_Id, 'Subscription_Id', None) if purchase else None,
    }
    message = EmailMultiAlternatives(
        subject=f'Invoice {invoice.Invoice_No}',
        body=render_to_string('purchase_invoice_email.txt', context),
        from_email=settings.EMAIL_HOST_USER,
        to=[recipient],
    )
    message.attach_alternative(render_to_string('purchase_invoice_email.html', context), 'text/html')
    if message.send(fail_silently=False) != 1:
        raise ValueError('The mail server did not accept the invoice email.')
    return recipient, bool(pay_url), payment_link_reason


@require_safe
def purchase_invoice_checkout(request, tenant_name=None):
    try:
        invoice_id = signing.loads(request.GET.get('token', ''), salt=SALT, max_age=30 * 86400)
        invoice = PurchaseInvoice.objects.get(pk=invoice_id, Is_Deleted=False)
    except (signing.BadSignature, PurchaseInvoice.DoesNotExist):
        return HttpResponse('This invoice link is invalid or expired.', status=404)
    balance = outstanding(invoice)
    paid = (invoice.Status or '').lower() == 'paid'
    if not paid and (not balance or (invoice.Status or '').lower() == 'draft'):
        return HttpResponse('This invoice has no payable balance.', status=409)
    if request.method == 'HEAD':
        return HttpResponse()
    can_pay = bool(balance and not invoice_billing_block_reason(invoice))
    response = HttpResponse(render_to_string('purchase_invoice_checkout.html', {
        'invoice': invoice, 'balance': balance, 'token': request.GET.get('token'),
        'paid': paid,
        'test_paid': paid and invoice.payment_transactions.filter(
            Is_Deleted=False, Status='Success', Payment_Method=TEST_METHOD,
        ).exists(),
        'test_available': can_pay and local_test_payment_enabled(request) and not gateway_configured(),
        'online_available': can_pay and gateway_configured() and invoice.Currency == 'INR',
    }, request=request))
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'same-origin'
    return response


@require_POST
def confirm_local_invoice_test_payment(request, tenant_name=None):
    if not local_test_payment_enabled(request) or gateway_configured():
        return HttpResponse(status=404)
    token = request.POST.get('token', '')
    try:
        invoice_id = signing.loads(token, salt=SALT, max_age=30 * 86400)
        with transaction.atomic():
            invoice, _ = lock_invoice(invoice_id, 'default')
            if invoice.Is_Deleted or (invoice.Status or '').lower() in ('draft', 'cancelled'):
                return HttpResponse('This invoice cannot be paid.', status=409)
            balance = outstanding(invoice)
            if balance:
                PurchasePaymentTransaction.objects.create(
                    Invoice_Id=invoice, Amount=balance, Status='Success', Payment_Method=TEST_METHOD,
                    Created_By=invoice.Created_By, Updated_By=invoice.Updated_By,
                )
        return HttpResponseRedirect('../?' + urlencode({'token': token}))
    except (signing.BadSignature, PurchaseInvoice.DoesNotExist):
        return HttpResponse('This invoice link is invalid or expired.', status=404)
    except ValidationError as exc:
        return HttpResponse(' '.join(exc.messages), content_type='text/plain', status=409)


@require_POST
def start_purchase_invoice_checkout(request, tenant_name=None):
    try:
        invoice_id = signing.loads(request.POST.get('token', ''), salt=SALT, max_age=30 * 86400)
        if not gateway_configured():
            return HttpResponse('Online payment is unavailable.', status=503)
        client = razorpay.Client(auth=(settings.PURCHASE_INVOICE_RAZORPAY_KEY, settings.PURCHASE_INVOICE_RAZORPAY_SECRET))
        with transaction.atomic():
            invoice, _ = lock_invoice(invoice_id, 'default')
            balance = outstanding(invoice)
            if (invoice.Is_Deleted or invoice.Currency != 'INR' or not balance
                    or (invoice.Status or '').lower() == 'draft' or invoice_billing_block_reason(invoice)):
                return HttpResponse('This invoice cannot accept online payment.', status=409)
            pending = invoice.payment_transactions.filter(
                Is_Deleted=False, Status='Pending', Payment_Method=HOSTED_METHOD,
            ).first()
            if pending:
                link = client.payment_link.fetch(pending.Order_Id, timeout=10)
                if link.get('status') == 'paid':
                    return HttpResponse('Payment was received and is being confirmed.', status=409)
                if link.get('status') in ('expired', 'cancelled'):
                    pending.Status = 'Failed'
                    pending.save()
                    pending = None
                elif link.get('status') != 'created' or pending.Amount != balance:
                    return HttpResponse('An earlier checkout is still being resolved.', status=409)
            if not pending:
                key = uuid4()
                link = client.payment_link.create({
                    'amount': int(balance * 100),
                    'currency': invoice.Currency,
                    'accept_partial': False,
                    'reference_id': key.hex,
                    'description': f'Invoice {invoice.Invoice_No}',
                    'expire_by': int(timezone.now().timestamp()) + 1800,
                    'notify': {'sms': False, 'email': False},
                    'notes': {'purchase_invoice_checkout': key.hex},
                }, timeout=10)
                try:
                    PurchasePaymentTransaction.objects.create(
                        Invoice_Id=invoice, Request_Key=key, Order_Id=link['id'],
                        Amount=balance, Status='Pending', Payment_Method=HOSTED_METHOD,
                        Created_By=invoice.Created_By, Updated_By=invoice.Updated_By,
                    )
                except Exception:
                    client.payment_link.cancel(link['id'], timeout=10)
                    raise
            redirect = link.get('short_url', '')
            if urlsplit(redirect).scheme != 'https':
                raise ValueError('Invalid checkout URL returned by provider.')
            return HttpResponseRedirect(redirect)
    except (signing.BadSignature, PurchaseInvoice.DoesNotExist):
        return HttpResponse('This invoice link is invalid or expired.', status=404)
    except Exception:
        logger.exception('Could not start invoice checkout')
        return HttpResponse('Online checkout is temporarily unavailable.', status=502)


@csrf_exempt
@require_POST
def purchase_invoice_payment_webhook(request, tenant_name=None):
    secret = settings.PURCHASE_INVOICE_WEBHOOK_SECRET
    expected = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest() if secret else ''
    signature = request.headers.get('X-Razorpay-Signature', '')
    if not expected or not hmac.compare_digest(signature, expected):
        return HttpResponse(status=400)
    try:
        event = json.loads(request.body)
        event_name = event.get('event')
        if event_name not in ('payment_link.paid', 'payment_link.expired', 'payment_link.cancelled'):
            return HttpResponse(status=204)
        payload = event['payload']
        link = payload['payment_link']['entity']
        key = (link.get('notes') or {}).get('purchase_invoice_checkout')
        if not key:
            return HttpResponse(status=204)
        with transaction.atomic():
            attempt = PurchasePaymentTransaction.objects.get(Request_Key=key, Payment_Method=HOSTED_METHOD, Is_Deleted=False)
            lock_invoice(attempt.Invoice_Id_id, 'default')
            attempt.refresh_from_db()
            if link.get('id') != attempt.Order_Id:
                return HttpResponse(status=400)
            if event_name != 'payment_link.paid':
                if attempt.Status == 'Pending':
                    attempt.Status = 'Failed'
                    attempt.Payment_Timeline = attempt.build_default_timeline()
                    attempt.save()
                return HttpResponse(status=204)
            payment = payload['payment']['entity']
            if (link.get('status') != 'paid'
                    or payment.get('status') != 'captured' or not payment.get('id')
                    or payment.get('currency') != attempt.Currency
                    or payment.get('amount') != int(attempt.Amount * 100)):
                return HttpResponse(status=400)
            if attempt.Status == 'Success':
                return HttpResponse(status=204 if attempt.Payment_Ref_No == payment['id'] else 409)
            attempt.Status = 'Success'
            attempt.Payment_Ref_No = payment['id']
            attempt.Payment_Timeline = attempt.build_default_timeline()
            attempt.save()
        return HttpResponse(status=204)
    except (KeyError, TypeError, ValueError):
        return HttpResponse(status=400)
    except Exception:
        logger.exception('Could not reconcile captured invoice payment')
        return HttpResponse(status=503)
