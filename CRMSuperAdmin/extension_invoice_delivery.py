from decimal import Decimal
from html import escape
from urllib.parse import urlencode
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
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from .models import ExtensionInvoice, ExtensionPaymentTransaction

logger = logging.getLogger(__name__)
SALT = 'extension-invoice-checkout'
HOSTED_METHOD = 'Razorpay Extension Checkout'
TEST_METHOD = 'Local Test Payment'


def gateway_configured():
    return all((
        getattr(settings, 'PURCHASE_INVOICE_RAZORPAY_KEY', ''),
        getattr(settings, 'PURCHASE_INVOICE_RAZORPAY_SECRET', ''),
        getattr(settings, 'PURCHASE_INVOICE_WEBHOOK_SECRET', ''),
    ))


def local_test_payment_enabled(request):
    host = request.get_host()
    return (
        settings.DEBUG
        and getattr(settings, 'PURCHASE_INVOICE_LOCAL_TEST_PAYMENTS', True)
        and request.META.get('REMOTE_ADDR') in ('127.0.0.1', '::1')
        and (host.startswith('127.0.0.1:') or host.startswith('localhost:'))
    )


def invoice_link_origin(request=None):
    configured = (getattr(settings, 'PURCHASE_INVOICE_PUBLIC_ORIGIN', '') or '').rstrip('/')
    if configured:
        return configured
    if request is not None:
        return f'{request.scheme}://{request.get_host()}'
    return 'http://127.0.0.1:8000'


def build_extension_payment_link(invoice, request=None):
    token = signing.dumps(invoice.pk, salt=SALT)
    origin = invoice_link_origin(request)
    url = f'{origin}/superadmin/ExtensionInvoicePay/?token={token}'
    if invoice.Payment_Link != url:
        invoice.Payment_Link = url
        invoice.save(update_fields=['Payment_Link', 'Updated_Date'])
    return url


def _record_extension_payment(invoice, method, ref_no, amount=None, notes=None):
    req_obj = invoice.Purchase_Request_Id
    paid_amt = Decimal(str(amount if amount is not None else invoice.Total_Amount or 0))
    now = timezone.now()

    existing = ExtensionPaymentTransaction.objects.filter(
        Invoice_Id=invoice,
        Payment_Status='PAID',
        Is_Deleted=False,
    ).order_by('-id').first()
    if existing:
        return existing

    txn = ExtensionPaymentTransaction.objects.create(
        Purchase_Request_Id=req_obj,
        Invoice_Id=invoice,
        Customer_Id=invoice.Customer_Id,
        Customer_Name=invoice.Customer_Name,
        Project_Code=invoice.Project_Code,
        Component_Key=invoice.Component_Key,
        Tenant_Slug=invoice.Tenant_Slug,
        Organization_Id=invoice.Organization_Id,
        Amount=paid_amt,
        Currency_Code=invoice.Currency_Code,
        Payment_Method=method,
        Payment_Ref_No=ref_no,
        Payment_Status='PAID',
        Payment_Date=now,
        Notes=notes,
    )

    invoice.Status = 'PAID'
    invoice.Updated_Date = now
    invoice.save(update_fields=['Status', 'Updated_Date'])

    if req_obj:
        timeline = list(req_obj.Timeline or [])
        timeline.append({
            'step': f'Payment Confirmed ({txn.Transaction_Id} / {ref_no})',
            'status': 'completed',
            'timestamp': now.isoformat(),
            'actor': method,
        })
        req_obj.Invoice_No = invoice.Invoice_No
        req_obj.Payment_Status = 'PAID'
        req_obj.Payment_Method = method
        req_obj.Payment_Ref_No = ref_no
        req_obj.Payment_Date = now
        if req_obj.Activation_Status != 'ACTIVATED':
            req_obj.Request_Status = 'PAID'
        req_obj.Timeline = timeline
        req_obj.Updated_Date = now
        req_obj.save()

    return txn


def send_extension_invoice_email(invoice, to_email=None, request=None):
    req_obj = invoice.Purchase_Request_Id
    recipient = (
        to_email
        or invoice.Admin_Email
        or (req_obj.Admin_Email if req_obj else None)
        or (getattr(invoice.Customer_Id, 'Mail', None) if invoice.Customer_Id else None)
        or ''
    ).strip()

    if not recipient:
        raise ValueError('No recipient email found on this extension request or customer account.')
    try:
        validate_email(recipient)
    except ValidationError as exc:
        raise ValueError(f'Invalid recipient email address: {recipient}') from exc

    pay_url = build_extension_payment_link(invoice, request=request)
    items = list(req_obj.items.filter(Is_Deleted=False)) if req_obj else []
    customer_label = (
        invoice.Customer_Name
        or invoice.Organization_Name
        or invoice.Admin_Name
        or invoice.Tenant_Slug
        or 'Customer'
    )

    item_lines_txt = '\n'.join(
        f'- {it.Component_Name} ({it.Billing_Cycle}): {invoice.Currency_Code} {it.Total_Amount}'
        for it in items
    ) or f'- {invoice.Component_Name} ({invoice.Billing_Cycle}): {invoice.Currency_Code} {invoice.Total_Amount}'

    item_rows_html = ''.join(
        f'<tr>'
        f'<td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;">{escape(it.Component_Name)}</td>'
        f'<td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;">{escape(it.Billing_Cycle)}</td>'
        f'<td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;text-align:right;">{escape(invoice.Currency_Code)} {it.Total_Amount}</td>'
        f'</tr>'
        for it in items
    ) or (
        f'<tr>'
        f'<td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;">{escape(invoice.Component_Name)}</td>'
        f'<td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;">{escape(invoice.Billing_Cycle)}</td>'
        f'<td style="padding:8px 10px;border-bottom:1px solid #e2e8f0;text-align:right;">{escape(invoice.Currency_Code)} {invoice.Total_Amount}</td>'
        f'</tr>'
    )

    is_paid = str(invoice.Status or '').upper() == 'PAID'
    status_line = 'Payment Confirmed (PAID) — Your extension(s) are now active.' if is_paid else 'is ready for payment.'

    text_body = (
        f'Hello {customer_label},\n\n'
        f'Your extension invoice {invoice.Invoice_No} for {invoice.Project_Code} — {status_line}\n\n'
        f'Items:\n{item_lines_txt}\n\n'
        f'Total Amount: {invoice.Currency_Code} {invoice.Total_Amount}\n'
        f'Status: {invoice.Status}\n'
        + ('' if is_paid else f'Due Date: {invoice.Due_Date or "Immediate"}\n\nPay Now: {pay_url}\n')
        + '\nThank you,\nPegatto SuperAdmin Billing'
    )

    action_block = (
        '<div style="display:inline-block;background:#01875f;color:#ffffff;font-weight:bold;padding:10px 18px;border-radius:8px;">'
        'PAID &amp; ACTIVATED'
        '</div>'
        if is_paid
        else f'<a href="{escape(pay_url)}" style="display:inline-block;background:#2563eb;color:#ffffff;text-decoration:none;font-weight:bold;padding:12px 22px;border-radius:8px;">Pay Now</a>'
        f'<p style="margin:16px 0 0;font-size:12px;color:#64748b;">Or open this payment link: <a href="{escape(pay_url)}">{escape(pay_url)}</a></p>'
    )

    html_body = f"""
    <div style="font-family:Arial,sans-serif;max-width:640px;margin:0 auto;padding:24px;color:#0f172a;background:#f8fafc;">
      <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;padding:24px;">
        <h2 style="margin:0 0 8px;color:#0f172a;">Invoice {escape(invoice.Invoice_No)} ({escape(invoice.Status)})</h2>
        <p style="margin:0 0 16px;color:#475569;font-size:14px;">
          Hello {escape(customer_label)}, your extension invoice for <strong>{escape(invoice.Project_Code)}</strong> {escape(status_line)}
        </p>
        <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:16px;">
          <thead>
            <tr style="background:#f1f5f9;text-align:left;">
              <th style="padding:8px 10px;">Extension</th>
              <th style="padding:8px 10px;">Cycle</th>
              <th style="padding:8px 10px;text-align:right;">Total</th>
            </tr>
          </thead>
          <tbody>{item_rows_html}</tbody>
        </table>
        <div style="background:#f8fafc;border-radius:8px;padding:12px 14px;font-size:13px;margin-bottom:20px;">
          <div><strong>Subtotal:</strong> {escape(invoice.Currency_Code)} {invoice.Base_Amount}</div>
          <div><strong>Tax ({invoice.Tax_Percentage}%):</strong> {escape(invoice.Currency_Code)} {invoice.Tax_Amount}</div>
          <div style="font-size:16px;margin-top:6px;"><strong>Total {"Paid" if is_paid else "Payable"}:</strong> {escape(invoice.Currency_Code)} {invoice.Total_Amount}</div>
        </div>
        {action_block}
      </div>
    </div>
    """

    message = EmailMultiAlternatives(
        subject=f'{"Paid " if is_paid else ""}Extension Invoice {invoice.Invoice_No} ({invoice.Project_Code})',
        body=text_body,
        from_email=getattr(settings, 'EMAIL_HOST_USER', None) or getattr(settings, 'DEFAULT_FROM_EMAIL', 'billing@pegatto.com'),
        to=[recipient],
    )
    message.attach_alternative(html_body, 'text/html')
    if message.send(fail_silently=False) != 1:
        raise ValueError('The mail server did not accept the extension invoice email.')

    now = timezone.now()
    invoice.Sent_Date = now
    invoice.Sent_To = recipient
    invoice.Updated_Date = now
    invoice.save(update_fields=['Sent_Date', 'Sent_To', 'Updated_Date'])
    return recipient, pay_url


@require_safe
def extension_invoice_checkout(request, tenant_name=None):
    token = request.GET.get('token', '')
    try:
        invoice_id = signing.loads(token, salt=SALT, max_age=30 * 86400)
        invoice = ExtensionInvoice.objects.select_related('Purchase_Request_Id').get(pk=invoice_id, Is_Deleted=False)
    except (signing.BadSignature, ExtensionInvoice.DoesNotExist):
        return HttpResponse('This extension invoice link is invalid or expired.', status=404)

    req_obj = invoice.Purchase_Request_Id
    items = list(req_obj.items.filter(Is_Deleted=False)) if req_obj else []
    paid = (invoice.Status or '').upper() == 'PAID'
    can_pay = not paid and (invoice.Status or '').upper() != 'CANCELLED' and (invoice.Total_Amount or Decimal('0')) > 0
    test_available = can_pay and local_test_payment_enabled(request) and not gateway_configured()
    online_available = can_pay and gateway_configured() and invoice.Currency_Code == 'INR'

    rows_html = ''.join(
        f'<tr>'
        f'<td style="padding:10px;border-bottom:1px solid #e2e8f0;">{escape(it.Component_Name)}</td>'
        f'<td style="padding:10px;border-bottom:1px solid #e2e8f0;">{escape(it.Billing_Cycle)}</td>'
        f'<td style="padding:10px;border-bottom:1px solid #e2e8f0;text-align:right;">{escape(invoice.Currency_Code)} {it.Total_Amount}</td>'
        f'</tr>'
        for it in items
    ) or (
        f'<tr>'
        f'<td style="padding:10px;border-bottom:1px solid #e2e8f0;">{escape(invoice.Component_Name)}</td>'
        f'<td style="padding:10px;border-bottom:1px solid #e2e8f0;">{escape(invoice.Billing_Cycle)}</td>'
        f'<td style="padding:10px;border-bottom:1px solid #e2e8f0;text-align:right;">{escape(invoice.Currency_Code)} {invoice.Total_Amount}</td>'
        f'</tr>'
    )

    action_html = ''
    if paid:
        action_html = (
            '<div style="padding:14px;background:#ecfdf5;border:1px solid #a7f3d0;color:#065f46;border-radius:8px;font-weight:bold;">'
            'Payment Received — Your invoice is Paid. SuperAdmin can now activate your extension(s).'
            '</div>'
        )
    elif test_available:
        action_html = f'''
        <form method="post" action="test/">
          <input type="hidden" name="token" value="{escape(token)}" />
          <button type="submit" style="background:#16a34a;color:#fff;border:0;padding:12px 22px;border-radius:8px;font-weight:bold;cursor:pointer;font-size:14px;">
            Complete Test Payment ({escape(invoice.Currency_Code)} {invoice.Total_Amount})
          </button>
        </form>
        '''
    elif online_available:
        action_html = f'''
        <form method="post" action="start/">
          <input type="hidden" name="token" value="{escape(token)}" />
          <button type="submit" style="background:#2563eb;color:#fff;border:0;padding:12px 22px;border-radius:8px;font-weight:bold;cursor:pointer;font-size:14px;">
            Pay Now with Razorpay ({escape(invoice.Currency_Code)} {invoice.Total_Amount})
          </button>
        </form>
        '''
    else:
        action_html = '<div style="color:#64748b;font-size:13px;">Online checkout is unavailable for this invoice.</div>'

    html = f"""<!doctype html>
<html>
<head><meta charset="utf-8"><title>Invoice {escape(invoice.Invoice_No)}</title></head>
<body style="font-family:Arial,sans-serif;background:#f8fafc;margin:0;padding:32px;color:#0f172a;">
  <div style="max-width:680px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:28px;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px;">
      <div>
        <h1 style="margin:0;font-size:22px;">Extension Invoice {escape(invoice.Invoice_No)}</h1>
        <div style="color:#64748b;font-size:13px;margin-top:4px;">
          {escape(invoice.Project_Code)} • Tenant: {escape(invoice.Tenant_Slug or '-')} • {escape(invoice.Admin_Email or '')}
        </div>
      </div>
      <span style="padding:6px 12px;border-radius:999px;font-size:12px;font-weight:bold;background:{'#dcfce7' if paid else '#fef3c7'};color:{'#166534' if paid else '#92400e'};">
        {escape(invoice.Status)}
      </span>
    </div>
    <table style="width:100%;border-collapse:collapse;font-size:14px;margin-bottom:18px;">
      <thead>
        <tr style="background:#f1f5f9;text-align:left;">
          <th style="padding:10px;">Extension</th>
          <th style="padding:10px;">Billing Cycle</th>
          <th style="padding:10px;text-align:right;">Amount</th>
        </tr>
      </thead>
      <tbody>{rows_html}</tbody>
    </table>
    <div style="background:#f8fafc;border-radius:8px;padding:14px;font-size:14px;margin-bottom:20px;">
      <div>Base: {escape(invoice.Currency_Code)} {invoice.Base_Amount} | Tax ({invoice.Tax_Percentage}%): {escape(invoice.Currency_Code)} {invoice.Tax_Amount}</div>
      <div style="font-size:18px;font-weight:bold;margin-top:6px;">Total: {escape(invoice.Currency_Code)} {invoice.Total_Amount}</div>
    </div>
    {action_html}
  </div>
</body>
</html>"""
    resp = HttpResponse(html)
    resp['Cache-Control'] = 'no-store'
    return resp


@csrf_exempt
@require_POST
def confirm_local_extension_test_payment(request, tenant_name=None):
    if not local_test_payment_enabled(request) or gateway_configured():
        return HttpResponse(status=404)
    token = request.POST.get('token', '')
    try:
        invoice_id = signing.loads(token, salt=SALT, max_age=30 * 86400)
        with transaction.atomic():
            invoice = ExtensionInvoice.objects.select_for_update().get(pk=invoice_id, Is_Deleted=False)
            if (invoice.Status or '').upper() == 'CANCELLED':
                return HttpResponse('This invoice is cancelled.', status=409)
            if (invoice.Status or '').upper() != 'PAID':
                _record_extension_payment(
                    invoice,
                    method=TEST_METHOD,
                    ref_no=f'TEST-{invoice.Invoice_No}',
                    notes='Completed via local extension invoice test checkout',
                )
        return HttpResponseRedirect('../?' + urlencode({'token': token}))
    except (signing.BadSignature, ExtensionInvoice.DoesNotExist):
        return HttpResponse('This extension invoice link is invalid or expired.', status=404)


@csrf_exempt
@require_POST
def start_extension_invoice_checkout(request, tenant_name=None):
    token = request.POST.get('token', '')
    try:
        invoice_id = signing.loads(token, salt=SALT, max_age=30 * 86400)
        if not gateway_configured():
            return HttpResponse('Online payment is unavailable.', status=503)
        invoice = ExtensionInvoice.objects.get(pk=invoice_id, Is_Deleted=False)
        if (invoice.Status or '').upper() == 'PAID':
            return HttpResponseRedirect('../?' + urlencode({'token': token}))
        client = razorpay.Client(auth=(settings.PURCHASE_INVOICE_RAZORPAY_KEY, settings.PURCHASE_INVOICE_RAZORPAY_SECRET))
        amount_paise = int((Decimal(str(invoice.Total_Amount or 0)) * 100).quantize(Decimal('1')))
        link = client.payment_link.create({
            'amount': amount_paise,
            'currency': 'INR',
            'description': f'Extension Invoice {invoice.Invoice_No}',
            'reference_id': f'{invoice.Invoice_No}-{uuid4().hex[:8]}',
            'callback_url': f'{invoice_link_origin(request)}/superadmin/ExtensionInvoicePay/?' + urlencode({'token': token}),
            'callback_method': 'get',
            'notes': {
                'extension_invoice_id': str(invoice.pk),
                'extension_invoice_no': invoice.Invoice_No,
            },
        })
        return HttpResponseRedirect(link['short_url'])
    except (signing.BadSignature, ExtensionInvoice.DoesNotExist):
        return HttpResponse('This extension invoice link is invalid or expired.', status=404)


@csrf_exempt
@require_POST
def extension_invoice_payment_webhook(request, tenant_name=None):
    secret = getattr(settings, 'PURCHASE_INVOICE_WEBHOOK_SECRET', '')
    signature = request.META.get('HTTP_X_RAZORPAY_SIGNATURE', '')
    if not secret or not signature:
        return HttpResponse(status=403)
    expected = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return HttpResponse(status=403)
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except ValueError:
        return HttpResponse(status=400)

    if payload.get('event') == 'payment_link.paid':
        pl = ((payload.get('payload') or {}).get('payment_link') or {}).get('entity') or {}
        payment_entity = ((payload.get('payload') or {}).get('payment') or {}).get('entity') or {}
        inv_id = (pl.get('notes') or {}).get('extension_invoice_id')
        if inv_id and str(inv_id).isdigit():
            with transaction.atomic():
                invoice = ExtensionInvoice.objects.select_for_update().filter(pk=int(inv_id), Is_Deleted=False).first()
                if invoice and (invoice.Status or '').upper() != 'PAID':
                    ref_no = payment_entity.get('id') or pl.get('id') or f'RZP-{invoice.Invoice_No}'
                    amt = Decimal(str(payment_entity.get('amount', 0))) / Decimal('100') if payment_entity.get('amount') else invoice.Total_Amount
                    _record_extension_payment(
                        invoice,
                        method=HOSTED_METHOD,
                        ref_no=ref_no,
                        amount=amt,
                        notes='Paid via Razorpay Extension Invoice Checkout',
                    )
    return HttpResponse(status=200)
