from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import resolve
from rest_framework.test import APIRequestFactory, force_authenticate

from . import revenue_filters as module


class RevenueFilterTests(SimpleTestCase):
    def request(self, authenticated=True, **params):
        path = "/test/superadmin/RevenueReportsFiltersAPI/"
        match = resolve(path)
        request = APIRequestFactory().get(path, params)
        if authenticated:
            force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_superuser=True))
        return match.func(request, **match.kwargs)

    def test_auth_and_invalid_partner(self):
        self.assertIn(self.request(False).status_code, (401, 403))
        self.assertEqual(self.request(partner_id=-1).status_code, 400)

    @patch.object(module, "ProductMaster")
    @patch.object(module, "Partner")
    @patch.object(module, "Account")
    def test_partner_accounts_and_labels(self, account, partner, product):
        accounts = account.objects.all.return_value
        selected = accounts.filter.return_value
        selected.exclude.return_value.values_list.return_value = [(2, "", "Zed"), (1, "Alpha", None)]
        partner.objects.all.return_value.exclude.return_value.values_list.return_value = [(5, None, "Legal")]
        product.objects.all.return_value.exclude.return_value.values_list.return_value = [(3, "Cloud")]
        data = self.request(partner_id=5).data["data"]
        accounts.filter.assert_called_once_with(Partner_Id_id=5)
        selected.exclude.assert_called_once_with(Is_Deleted=True)
        self.assertEqual(data["tenants"], [{"id": 1, "name": "Alpha"}, {"id": 2, "name": "Zed"}])
        self.assertEqual(data["partners"][0]["name"], "Legal")
        self.assertEqual(data["products"][0]["id"], 3)
        self.assertEqual([item["id"] for item in data["revenue_types"]], list(module.TYPES))
