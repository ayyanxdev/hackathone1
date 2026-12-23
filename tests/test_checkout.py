import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from ecomart.database import connect, init_db, seed_demo_catalog
from ecomart.services.checkout import place_order


class CheckoutTests(unittest.TestCase):
    def test_order_deducts_earliest_expiring_batch_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "eco.db"
            init_db(db_path)
            seed_demo_catalog(db_path)
            with connect(db_path) as conn:
                product_id = conn.execute("SELECT id FROM products WHERE barcode='101'").fetchone()[0]
                conn.execute(
                    "INSERT INTO batches(product_id,batch_code,quantity,initial_quantity,expiry_date) VALUES(?,?,?,?,?)",
                    (product_id, "M-LATER", 5, 5, (date.today() + timedelta(days=12)).isoformat()),
                )
                first_batch_id = conn.execute(
                    "SELECT id FROM batches WHERE product_id=? ORDER BY expiry_date LIMIT 1", (product_id,)
                ).fetchone()[0]
                before_first = conn.execute("SELECT quantity FROM batches WHERE id=?", (first_batch_id,)).fetchone()[0]
            result = place_order({int(product_id): 2}, "Test Shopper", payment_method="Card (simulated)", db_path=db_path)
            with connect(db_path) as conn:
                after_first = conn.execute("SELECT quantity FROM batches WHERE id=?", (first_batch_id,)).fetchone()[0]
                order_count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            self.assertEqual(after_first, before_first - 2)
            self.assertEqual(order_count, 1)
            self.assertTrue(result["order_ref"].startswith("ECO-"))
            self.assertEqual(result["payment_method"], "Card (simulated)")

    def test_insufficient_stock_does_not_create_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "eco.db"
            init_db(db_path)
            seed_demo_catalog(db_path)
            with connect(db_path) as conn:
                product_id = int(conn.execute("SELECT id FROM products WHERE barcode='101'").fetchone()[0])
            with self.assertRaises(ValueError):
                place_order({product_id: 999}, "Test Shopper", db_path=db_path)
            with connect(db_path) as conn:
                count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
