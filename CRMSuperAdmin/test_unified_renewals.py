"""Comprehensive tests for Unified Renewals & Expiry workflow (mocked email & payments)."""

from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from CRMSuperAdmin import models as m
from CRMSuperAdmin.purchase_billing import save_invoice_payment
from CRMSuperAdmin.services.subscription_renewal_service import (
    build_renewal_detail_payload,
    build_renewal_kpi,
    calculate_renewal_amount,
    classify_renewal_statuses,
    compute_allowed_actions,
    compute_renewal_scenario_dates,
    extend_grace_period,
    filter_and_serialize_renewals,
    initiate_renewal_order,
    is_subscription_access_allowed,
    send_renewal_reminder,
)


class UnifiedRenewalWorkflowTests(TestCase):
    def setUp(self):
        self.user = m.UserAdmin.objects.create_user(
            username="ren-test-admin",
            email="ren-admin@example.com",
            is_staff=True,
        )
        from CRMUserAdmin.models import Business_Hours

        self.org = m.Userorganizationmaster.objects.create(
            Organization_Name="Test Org",
            Organization_Mail="org@example.com",
            Organization_Contact_Number=[],
            Business_Hour=Business_Hours.objects.first() or Business_Hours.objects.create(),
        )
        self.customer = m.Account.objects.create(
            Organization_Name="Acme Corp",
            Mail="billing@acme.example",
            Country="India",
        )
        self.product = m.ProductMaster.objects.create(
            Product_Name="Pegatto CRM",
            Product_Code="PCRM",
        )
        self.plan = m.Plan.objects.create(
            Plan_Id="PLN-TEST-01",
            Plan_Name="Pro Monthly",
            Product=self.product,
            billing_cycle="monthly",
            Planmonth_price=3500,
            Planyear_price=35000,
            UnitPrice=3500,
            TaxPercentage=18,
            No_Of_Users=10,
            AllocatedStorage=50,
        )
        self.sub = m.Subscriptions.objects.create(
            Subscription_Id="SUB-TEST-001",
            Subscription_Name="Acme Pro",
            Organization_Id=self.org,
            Customer_Id=self.customer,
            Customer_Name="Acme Corp",
            Product_Id=self.product,
            Plan_Id=self.plan,
            Plan_Name="Pro Monthly",
            SubscriptionPeriod="Monthly",
            start_date=date(2026, 12, 21),
            end_date=date(2027, 1, 20),
            Next_Renewal_Date=date(2027, 1, 21),
            Billing_Anchor_Day=21,
            Grace_Period_Days=7,
            UnitPrice=3500,
            TaxPercentage=18,
            SuscriptionAmount=4130,
            status="active",
            Last_Payment_Status="paid",
            Created_By=self.user,
            Updated_By=self.user,
        )

    def test_scenario_1_early_renewal_preserves_remaining_days(self):
        res = compute_renewal_scenario_dates(self.sub, "Monthly", payment_date=date(2027, 1, 15))
        self.assertEqual(res["scenario"], "early_renewal")
        self.assertEqual(res["start_date"], date(2027, 1, 21))
        self.assertEqual(res["end_date"], date(2027, 2, 20))
        self.assertEqual(res["next_renewal_date"], date(2027, 2, 21))

    def test_scenario_2_grace_period_keeps_schedule(self):
        res = compute_renewal_scenario_dates(self.sub, "Monthly", payment_date=date(2027, 1, 24))
        self.assertEqual(res["scenario"], "grace_period_renewal")
        self.assertEqual(res["start_date"], date(2027, 1, 21))
        self.assertEqual(res["end_date"], date(2027, 2, 20))
        self.assertEqual(res["next_renewal_date"], date(2027, 2, 21))

    def test_scenario_3_post_expiry_restarts_from_payment_date(self):
        res = compute_renewal_scenario_dates(self.sub, "Monthly", payment_date=date(2027, 2, 5))
        self.assertEqual(res["scenario"], "post_expiry_renewal")
        self.assertEqual(res["start_date"], date(2027, 2, 5))
        self.assertEqual(res["end_date"], date(2027, 3, 4))
        self.assertEqual(res["next_renewal_date"], date(2027, 3, 5))

    def test_month_end_and_leap_year_anchoring(self):
        sub_jan = m.Subscriptions(
            start_date=date(2028, 1, 31),
            end_date=date(2028, 1, 30),
            Billing_Anchor_Day=31,
            status="active",
        )
        res = compute_renewal_scenario_dates(sub_jan, "Monthly", payment_date=date(2028, 1, 25))
        self.assertEqual(res["start_date"], date(2028, 1, 31))
        self.assertEqual(res["next_renewal_date"], date(2028, 2, 29))  # Leap year!
        self.assertEqual(res["end_date"], date(2028, 2, 28))

    def test_pricing_excludes_one_time_addons_and_validates_renewal_coupon(self):
        rec_addon = m.AddonMaster.objects.create(Organization_Id=self.org, Addon_Name="WhatsApp", Billing_Cycle="monthly", Price=500, Created_By=self.user, Updated_By=self.user)
        one_time = m.AddonMaster.objects.create(Organization_Id=self.org, Addon_Name="Setup", Billing_Cycle="one_time", Price=5000, Created_By=self.user, Updated_By=self.user)
        self.sub.AllocatedAddons.add(rec_addon, one_time)

        coupon = m.SubscriptionCoupon.objects.create(
            Coupon_Code="REN20",
            Coupon_Name="20% Renewal",
            Discount_Type="Percentage",
            Discount_Value=Decimal("20.00"),
            Valid_From=timezone.localdate() - timedelta(days=1),
            Valid_To=timezone.localdate() + timedelta(days=10),
            Status="Active",
            Apply_Renewals=True,
        )
        calc = calculate_renewal_amount(self.sub, {"Coupon_Code": "REN20"})
        # 3500 plan + 500 recurring (excludes 5000 one-time!) = 4000; 20% off = 800; taxable = 3200; 18% = 576; net = 3776
        self.assertEqual(calc["plan_base_amount"], 3500.0)
        self.assertEqual(calc["addons_amount"], 500.0)
        self.assertEqual(calc["excluded_one_time_addons"], ["Setup"])
        self.assertEqual(calc["coupon_discount"], 800.0)
        self.assertEqual(calc["taxable_amount"], 3200.0)
        self.assertEqual(calc["tax_amount"], 576.0)
        self.assertEqual(calc["net_amount"], 3776.0)

        coupon.Apply_Renewals = False
        coupon.save()
        with self.assertRaises(ValidationError):
            calculate_renewal_amount(self.sub, {"Coupon_Code": "REN20"})

    def test_idempotent_initiate_and_extend_same_subscription_on_payment(self):
        with patch("CRMSuperAdmin.tasks.send_renewal_confirmation.delay"):
            r1 = initiate_renewal_order(self.sub.id, self.user)
            r2 = initiate_renewal_order(self.sub.id, self.user)
            self.assertFalse(r1["reused"])
            self.assertTrue(r2["reused"])
            self.assertEqual(r1["purchase_order"].id, r2["purchase_order"].id)
            self.assertEqual(r1["purchase_invoice"].id, r2["purchase_invoice"].id)

            # Subscription dates must NOT extend before verified payment
            self.sub.refresh_from_db()
            self.assertEqual(self.sub.end_date, date(2027, 1, 20))
            self.assertEqual(self.sub.status, "active")

            # Now record verified full payment via PurchasePaymentTransaction
            inv = r1["purchase_invoice"]
            m.PurchasePaymentTransaction.objects.create(
                Invoice_Id=inv,
                Amount=inv.Total_Amount,
                Status="Success",
                Payment_Method="Razorpay Invoice Checkout",
                Payment_Ref_No="pay_test_123",
                Created_By=self.user,
                Updated_By=self.user,
            )

            self.sub.refresh_from_db()
            # Same Subscription_Id preserved, ZERO duplicate subscriptions created!
            self.assertEqual(m.Subscriptions.objects.filter(Subscription_Id="SUB-TEST-001").count(), 1)
            self.assertEqual(self.sub.start_date, date(2027, 1, 21))
            self.assertEqual(self.sub.end_date, date(2027, 2, 20))
            self.assertEqual(self.sub.Next_Renewal_Date, date(2027, 2, 21))

            ren = r1["renewal"]
            ren.refresh_from_db()
            self.assertEqual(ren.Renewal_Status, "renewed")
            self.assertEqual(ren.Payment_Status, "paid")

    def test_grace_extension_and_access_enforcement(self):
        self.sub.end_date = timezone.localdate() - timedelta(days=10)
        self.sub.Grace_Period_Days = 7
        self.sub.status = "expired"
        self.sub.save()
        allowed, _, state = is_subscription_access_allowed(self.sub)
        self.assertFalse(allowed)
        self.assertEqual(state, "expired")

        extend_grace_period(self.sub.id, self.user, 5, "Customer bank approval pending")
        self.sub.refresh_from_db()
        allowed2, _, state2 = is_subscription_access_allowed(self.sub)
        self.assertTrue(allowed2)
        self.assertEqual(state2, "grace_period")

    def test_reminder_deduplication(self):
        with patch("django.core.mail.EmailMultiAlternatives.send", return_value=1):
            l1 = send_renewal_reminder(
                self.sub.id,
                user=self.user,
                reminder_type="7_days",
                channel="email",
                dedupe_key="SUB-T:2027-01-20:7_days",
            )
            l2 = send_renewal_reminder(
                self.sub.id,
                user=self.user,
                reminder_type="7_days",
                channel="email",
                dedupe_key="SUB-T:2027-01-20:7_days",
            )
            self.assertIsNotNone(l1)
            self.assertIsNone(l2)
