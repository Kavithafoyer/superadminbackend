from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from rest_framework.exceptions import PermissionDenied, ValidationError
from .services import product_events as events


class ProductEventTests(TestCase):
    def setUp(self):
        self.request = SimpleNamespace(
            headers={"X-Pegatto-Source": "crm", "X-Pegatto-Key": "test-only"},
            data={"tenant": "school", "database": "school", "user_id": "12", "action": "login"},
        )
        key = patch.object(events, "configured_key", return_value="test-only")
        key.start()
        self.addCleanup(key.stop)

    def test_invalid_key(self):
        self.request.headers["X-Pegatto-Key"] = "invalid"
        with self.assertRaises(PermissionDenied):
            events.record_product_event(self.request)

    @patch.object(events.TenantLifecycleProfile.objects, "filter")
    def test_unknown_or_ambiguous_mapping(self, tenants):
        for ids in ([], [1, 2]):
            tenants.return_value.values_list.return_value = ids
            with self.assertRaises(ValidationError):
                events.record_product_event(self.request)

    @patch.object(events.UserActivity.objects, "create")
    @patch.object(events.TenantLifecycleProfile.objects, "filter")
    def test_tenant_derived_from_source(self, tenants, create):
        tenants.return_value.values_list.return_value = [7]
        self.request.data.update(instance_id=900, action="api_call", module="Leads",
                                 metadata={"ignored": True})
        events.record_product_event(self.request)
        self.assertEqual(tenants.call_args.kwargs["product__Product_Name__in"], events.PRODUCTS["crm"])
        self.assertEqual(tenants.call_args.kwargs["database_name"], "school")
        self.assertEqual(tenants.call_args.kwargs["subdomain"], "school")
        create.assert_called_once_with(instance_id=7, external_user_id="7:12",
                                       action="api_call", metadata={"module": "Leads"})

    def test_reject_invalid_payloads(self):
        for data in ({"action": "unknown"}, {"user_id": ""}, {"action": "api_call"}, {"database": None}):
            req = SimpleNamespace(headers=self.request.headers, data={**self.request.data, **data})
            with self.assertRaises(ValidationError):
                events.record_product_event(req)
