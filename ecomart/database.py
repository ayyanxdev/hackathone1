"""SQLite persistence and safe demo-data seeding."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator

from ecomart.config import DB_PATH

class ClosingConnection(sqlite3.Connection):
    """SQLite connection whose context manager also closes the handle."""
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    barcode TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    price REAL NOT NULL CHECK(price >= 0),
    unit TEXT NOT NULL,
    alert_days INTEGER NOT NULL DEFAULT 5,
    unfresh_days INTEGER NOT NULL DEFAULT 2,
    packaging TEXT NOT NULL DEFAULT 'Unknown',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    batch_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity >= 0),
    initial_quantity INTEGER NOT NULL DEFAULT 0,
    expiry_date TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_batches_product_expiry ON batches(product_id, expiry_date);
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT UNIQUE,
    leaf_coins INTEGER NOT NULL DEFAULT 0,
    eco_points INTEGER NOT NULL DEFAULT 0,
    order_streak INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_ref TEXT NOT NULL UNIQUE,
    customer_id INTEGER REFERENCES customers(id),
    customer_name TEXT NOT NULL,
    delivery_address TEXT NOT NULL DEFAULT '',
    payment_method TEXT NOT NULL,
    total_paid REAL NOT NULL,
    coins_used INTEGER NOT NULL DEFAULT 0,
    meal_donation INTEGER NOT NULL DEFAULT 0,
    food_saved_kg REAL NOT NULL DEFAULT 0,
    co2_saved_kg REAL NOT NULL DEFAULT 0,
    eco_points_earned INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'ACCEPTED',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER REFERENCES products(id),
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit TEXT NOT NULL,
    unit_price REAL NOT NULL,
    subtotal REAL NOT NULL,
    markdown_percent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS recoveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recovery_ref TEXT NOT NULL UNIQUE,
    product_id INTEGER REFERENCES products(id),
    product_name TEXT NOT NULL,
    batch_id INTEGER REFERENCES batches(id),
    quantity INTEGER NOT NULL,
    recovery_type TEXT NOT NULL,
    partner_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    estimated_value REAL NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS ai_activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feature TEXT NOT NULL,
    provider_mode TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15, check_same_thread=False, factory=ClosingConnection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def transaction(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | Path | None = None) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        # Small additive migrations for databases created by an earlier demo build.
        batch_columns = {row["name"] for row in conn.execute("PRAGMA table_info(batches)").fetchall()}
        if "initial_quantity" not in batch_columns:
            conn.execute("ALTER TABLE batches ADD COLUMN initial_quantity INTEGER NOT NULL DEFAULT 0")
            conn.execute("UPDATE batches SET initial_quantity=quantity")
        item_columns = {row["name"] for row in conn.execute("PRAGMA table_info(order_items)").fetchall()}
        if "markdown_percent" not in item_columns:
            conn.execute("ALTER TABLE order_items ADD COLUMN markdown_percent INTEGER NOT NULL DEFAULT 0")


def seed_demo_catalog(db_path: str | Path | None = None) -> None:
    """Seed a clearly synthetic catalog only when the product table is empty."""
    catalog = [
        # name, barcode, category, price, unit, alert, unfresh, packaging, batch, qty, days left
        ("Organic Milk", "101", "Dairy", 220, "pack", 5, 2, "recyclable carton", "M1", 14, 2),
        ("Greek Yogurt", "108", "Dairy", 180, "pack", 5, 2, "reusable glass", "Y1", 12, 7),
        ("Cheddar Cheese", "106", "Dairy", 450, "pack", 7, 2, "paper wrap", "C1", 8, 16),
        ("Fresh Cream", "112", "Dairy", 300, "pack", 3, 2, "plastic", "CR1", 6, 1),
        ("Desi Butter", "124", "Dairy", 420, "pack", 5, 2, "paper wrap", "BT1", 10, 24),
        ("Chicken Breast", "107", "Meat", 700, "kg", 3, 2, "plastic tray", "CH1", 7, 2),
        ("Lean Beef Mince", "125", "Meat", 920, "kg", 3, 2, "sealed chilled tray", "BF1", 9, 5),
        ("Whole Wheat Bread", "102", "Bakery", 150, "pack", 3, 2, "paper bag", "B1", 10, 1),
        ("Butter Croissant", "120", "Bakery", 190, "pack", 2, 2, "paper bag", "BC1", 12, 2),
        ("Dark Chocolate Muffins", "126", "Bakery", 290, "pack", 2, 2, "paper box", "MF1", 8, 4),
        ("Garlic Naan Pack", "127", "Bakery", 180, "pack", 2, 2, "plastic-free", "GN1", 15, 9),
        ("Oatmeal Cookies", "121", "Bakery", 260, "pack", 10, 2, "plastic-free", "OC1", 15, 45),
        ("Farm Eggs", "103", "Dairy", 400, "pack", 7, 2, "reusable carton", "E1", 16, 12),
        ("Red Apples", "114", "Fruit", 220, "kg", 5, 3, "plastic-free", "A1", 12, 2),
        ("Fresh Bananas", "122", "Fruit", 140, "kg", 4, 2, "plastic-free", "BN1", 18, 6),
        ("Sweet Strawberries", "128", "Fruit", 380, "kg", 2, 1, "plastic-free", "ST1", 10, 1),
        ("Kinnow Oranges", "129", "Fruit", 180, "kg", 4, 2, "reusable mesh", "OR1", 16, 18),
        ("Honey Mangoes", "130", "Fruit", 320, "kg", 3, 1, "plastic-free", "MG1", 14, 14),
        ("Vine Tomatoes", "104", "Vegetable", 160, "kg", 4, 2, "paper bag", "T1", 20, 5),
        ("Crunchy Carrots", "131", "Vegetable", 120, "kg", 3, 2, "plastic-free", "CR2", 14, 15),
        ("Green Bell Peppers", "132", "Vegetable", 190, "kg", 3, 2, "plastic-free", "BP1", 9, 8),
        ("Red Onions", "115", "Vegetable", 130, "kg", 10, 2, "plastic-free", "O1", 25, 45),
        ("Farm Potatoes", "116", "Vegetable", 95, "kg", 8, 2, "plastic-free", "P1", 22, 36),
        ("Baby Spinach", "109", "Vegetable", 110, "kg", 2, 1, "plastic", "SP1", 6, -1),
        ("Basmati Rice", "110", "Grocery", 350, "pack", 30, 2, "recyclable bag", "R1", 30, 240),
        ("Whole Flour", "117", "Grocery", 180, "pack", 30, 2, "paper bag", "F1", 20, 180),
        ("Organic Red Lentils", "133", "Grocery", 310, "pack", 20, 2, "paper bag", "DL1", 22, 160),
        ("Wildflower Honey", "134", "Grocery", 780, "pack", 30, 2, "reusable glass", "HN1", 12, 360),
        ("Olive Oil", "123", "Grocery", 850, "pack", 30, 2, "reusable bottle", "OL1", 10, 320),
        ("Bamboo Toothbrush", "135", "Household", 280, "pack", 30, 2, "plastic-free", "BM1", 18, 400),
        ("Herbal Soap", "113", "Household", 90, "pack", 30, 2, "plastic-free", "SO1", 14, 400),
    ]
    with transaction(db_path) as conn:
        if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] > 0:
            return
        for row in catalog:
            name, barcode, category, price, unit, alert, unfresh, packaging, batch, qty, days_left = row
            cur = conn.execute(
                "INSERT INTO products(name,barcode,category,price,unit,alert_days,unfresh_days,packaging) VALUES(?,?,?,?,?,?,?,?)",
                (name, barcode, category, price, unit, alert, unfresh, packaging),
            )
            expiry = (date.today() + timedelta(days=days_left)).isoformat()
            conn.execute(
                "INSERT INTO batches(product_id,batch_code,quantity,initial_quantity,expiry_date) VALUES(?,?,?,?,?)",
                (cur.lastrowid, batch, qty, qty, expiry),
            )
            # A second near-future batch makes the expiry/FEFO workflow more realistic.
            if name == "Baby Spinach":
                conn.execute(
                    "INSERT INTO batches(product_id,batch_code,quantity,initial_quantity,expiry_date) VALUES(?,?,?,?,?)",
                    (cur.lastrowid, "SP2", 10, 10, (date.today() + timedelta(days=2)).isoformat()),
                )


def get_db_health(db_path: str | Path | None = None) -> dict[str, int]:
    with connect(db_path) as conn:
        return {
            "products": int(conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]),
            "batches": int(conn.execute("SELECT COUNT(*) FROM batches").fetchone()[0]),
            "orders": int(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]),
            "recoveries": int(conn.execute("SELECT COUNT(*) FROM recoveries").fetchone()[0]),
        }
