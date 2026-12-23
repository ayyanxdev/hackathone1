import unittest
from datetime import date, timedelta

from ecomart.services.pricing import (
    discount_percent, effective_price, freshness_status, nearest_sellable_days,
)
from ecomart.services.checkout import _impact_for_item


class ExpiryPricingTests(unittest.TestCase):
    def test_50_percent_markdown_for_two_days_or_less(self):
        self.assertEqual(discount_percent(0, 5), 50)
        self.assertEqual(discount_percent(2, 5), 50)

    def test_35_percent_markdown_from_three_to_five_days(self):
        self.assertEqual(discount_percent(3, 5), 35)
        self.assertEqual(discount_percent(5, 5), 35)

    def test_20_percent_markdown_inside_alert_window(self):
        self.assertEqual(discount_percent(7, 7), 20)
        self.assertEqual(discount_percent(10, 5), 20)

    def test_no_markdown_when_stock_is_not_near_expiry(self):
        self.assertEqual(discount_percent(11, 5), 0)
        self.assertEqual(discount_percent(None, 5), 0)

    def test_effective_price(self):
        self.assertEqual(effective_price(200, 1, 5), 100.0)
        self.assertEqual(effective_price(200, 4, 5), 130.0)

    def test_nearest_sellable_batch_ignores_empty_and_expired_batches(self):
        today = date(2026, 12, 20)
        batches = [
            {"expiry_date": (today - timedelta(days=1)).isoformat(), "quantity": 4},
            {"expiry_date": (today + timedelta(days=5)).isoformat(), "quantity": 0},
            {"expiry_date": (today + timedelta(days=3)).isoformat(), "quantity": 7},
            {"expiry_date": (today + timedelta(days=7)).isoformat(), "quantity": 2},
        ]
        self.assertEqual(nearest_sellable_days(batches, today), 3)

    def test_produce_freshness_threshold(self):
        self.assertEqual(freshness_status("Fruit", 1, 2), "UNFRESH SOON")
        self.assertEqual(freshness_status("Fruit", 5, 2), "WATCH SOON")
        self.assertEqual(freshness_status("Bakery", 1, 2), "RESCUE NOW")
        self.assertEqual(freshness_status("Dairy", -1, 2), "EXPIRED")

    def test_illustrative_impact_rule(self):
        kg, points = _impact_for_item("kg", 2, True, False)
        self.assertEqual(kg, 2.0)
        self.assertEqual(points, 24)
        pack_kg, _ = _impact_for_item("pack", 2, False, True)
        self.assertEqual(pack_kg, 0.225)


if __name__ == "__main__":
    unittest.main()
