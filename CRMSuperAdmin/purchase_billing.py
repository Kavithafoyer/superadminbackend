from decimal import Decimal
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import router, transaction
from django.utils import timezone

from .models import (
    ActivationRecord, LicenseMaster, PurchaseActivation, PurchaseInvoice, PurchasePaymentTransaction, Subscriptions,
    _ensure_activation_queue_request, ensure_activation_queue_for_payment_txn,
)


ZERO = Decimal('0.00')


def invoice_paid_amount(invoice, *, exclude_payment=None):
    payments = invoice.payment_transactions.filter(Is_Deleted=False)
    if exclude_payment:
        payments = payments.exclude(pk=exclude_payment)
    paid = ZERO
    for status, amount, refunded in payments.values_list('Status', 'Amount', 'Refunded_Amount'):
        state = (status or '').strip().lower()
        if state == 'success':
            paid += amount or ZERO
        elif state == 'refunded':
            paid += max(ZERO, (amount or ZERO) - (refunded or ZERO))
    return paid


def lock_invoice(invoice_id, using):
    invoices = PurchaseInvoice.objects.using(using)
    purchase_id = invoices.values_list('Purchase_Id_id', flat=True).get(pk=invoice_id)
    purchase = None
    if purchase_id:
        purchase = PurchaseActivation.objects.using(using).select_for_update().get(pk=purchase_id)
    invoice = invoices.select_for_update().get(pk=invoice_id)
    return invoice, purchase


def ensure_paid_subscription(purchase, invoice, payment=None):
    """Record a settled subscription while holding the purchase lock."""
    using = purchase._state.db
    subscriptions = Subscriptions.objects.using(using)
    source = purchase.Subscription_Id
    subscription_code = f'SUBP{purchase.pk:016X}'
    if source and source.Subscription_Id == subscription_code:
        return

    created_by = (
        purchase.Created_By_id or invoice.Created_By_id or getattr(payment, 'Created_By_id', None)
        or getattr(source, 'Created_By_id', None)
    )
    if not created_by:
        raise ValidationError('A billing user is required to create the subscription.')
    plan = purchase.Plan_Id or invoice.Plan_Id or (source.Plan_Id if source else None)
    plan_name = (plan.Plan_Name if plan else None) or purchase.Plan_Edition_Name
    start_date = purchase.License_Valid_From or (source.start_date if source else None) or invoice.Invoice_Date or timezone.localdate()
    subscription = subscriptions.create(
        Subscription_Id=subscription_code,
        previous_subscription=source,
        Subscription_Name=(plan_name or 'Purchase subscription')[:100],
        Organization_Id_id=purchase.Organization_Id_id or invoice.Organization_Id_id,
        Customer_Id_id=purchase.Customer_Id_id or invoice.Customer_Id_id,
        Customer_Name=purchase.Customer_Name or invoice.Customer_Name,
        Product_Id_id=purchase.Product_Id_id or invoice.Product_Id_id,
        Plan_Id=plan,
        Plan_Name=plan_name,
        SubscriptionDate=start_date,
        start_date=start_date,
        end_date=purchase.License_Valid_To or (source.end_date if source else None),
        SubscriptionPeriod=(source.SubscriptionPeriod if source else None) or (plan.billing_cycle if plan else None),
        Base_Users=purchase.Entitled_Users,
        Basestorage_Size=(
            (source.Basestorage_Size or 0) + (source.Additional_storage or 0)
            if source else (plan.AllocatedStorage if plan else None)
        ),
        UnitPrice=source.UnitPrice if source else (plan.UnitPrice if plan else None),
        SuscriptionAmount=float(invoice.Total_Amount or ZERO),
        TaxPercentage=float(invoice.Tax_Percentage or ZERO),
        TaxAmount=float(invoice.Tax_Amount or ZERO),
        Currency_Code=invoice.Currency or purchase.Currency or 'INR',
        Last_Payment_Status='success',
        status='active',
        Created_By_id=created_by,
        Updated_By_id=created_by,
    )
    subscription.AllocatedAddons.set(purchase.Allocated_Addons.all())
    purchase.Subscription_Id = subscription
    purchase.save(update_fields=['Subscription_Id', 'Updated_Date'])


def save_invoice_payment(payment, save, args, kwargs):
    using = kwargs.get('using') or router.db_for_write(PurchasePaymentTransaction, instance=payment)
    with transaction.atomic(using=using):
        invoice, purchase = lock_invoice(payment.Invoice_Id_id, using)
        payments = PurchasePaymentTransaction.objects.using(using)
        if payment._state.adding and payment.Request_Key:
            existing = payments.filter(Request_Key=payment.Request_Key).first()
            if existing:
                if (existing.Invoice_Id_id != invoice.pk or existing.Amount != payment.Amount
                        or existing.Payment_Method != payment.Payment_Method
                        or existing.Payment_Ref_No != payment.Payment_Ref_No
                        or existing.Created_By_id != payment.Created_By_id):
                    raise ValidationError('This payment request has already been used.')
                payment.__dict__.update(existing.__dict__)
                return

        if payment._state.adding and payment.Payment_Ref_No:
            if payments.filter(Invoice_Id=invoice, Payment_Ref_No=payment.Payment_Ref_No, Is_Deleted=False).exists():
                raise ValidationError('This payment reference is already recorded for the invoice.')

        previous = payments.get(pk=payment.pk) if not payment._state.adding else None
        if previous and previous.Invoice_Id_id != invoice.pk:
            raise ValidationError('The invoice of a recorded payment cannot be changed.')
        if invoice.Is_Deleted or (invoice.Status or '').lower() in ('draft', 'cancelled'):
            raise ValidationError('Payments require an issued invoice.')
        if purchase and (purchase.Is_Deleted or (purchase.Activation_Status or '').lower() == 'cancelled'):
            raise ValidationError('The linked purchase is unavailable.')
        if not previous and (invoice.Status or '').lower() == 'paid':
            raise ValidationError('This invoice is already paid.')
        block_reason = invoice_billing_block_reason(invoice)
        if state_changes_balance(payment, previous) and block_reason:
            raise ValidationError(block_reason)
        if payment.Customer_Id_id and payment.Customer_Id_id != invoice.Customer_Id_id:
            raise ValidationError('The invoice belongs to a different customer.')

        for field in ('Purchase_Id', 'Customer_Id', 'Customer_Name', 'Product_Id', 'Product_Name',
                      'Plan_Id', 'Edition_Id', 'Plan_Edition_Name', 'Currency', 'Currency_Symbol'):
            setattr(payment, field, getattr(invoice, field))

        amount = payment.Amount or ZERO
        total = invoice.Total_Amount or ZERO
        if amount <= ZERO:
            raise ValidationError('Payment amount must be greater than zero.')
        state = (payment.Status or '').strip().lower()
        if state not in ('success', 'pending', 'failed', 'refunded'):
            raise ValidationError('Invalid payment status.')
        if state == 'refunded':
            if not previous or (previous.Status or '').lower() not in ('success', 'refunded'):
                raise ValidationError('Only a successful payment can be refunded.')
            if not ZERO < (payment.Refunded_Amount or ZERO) <= amount:
                raise ValidationError('Refund amount must be greater than zero and within the payment amount.')
        if previous and (previous.Status or '').lower() in ('success', 'refunded'):
            if payment.Is_Deleted or amount != previous.Amount or state in ('pending', 'failed'):
                raise ValidationError('Use Refund to reverse a settled payment.')
            if (previous.Status or '').lower() == 'refunded' and (
                state != 'refunded' or payment.Refunded_Amount != previous.Refunded_Amount
            ):
                raise ValidationError('This payment was already refunded.')

        if state == 'success' and payment.Payment_Method != 'Razorpay Invoice Checkout':
            if invoice.payment_transactions.filter(
                Is_Deleted=False, Status='Pending', Payment_Method='Razorpay Invoice Checkout',
            ).exclude(pk=payment.pk).exists():
                raise ValidationError('Online checkout is pending. Confirm or cancel it in Razorpay before recording payment.')
        if payment.Is_Deleted and previous and previous.Payment_Method == 'Razorpay Invoice Checkout':
            raise ValidationError('Online payment history cannot be deleted.')

        paid = invoice_paid_amount(invoice, exclude_payment=payment.pk)
        if not payment.Is_Deleted:
            if state in ('success', 'pending') and amount > total - paid:
                raise ValidationError('Payment amount exceeds the outstanding invoice balance.')
            if state == 'success':
                paid += amount
            elif state == 'refunded':
                paid += amount - payment.Refunded_Amount

        if not previous and payments.filter(Transaction_Id=payment.Transaction_Id).exists():
            from .models import PurchasePaymentTransaction_I
            payment.Transaction_Id = PurchasePaymentTransaction_I()
            payment.Transaction_Code = payment.Transaction_Id
        payment._save_transaction(save, args, kwargs)
        fully_paid = paid >= total
        invoice.Status = 'Paid' if fully_paid else 'Partially Paid' if paid > ZERO else 'Pending'
        invoice.Payment_Date = (invoice.Payment_Date or timezone.now()) if fully_paid else None
        invoice.Invoice_Timeline = invoice.build_default_timeline()
        invoice.save(update_fields=['Status', 'Payment_Date', 'Invoice_Timeline'])
        if purchase:
            purchase.Payment_Status = 'Paid' if fully_paid else 'Partially Paid' if paid > ZERO else 'UnPaid'
            purchase.Activation_Timeline = purchase.build_default_timeline()
            purchase.save(update_fields=['Payment_Status', 'Activation_Timeline', 'Updated_Date'])
            if fully_paid:
                if (purchase.Order_Type or '').lower() == 'renewal':
                    from .services.subscription_renewal_service import complete_renewal_payment
                    complete_renewal_payment(purchase, invoice, payment)
                else:
                    ensure_paid_subscription(purchase, invoice, payment)
                    if (purchase.Activation_Status or '').lower() != 'activated':
                        ensure_activation_queue_for_payment_txn(payment)


def lock_funded_purchase(request):
    purchase = PurchaseActivation.objects.select_for_update().get(pk=request.Purchase_Id_id)
    has_invoice = purchase.purchase_invoices.filter(Is_Deleted=False).exclude(Status__iexact='Cancelled').exists()
    payment_status = (purchase.Payment_Status or '').lower()
    if payment_status in ('unpaid', 'partially paid') or (has_invoice and payment_status != 'paid'):
        raise ValueError('The purchase must be fully paid before approval.')
    return purchase


def provision_approved_request(q_req, now_dt):
    purchase = q_req.Purchase_Id
    lic = q_req.License_Id or (purchase.License_Id if purchase else None)
    if not lic:
        valid_from = (purchase.License_Valid_From if purchase else None) or timezone.localdate()
        valid_to = (purchase.License_Valid_To if purchase else None) or (valid_from + timedelta(days=365))
        lic = LicenseMaster.objects.create(
            Organization_Id=q_req.Organization_Id,
            Customer_Id=q_req.Customer_Id,
            Customer_Name=q_req.Customer_Name,
            Product_Id=q_req.Product_Id,
            Product_Name=q_req.Product_Name,
            Plan_Id=q_req.Plan_Id,
            ProductEdition_id=q_req.Edition_Id,
            Plan_Edition_Name=q_req.Plan_Edition_Name,
            License_Type=q_req.Request_Type or 'Subscription',
            Valid_From=valid_from,
            Valid_To=valid_to,
            Activated_On=valid_from,
            Status='Active',
            Created_By=q_req.Updated_By or q_req.Created_By,
            Updated_By=q_req.Updated_By or q_req.Created_By,
        )
    q_req.License_Id = lic

    if not q_req.Activation_Id:
        act = ActivationRecord.objects.create(
            Organization_Id=q_req.Organization_Id,
            Purchase_Id=purchase,
            Subscription_Id=purchase.Subscription_Id if purchase else None,
            Customer_Id=q_req.Customer_Id,
            Customer_Name=q_req.Customer_Name,
            Product_Id=q_req.Product_Id,
            Product_Name=q_req.Product_Name,
            Plan_Id=q_req.Plan_Id,
            Edition_Id=q_req.Edition_Id,
            Plan_Edition_Name=q_req.Plan_Edition_Name,
            License_Id=lic,
            License_Key=lic.License_Key,
            Activated_On=now_dt,
            Valid_From=lic.Valid_From,
            Valid_To=lic.Valid_To,
            Entitled_Users=purchase.Entitled_Users if purchase else 0,
            Addons_Count=purchase.Allocated_Addons.count() if purchase else 0,
            Status='Active',
            Created_By=q_req.Updated_By or q_req.Created_By,
            Updated_By=q_req.Updated_By or q_req.Created_By,
        )
        if purchase:
            act.Allocated_Addons.set(purchase.Allocated_Addons.all())
        q_req.Activation_Id = act

    if purchase:
        purchase.Activation_Status = 'Activated'
        purchase.Activation_Date = now_dt
        purchase.License_Id = lic
        purchase.Activation_Timeline = purchase.build_default_timeline()
        purchase.save()

def state_changes_balance(payment, previous):
    return previous is None or (
        (payment.Status or '').lower() == 'success' and (previous.Status or '').lower() != 'success'
    )


def invoice_billing_block_reason(invoice):
    if not invoice.Purchase_Id_id:
        return None
    purchase = invoice.Purchase_Id
    if purchase.purchase_invoices.filter(Is_Deleted=False).exclude(Status__iexact='Cancelled').exclude(pk=invoice.pk).exists():
        return 'Reconcile multiple invoices for this purchase before recording another payment.'
    if purchase.payment_transactions.filter(
        Invoice_Id__isnull=True, Is_Deleted=False, Status__iexact='Success',
    ).exists():
        return 'Reconcile existing purchase payments before recording another payment.'
    return None


def settle_zero_invoice(invoice, purchase):
    if not purchase or invoice.Status != 'Pending' or invoice.Total_Amount != ZERO:
        return
    invoice.Status = 'Paid'
    invoice.Payment_Date = timezone.now()
    invoice.Invoice_Timeline = invoice.build_default_timeline()
    invoice.save(update_fields=['Status', 'Payment_Date', 'Invoice_Timeline'])
    purchase.Payment_Status = 'Paid'
    purchase.Activation_Timeline = purchase.build_default_timeline()
    purchase.save(update_fields=['Payment_Status', 'Activation_Timeline', 'Updated_Date'])
    if (purchase.Order_Type or '').lower() == 'renewal':
        from .services.subscription_renewal_service import complete_renewal_payment
        complete_renewal_payment(purchase, invoice)
    else:
        ensure_paid_subscription(purchase, invoice)
        if (purchase.Activation_Status or '').lower() != 'activated':
            _ensure_activation_queue_request(
                purchase=purchase, organization=purchase.Organization_Id, customer=purchase.Customer_Id,
                customer_name=purchase.Customer_Name, product=purchase.Product_Id, product_name=purchase.Product_Name,
                plan=purchase.Plan_Id, edition=purchase.Edition_Id, plan_edition_name=purchase.Plan_Edition_Name,
                source_ref=invoice.Invoice_No, created_by=invoice.Created_By, updated_by=invoice.Updated_By,
            )
