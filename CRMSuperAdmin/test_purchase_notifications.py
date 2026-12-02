from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from CRMUserAdmin.models import Business_Hours
from CRMSuperAdmin.models import (
    Account,
    ActivationQueueRequest,
    ActivationRecord,
    AddonCategory,
    AddonDiscountCoupon,
    AddonMaster,
    AddonPriceHistory,
    AddonPriceTemplate,
    AddonPricing,
    AddonProductCompatibility,
    AddonTieredPricing,
    Payments,
    Plan,
    PlanFeature,
    PlanLimit,
    ProductCategory,
    ProductConfiguration,
    ProductEdition,
    ProductFeature,
    ProductMaster,
    ProductPriceHistory,
    ProductPricing,
    PurchaseActivation,
    PurchasePaymentTransaction,
    Subscriptions,
    TrialConfiguration,
    Userorganizationmaster,
)
from CRMSuperAdmin.signals import (
    ACTIVATION_CREATED_EVENT,
    ACTIVATION_QUEUE_CREATED_EVENT,
    ADDON_CATEGORY_CREATED_EVENT,
    ADDON_COMPATIBILITY_CREATED_EVENT,
    ADDON_COUPON_CREATED_EVENT,
    ADDON_CREATED_EVENT,
    ADDON_PRICE_CHANGED_EVENT,
    ADDON_PRICE_TEMPLATE_CREATED_EVENT,
    ADDON_PRICING_CREATED_EVENT,
    ADDON_TIERED_PRICING_CREATED_EVENT,
    PAYMENT_CREATED_EVENT,
    PLAN_CREATED_EVENT,
    PLAN_FEATURE_CREATED_EVENT,
    PLAN_LIMIT_CREATED_EVENT,
    PRODUCT_CATEGORY_CREATED_EVENT,
    PRODUCT_CONFIGURATION_CREATED_EVENT,
    PRODUCT_CONFIGURATION_UPDATED_EVENT,
    PRODUCT_CREATED_EVENT,
    PRODUCT_EDITION_CREATED_EVENT,
    PRODUCT_FEATURE_CREATED_EVENT,
    PRODUCT_PRICE_CHANGED_EVENT,
    PRODUCT_PRICING_CREATED_EVENT,
    PURCHASE_CREATED_EVENT,
    TRIAL_CONFIGURATION_CREATED_EVENT,
    ensure_notification_events,
    ensure_purchase_notification_events,
)
from sa_notifications.models import (
    ApprovalRequest,
    Notification,
    NotificationEvent,
    NotificationLog,
    NotificationRecipient,
    NotificationTemplate,
    NotificationWorkflow,
)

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


@override_settings(
    CHANNEL_LAYERS=TEST_CHANNEL_LAYERS,
    SA_NOTIFICATIONS=TEST_SA_SETTINGS,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class PurchaseActivationPaymentNotificationIntegrationTests(TestCase):
    """End-to-end tests for PURCHASE_CREATED, PAYMENT_CREATED, ACTIVATION_CREATED, and queue approval signals."""

    def setUp(self):
        self.superadmin = User.objects.create_user(
            username='sa_notify_admin',
            email='sa_notify_admin@example.com',
            password='Password123',
            UserType='SuperAdmin',
            is_staff=True,
        )
        self.reviewer1 = User.objects.create_user(
            username='queue_reviewer1',
            email='reviewer1@example.com',
            password='Password123',
            UserType='Admin',
        )
        self.reviewer2 = User.objects.create_user(
            username='queue_reviewer2',
            email='reviewer2@example.com',
            password='Password123',
            UserType='Admin',
        )
        bh = Business_Hours.objects.create()
        self.org = Userorganizationmaster.objects.create(
            Organization_Name='Foyer Tech',
            Organization_Mail='org@example.com',
            Organization_Contact_Number=[],
            Business_Hour=bh,
        )
        self.account = Account.objects.create(
            Organization_Name='Acme Corp',
            Contact_Name='Jane Doe',
            Account_Id='ACC-1001',
        )
        self.product = ProductMaster.objects.create(
            Organization_Id=self.org,
            Product_Name='Pegatto CRM',
            Product_Code='PCRM',
            Created_By=self.superadmin,
            Updated_By=self.superadmin,
        )
        ensure_purchase_notification_events(with_workflows=True, assign_superadmins=True)

    def test_purchase_payment_activation_creation_dispatches_notifications(self):
        mail.outbox.clear()

        with self.captureOnCommitCallbacks(execute=True):
            pur = PurchaseActivation.objects.create(
                Organization_Id=self.org,
                Customer_Id=self.account,
                Customer_Name='Acme Corp',
                Product_Id=self.product,
                Product_Name='Pegatto CRM',
                Plan_Edition_Name='Enterprise',
                Amount=Decimal('4500.00'),
                Payment_Status='Pending',
                Activation_Status='Pending',
                Created_By=self.superadmin,
                Updated_By=self.superadmin,
            )

        purchase_notifs = Notification.objects.filter(
            user=self.superadmin,
            payload__event_code=PURCHASE_CREATED_EVENT,
        )
        self.assertEqual(purchase_notifs.count(), 1)
        self.assertIn(pur.Purchase_Id, purchase_notifs.first().title)

        # Creating a successful PurchasePaymentTransaction emits PAYMENT_CREATED AND auto-queues ActivationQueueRequest (ACTIVATION_QUEUE_CREATED)
        with self.captureOnCommitCallbacks(execute=True):
            PurchasePaymentTransaction.objects.create(
                Organization_Id=self.org,
                Purchase_Id=pur,
                Customer_Id=self.account,
                Customer_Name='Acme Corp',
                Product_Id=self.product,
                Product_Name='Pegatto CRM',
                Plan_Edition_Name='Enterprise',
                Amount=Decimal('4500.00'),
                Payment_Method='Razorpay',
                Payment_Ref_No='PAYREF-888',
                Status='Success',
                Created_By=self.superadmin,
                Updated_By=self.superadmin,
            )

        self.assertEqual(
            Notification.objects.filter(user=self.superadmin, payload__event_code=PAYMENT_CREATED_EVENT).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(user=self.superadmin, payload__event_code=ACTIVATION_QUEUE_CREATED_EVENT).count(),
            1,
        )
        self.assertTrue(
            ActivationQueueRequest.objects.filter(Purchase_Id=pur, Approval_Status='Pending', Is_Approved=False).exists()
        )

        # Creating ActivationRecord emits ACTIVATION_CREATED
        with self.captureOnCommitCallbacks(execute=True):
            act = ActivationRecord.objects.create(
                Organization_Id=self.org,
                Purchase_Id=pur,
                Customer_Id=self.account,
                Customer_Name='Acme Corp',
                Product_Id=self.product,
                Product_Name='Pegatto CRM',
                Plan_Edition_Name='Enterprise',
                License_Key='LIC-9999',
                Entitled_Users=25,
                Status='Active',
                Created_By=self.superadmin,
                Updated_By=self.superadmin,
            )

        act_notifs = Notification.objects.filter(
            user=self.superadmin,
            payload__event_code=ACTIVATION_CREATED_EVENT,
        )
        self.assertEqual(act_notifs.count(), 1)
        self.assertIn(act.Activation_Id, act_notifs.first().title)
        self.assertEqual(NotificationLog.objects.filter(status='SENT').count(), 4)
        self.assertEqual(len(mail.outbox), 4)

    def test_activation_queue_approval_workflow_updates_queue_approval_fields(self):
        queue_event = NotificationEvent.objects.get(event_code=ACTIVATION_QUEUE_CREATED_EVENT)
        approval_wf = NotificationWorkflow.objects.create(
            event=queue_event,
            workflow_name='Two-Step Queue Approval',
            workflow_type='APPROVAL',
            priority=0,
            is_active=True,
        )
        NotificationRecipient.objects.create(workflow=approval_wf, user=self.reviewer1, step_number=1)
        NotificationRecipient.objects.create(workflow=approval_wf, user=self.reviewer2, step_number=2)
        NotificationTemplate.objects.create(
            workflow=approval_wf,
            subject='Approve queue {{ reference_code }}',
            body_template='<p>{{ approval_link }}</p>',
            html_enabled=True,
        )

        pur = PurchaseActivation.objects.create(
            Organization_Id=self.org,
            Customer_Id=self.account,
            Product_Id=self.product,
            Amount=Decimal('12000.00'),
        )
        with self.captureOnCommitCallbacks(execute=True):
            q_req = ActivationQueueRequest.objects.create(
                Organization_Id=self.org,
                Purchase_Id=pur,
                Customer_Id=self.account,
                Product_Id=self.product,
                Request_Type='Activation',
                Status='Pending',
                Approval_Status='Pending',
                Is_Approved=False,
            )

        approval_req = ApprovalRequest.objects.get(workflow=approval_wf, status='PENDING')
        client = APIClient()

        # Step 1 approve -> queue remains Pending until final step
        client.force_authenticate(user=self.reviewer1)
        resp1 = client.post(
            '/api/sa/notifications/approvals/action/',
            {'request_id': approval_req.pk, 'action': 'APPROVE', 'comments': 'L1 approved'},
            format='json',
        )
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        q_req.refresh_from_db()
        self.assertEqual(q_req.Approval_Status, 'Pending')
        self.assertFalse(q_req.Is_Approved)

        # Step 2 approve -> sync_activation_queue_approval_decision marks queue Approved
        client.force_authenticate(user=self.reviewer2)
        resp2 = client.post(
            '/api/sa/notifications/approvals/action/',
            {'request_id': approval_req.pk, 'action': 'APPROVE', 'comments': 'L2 approved'},
            format='json',
        )
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        q_req.refresh_from_db()
        self.assertEqual(q_req.Approval_Status, 'Approved')
        self.assertEqual(q_req.Status, 'Approved')
        self.assertTrue(q_req.Is_Approved)

        # Rejection path also updates queue rejection reason and flags
        with self.captureOnCommitCallbacks(execute=True):
            q_req2 = ActivationQueueRequest.objects.create(
                Organization_Id=self.org,
                Purchase_Id=pur,
                Customer_Id=self.account,
                Product_Id=self.product,
                Request_Type='Activation',
                Status='Pending',
                Approval_Status='Pending',
                Is_Approved=False,
            )
        approval_req2 = ApprovalRequest.objects.get(
            workflow=approval_wf,
            object_id=str(q_req2.pk),
            status='PENDING',
        )
        client.force_authenticate(user=self.reviewer1)
        resp_reject = client.post(
            '/api/sa/notifications/approvals/action/',
            {'request_id': approval_req2.pk, 'action': 'REJECT', 'comments': 'Missing KYC'},
            format='json',
        )
        self.assertEqual(resp_reject.status_code, status.HTTP_200_OK)
        q_req2.refresh_from_db()
        self.assertEqual(q_req2.Approval_Status, 'Rejected')
        self.assertEqual(q_req2.Status, 'Rejected')
        self.assertFalse(q_req2.Is_Approved)
        self.assertEqual(q_req2.Rejection_Reason, 'Missing KYC')

    def test_legacy_payment_emits_payment_created_without_duplicate(self):
        sub = Subscriptions.objects.create(
            Organization_Id=self.org,
            Customer_Id=self.account,
            Product_Id=self.product,
            Subscription_Id='SUB-9001',
            status='active',
            Created_By=self.superadmin,
            Updated_By=self.superadmin,
        )
        with self.captureOnCommitCallbacks(execute=True):
            pay = Payments.objects.create(
                Organization_Id=self.org,
                Subscription_Id=sub,
                Product_Id=self.product,
                Customer_Id=self.account,
                Customer_Name='Acme Corp',
                Payment_Id='PAY-9001',
                Payment_Mode='UPI',
                Transaction_No='TXNREF-9001',
                InvoiceFor='Subscription',
                NetAmount=1999.0,
                paid_amount=1999.0,
                status='Paid',
                Created_By=self.superadmin,
                Updated_By=self.superadmin,
            )
        self.assertEqual(
            Notification.objects.filter(user=self.superadmin, payload__event_code=PAYMENT_CREATED_EVENT).count(),
            1,
        )

        # Linking a PurchasePaymentTransaction to Legacy_Payment_Id does not emit duplicate PAYMENT_CREATED
        with self.captureOnCommitCallbacks(execute=True):
            PurchasePaymentTransaction.objects.create(
                Organization_Id=self.org,
                Legacy_Payment_Id=pay,
                Customer_Id=self.account,
                Product_Id=self.product,
                Amount=Decimal('1999.00'),
                Status='Success',
                Created_By=self.superadmin,
                Updated_By=self.superadmin,
            )
        self.assertEqual(
            Notification.objects.filter(user=self.superadmin, payload__event_code=PAYMENT_CREATED_EVENT).count(),
            1,
        )


@override_settings(
    CHANNEL_LAYERS=TEST_CHANNEL_LAYERS,
    SA_NOTIFICATIONS=TEST_SA_SETTINGS,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class ProductAndAddonEventNotificationTests(TestCase):
    """Tests event-driven notifications & approvals across Product Management and Addon Management."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username='sa_catalog_admin',
            email='sa_catalog@example.com',
            password='Password123',
            UserType='SuperAdmin',
            is_staff=True,
        )
        self.approver = User.objects.create_user(
            username='catalog_approver',
            email='catalog_approver@example.com',
            password='Password123',
            UserType='Admin',
        )
        bh = Business_Hours.objects.create()
        self.org = Userorganizationmaster.objects.create(
            Organization_Name='Foyer Tech',
            Organization_Mail='catalog@example.com',
            Organization_Contact_Number=[],
            Business_Hour=bh,
        )
        ensure_notification_events(with_workflows=True, assign_superadmins=True, scope='all')

    def test_product_and_addon_creation_and_config_update_emit_notifications(self):
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            cat = ProductCategory.objects.create(
                Organization_Id=self.org,
                Category_Code='CAT_CRM',
                Category_Name='CRM Suite',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            prod = ProductMaster.objects.create(
                Organization_Id=self.org,
                Product_Code='PCRM2',
                Product_Name='Pegatto CRM Pro',
                Category_id=cat,
                Category='CRM Suite',
                Status='Active',
                Current_version='2.0',
                Lifecycle_stage='GA',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            edition = ProductEdition.objects.create(
                Organization_Id=self.org,
                Product_Id=prod,
                Edition_Name='Enterprise',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            plan = Plan.objects.create(
                Organization_Id=self.org,
                Plan_Id='PLN000000001',
                Product=prod,
                ProductEdition_id=edition,
                ProductEdition_Name='Enterprise',
                Plan_Name='Enterprise Annual',
                TotalAmount=12000.0,
                Currency_Type='INR',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            feat = ProductFeature.objects.create(
                Organization_Id=self.org,
                Product_Id=prod,
                Feature_Name='AI Insights',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            PlanFeature.objects.create(
                Organization_Id=self.org,
                Plan_Id=plan,
                Feature_Id=feat,
                Feature_Price=Decimal('500.00'),
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            PlanLimit.objects.create(
                Organization_Id=self.org,
                Plan_Id=plan,
                Limit_Name='Max Seats',
                Limit_Code='MAX_SEATS',
                Limit_Value=Decimal('100'),
                Unit='Users',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            cfg = ProductConfiguration.objects.create(
                Organization_Id=self.org,
                Product_Id=prod,
                Configuration_Status='Draft',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            cfg.Configuration_Status = 'Published'
            cfg.Version = 2
            cfg.Updated_By = self.admin
            cfg.save()
            pricing = ProductPricing.objects.create(
                Pricing_Id='PPR000000001',
                Organization_Id=self.org,
                Product_Id=prod,
                Edition_Id=edition,
                Plan_Id=plan,
                Price=Decimal('12000.00'),
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            ProductPriceHistory.objects.create(
                History_Id='PPH000000001',
                Product_Pricing=pricing,
                Pricing_Id=pricing.Pricing_Id,
                Product_Label=prod.Product_Name,
                Old_Price=Decimal('10000.00'),
                New_Price=Decimal('12000.00'),
                Reason='Annual revision',
                Changed_By=self.admin,
            )
            TrialConfiguration.objects.create(
                Organization_Id=self.org,
                Product_Id=prod,
                Edition_Id=edition,
                Plan_Id=plan,
                Trial_Plan_Name='14-Day Enterprise Trial',
                Trial_Duration_Days=14,
                Created_By=self.admin,
                Updated_By=self.admin,
            )

            addon_cat = AddonCategory.objects.create(
                Category_Code='ADD_COMMS',
                Category_Name='Communications',
                Status='Active',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            addon = AddonMaster.objects.create(
                Organization_Id=self.org,
                Addon_Code='ADD000000001',
                Addon_Name='WhatsApp Integration',
                Addon_Category=addon_cat,
                Category='Communications',
                Price=999.0,
                TotalAmount=1178.82,
                Status='Active',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            AddonProductCompatibility.objects.create(
                Addon=addon,
                Addon_Name=addon.Addon_Name,
                Product=prod,
                Product_Name=prod.Product_Name,
                Compatibility_Type='Compatible',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            tpl = AddonPriceTemplate.objects.create(
                Template_Code='TPL000000001',
                Template_Name='Standard Monthly',
                Billing_Type='Recurring',
                Billing_Cycle='Monthly',
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            addon_pricing = AddonPricing.objects.create(
                Addon=addon,
                Price_Template=tpl,
                Addon_Name=addon.Addon_Name,
                Price_Template_Name=tpl.Template_Name,
                Base_Price=Decimal('999.00'),
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            AddonTieredPricing.objects.create(
                Addon_Pricing=addon_pricing,
                Name='Growth Tier',
                Min_Employees=1,
                Max_Employees=50,
                Tier_Price=Decimal('899.00'),
                Created_By=self.admin,
                Updated_By=self.admin,
            )
            AddonPriceHistory.objects.create(
                Addon_Pricing=addon_pricing,
                Old_Base_Price=Decimal('799.00'),
                New_Base_Price=Decimal('999.00'),
                Reason='Tier update',
                Changed_By=self.admin,
            )
            now_dt = timezone.now()
            AddonDiscountCoupon.objects.create(
                Name='Launch 20',
                Coupon_Code='LAUNCH20',
                Discount_Type='Percentage',
                Discount_Value=Decimal('20.00'),
                Valid_From=now_dt,
                Valid_To=now_dt + timedelta(days=30),
                Created_By=self.admin,
                Updated_By=self.admin,
            )

        expected_codes = [
            PRODUCT_CATEGORY_CREATED_EVENT,
            PRODUCT_CREATED_EVENT,
            PRODUCT_EDITION_CREATED_EVENT,
            PLAN_CREATED_EVENT,
            PRODUCT_FEATURE_CREATED_EVENT,
            PLAN_FEATURE_CREATED_EVENT,
            PLAN_LIMIT_CREATED_EVENT,
            PRODUCT_CONFIGURATION_CREATED_EVENT,
            PRODUCT_CONFIGURATION_UPDATED_EVENT,
            PRODUCT_PRICING_CREATED_EVENT,
            PRODUCT_PRICE_CHANGED_EVENT,
            TRIAL_CONFIGURATION_CREATED_EVENT,
            ADDON_CATEGORY_CREATED_EVENT,
            ADDON_CREATED_EVENT,
            ADDON_COMPATIBILITY_CREATED_EVENT,
            ADDON_PRICE_TEMPLATE_CREATED_EVENT,
            ADDON_PRICING_CREATED_EVENT,
            ADDON_TIERED_PRICING_CREATED_EVENT,
            ADDON_PRICE_CHANGED_EVENT,
            ADDON_COUPON_CREATED_EVENT,
        ]
        for code in expected_codes:
            self.assertEqual(
                Notification.objects.filter(user=self.admin, payload__event_code=code).count(),
                1,
                f"Expected 1 notification for {code}",
            )

    def test_product_and_addon_approval_workflows_sync_status(self):
        addon_event = NotificationEvent.objects.get(event_code=ADDON_CREATED_EVENT)
        wf = NotificationWorkflow.objects.create(
            event=addon_event,
            workflow_name='Addon Release Approval',
            workflow_type='APPROVAL',
            priority=0,
            is_active=True,
        )
        NotificationRecipient.objects.create(workflow=wf, user=self.approver, step_number=1)
        NotificationTemplate.objects.create(
            workflow=wf,
            subject='Approve addon {{ reference_code }}',
            body_template='<p>{{ approval_link }}</p>',
            html_enabled=True,
        )

        with self.captureOnCommitCallbacks(execute=True):
            addon = AddonMaster.objects.create(
                Organization_Id=self.org,
                Addon_Code='ADD000000099',
                Addon_Name='AI Dialer',
                Status='Pending',
                Is_Active=False,
                Created_By=self.admin,
                Updated_By=self.admin,
            )

        approval_req = ApprovalRequest.objects.get(workflow=wf, status='PENDING')
        client = APIClient()
        client.force_authenticate(user=self.approver)
        resp = client.post(
            '/api/sa/notifications/approvals/action/',
            {'request_id': approval_req.pk, 'action': 'APPROVE', 'comments': 'Ready for catalog'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        addon.refresh_from_db()
        self.assertEqual(addon.Status, 'Active')
        self.assertTrue(addon.Is_Active)
