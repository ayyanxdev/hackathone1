import tempfile
import unittest
from pathlib import Path

from ecomart.database import connect, init_db, seed_demo_catalog


class DatabaseTests(unittest.TestCase):
    def test_demo_catalog_seeds_only_when_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "eco.db"
            init_db(db_path)
            seed_demo_catalog(db_path)
            with connect(db_path) as conn:
                first = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            seed_demo_catalog(db_path)
            with connect(db_path) as conn:
                second = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            self.assertGreaterEqual(first, 25)
            self.assertEqual(first, second)

    def test_products_have_batch_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "eco.db"
            init_db(db_path)
            seed_demo_catalog(db_path)
            with connect(db_path) as conn:
                count = conn.execute("SELECT COUNT(*) FROM batches").fetchone()[0]
            self.assertGreaterEqual(count, 25)


if __name__ == "__main__":
    unittest.main()
