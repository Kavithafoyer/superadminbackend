from datetime import date, timedelta
from types import SimpleNamespace
from unittest import TestCase

from .services.customer_adoption import eligible_for_adoption, product_adoption
from .services.customer_overview_service import is_current_subscription


class AdoptionTests(TestCase):
    today = date(2026, 12, 24)

    def test_empty(self):
        self.assertEqual(product_adoption({}), (0, []))

    def test_membership_and_rounding(self):
        accounts = {
            "1": dict(adoption_eligible=True, products=["Education", "education ", "CRM"]),
            "2": dict(adoption_eligible=True, products=["Education"]),
            "3": dict(adoption_eligible=True, products=["IT", " "]),
            "4": dict(adoption_eligible=False, products=["Education"]),
        }
        total, rows = product_adoption(accounts)
        self.assertEqual(total, 3)
        self.assertEqual(rows[0], dict(label="Education", customer_ids=["1", "2"], count=2, pct=66.7))
        self.assertEqual([r["label"] for r in rows], ["Education", "CRM", "IT"])
        self.assertEqual(rows[1]["pct"], 33.3)

    def test_contract_dates_and_status(self):
        for state, start, end, expected in [
            ("active", 0, 0, True), ("trial", -1, 0, True),
            ("active", 1, 2, False), ("active", -2, -1, False),
            ("cancelled", -1, 1, False), ("suspended", -1, 1, False),
        ]:
            sub = SimpleNamespace(status=state, start_date=self.today + timedelta(days=start),
                                  end_date=self.today + timedelta(days=end))
            summary = dict(status="Expiring", has_current_subscription=is_current_subscription(sub, self.today))
            self.assertEqual(eligible_for_adoption(summary, True, self.today), expected, state)

    def test_account_only_and_excluded_states(self):
        for status in ("Active", "Expiring", "Overdue", "Inactive", "Cancelled"):
            summary = dict(status=status, next_renewal=self.today)
            self.assertEqual(eligible_for_adoption(summary, False, self.today), status in ("Active", "Expiring"))
            summary["next_renewal"] -= timedelta(days=1)
            self.assertFalse(eligible_for_adoption(summary, False, self.today))
