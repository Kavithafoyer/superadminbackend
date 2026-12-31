

from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory


class TenantSubscriptionSyncTests(SimpleTestCase):
    def test_build_tenant_subscription_payload_truncates_and_maps(self):
        from datetime import date
        from types import SimpleNamespace
        from tenant_management.tenant_subscription_sync import build_tenant_subscription_payload

        product = SimpleNamespace(id=7, Product_Code="ITCRM")
        plan = SimpleNamespace(
            id=3,
            Plan_Id="PLN000000003",
            Plan_Name="Enterprise Annual Plan Ultra",
            No_Of_Users=25,
            AllocatedStorage=200,
        )
        account = SimpleNamespace(
            id=44,
            Account_Id="ACC000000044",
            Organization_Name="Foyer Technology Pvt Ltd",
            Contact_Name="Kavitha",
        )
        sub = SimpleNamespace(
            id=12,
            Subscription_Id="SUB000000012",
            Subscription_Name="Foyer Technology Subscription Long Name",
            Organization_Id_id=1,
            Base_Users=None,
            Additional_users=5,
            Basestorage_Size=None,
            Additional_storage=50,
            Plan_Name="Enterprise Annual Plan Ultra",
            Plan_Id=plan,
            Customer_Id=account,
            Customer_Name="Foyer Technology Pvt Ltd",
            Product_Id=product,
            status="active",
            start_date=date(2026, 12, 31),
            end_date=date(2027, 12, 30),
            Next_Renewal_Date=date(2027, 12, 31),
            Last_Payment_Status="paid",
            Auto_Renewal_Flag=True,
            previous_subscription=None,
        )
        payload = build_tenant_subscription_payload(sub)
        self.assertEqual(payload["Status"], "active")
        self.assertEqual(payload["Organization_Id"], 1)
        self.assertEqual(payload["Base_users"], 25)
        self.assertEqual(payload["Additional_users"], 5)
        self.assertEqual(payload["Base_storage"], 200)
        self.assertEqual(payload["Additional_storage"], 50)
        self.assertEqual(payload["Plan_name"], "Enterprise Annual Pl")
        self.assertEqual(payload["Subscription_name"], "Foyer Technology Sub")
        self.assertEqual(payload["Subscription_id"], "SUB000000012")
        self.assertEqual(payload["Plan_Id"], "PLN000000003")
        self.assertEqual(payload["Customer_Id"], "ACC000000044")
        self.assertEqual(payload["product_id"], "ITCRM")
        self.assertFalse(payload["subscription_extended"])

    def test_create_and_log_tenant_subscription_posts_and_logs_success(self):
        from datetime import date, datetime, timezone as dt_tz
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch
        from tenant_management.tenant_subscription_sync import create_and_log_tenant_subscription

        sub = SimpleNamespace(
            id=12,
            Subscription_Id="SUB000000012",
            Subscription_Name="CRM Sub",
            Organization_Id_id=1,
            Base_Users=10,
            Additional_users=0,
            Basestorage_Size=50,
            Additional_storage=0,
            Plan_Name="Standard",
            Plan_Id=None,
            Customer_Id=None,
            Customer_Name="Acme",
            Product_Id=None,
            status="active",
            start_date=date(2026, 12, 31),
            end_date=date(2027, 12, 30),
            Next_Renewal_Date=date(2027, 12, 31),
            Last_Payment_Status="paid",
            Auto_Renewal_Flag=False,
            previous_subscription=None,
        )
        fake_resp = MagicMock(status_code=201)
        fake_resp.json.return_value = {"id": 99, "TenantSubscription_Id": "TEN000000099"}
        fake_log = SimpleNamespace(id=1, status="SUCCESS", remote_id=99, remote_tenant_subscription_id="TEN000000099", created_at=datetime.now(dt_tz.utc))

        with patch("tenant_management.tenant_subscription_sync.TenantSubscriptionLog.objects.filter") as mock_filter, \
             patch("tenant_management.tenant_subscription_sync.TenantSubscriptionLog.objects.create", return_value=fake_log) as mock_create, \
             patch("tenant_management.tenant_subscription_sync.requests.post", return_value=fake_resp) as mock_post:
            mock_filter.return_value.order_by.return_value.first.return_value = None
            mock_filter.return_value.exists.return_value = False
            res = create_and_log_tenant_subscription(subscription=sub, tenant_domain="acme")

        self.assertEqual(res["status"], "SUCCESS")
        self.assertFalse(res["already_synced"])
        mock_post.assert_called_once()
        self.assertEqual(
            mock_post.call_args.kwargs["url"],
            "https://backend.crmfarm.app/acme/user/TenantSubscriptionCRUD/",
        )
        self.assertEqual(mock_create.call_args.kwargs["remote_id"], 99)
        self.assertEqual(mock_create.call_args.kwargs["remote_tenant_subscription_id"], "TEN000000099")
        self.assertEqual(mock_create.call_args.kwargs["status"], "SUCCESS")

    def test_sync_api_requires_identifier(self):
        from tenant_management.views import TenantSubscriptionSyncAPIView

        req = APIRequestFactory().post("/tenant-subscriptions/sync/", {}, format="json")
        resp = TenantSubscriptionSyncAPIView.as_view()(req)
        self.assertEqual(resp.status_code, 400)
