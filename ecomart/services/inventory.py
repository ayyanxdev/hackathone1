"""Inventory queries and store-manager operations."""
from __future__ import annotations

from datetime import date, timedelta
import sqlite3
from typing import Any

from ecomart.database import connect, transaction
from ecomart.services.pricing import discount_percent, effective_price, freshness_status, nearest_sellable_days


def list_products(search: str = "", category: str = "All", show_out_of_stock: bool = False) -> list[dict[str, Any]]:
    with connect() as conn:
        query = """
            SELECT p.*, COALESCE(SUM(CASE WHEN date(b.expiry_date) >= date('now','localtime') THEN b.quantity ELSE 0 END),0) AS sellable_stock,
                   COALESCE(SUM(b.quantity),0) AS total_stock,
                   MIN(CASE WHEN b.quantity > 0 AND date(b.expiry_date) >= date('now','localtime') THEN b.expiry_date END) AS next_expiry
            FROM products p LEFT JOIN batches b ON b.product_id=p.id
        """
        filters: list[str] = []
        params: list[Any] = []
        if search.strip():
            filters.append("(lower(p.name) LIKE ? OR lower(p.barcode) LIKE ?)")
            like = f"%{search.strip().lower()}%"
            params.extend([like, like])
        if category != "All":
            filters.append("p.category = ?")
            params.append(category)
        if filters:
            query += " WHERE " + " AND ".join(filters)
        query += " GROUP BY p.id ORDER BY p.name COLLATE NOCASE"
        rows = [dict(row) for row in conn.execute(query, params).fetchall()]
    products: list[dict[str, Any]] = []
    for product in rows:
        batches = get_batches(int(product["id"]))
        nearest = nearest_sellable_days(batches)
        product["nearest_days"] = nearest
        product["discount_percent"] = discount_percent(nearest, int(product["alert_days"]))
        product["deal_price"] = effective_price(float(product["price"]), nearest, int(product["alert_days"]))
        product["freshness"] = freshness_status(product["category"], nearest, int(product["unfresh_days"]))
        if show_out_of_stock or int(product["sellable_stock"]) > 0:
            products.append(product)
    return products


def get_product(product_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
    return dict(row) if row else None


def get_batches(product_id: int) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM batches WHERE product_id=? ORDER BY expiry_date, id", (product_id,)
        ).fetchall()
    return [dict(row) for row in rows]


def add_product(name: str, barcode: str, category: str, price: float, unit: str,
                quantity: int, expiry_date: date, packaging: str, alert_days: int = 5,
                unfresh_days: int = 2) -> int:
    if not name.strip() or not barcode.strip():
        raise ValueError("Product name and SKU/barcode are required.")
    if price < 0 or quantity < 0:
        raise ValueError("Price and quantity cannot be negative.")
    with transaction() as conn:
        cur = conn.execute(
            "INSERT INTO products(name,barcode,category,price,unit,alert_days,unfresh_days,packaging) VALUES(?,?,?,?,?,?,?,?)",
            (name.strip(), barcode.strip(), category, price, unit, alert_days, unfresh_days, packaging.strip() or "Unknown"),
        )
        product_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO batches(product_id,batch_code,quantity,initial_quantity,expiry_date) VALUES(?,?,?,?,?)",
            (product_id, f"B-{date.today():%y%m%d}", quantity, quantity, expiry_date.isoformat()),
        )
    return product_id


def add_batch(product_id: int, batch_code: str, quantity: int, expiry_date: date) -> None:
    if quantity <= 0:
        raise ValueError("Batch quantity must be greater than zero.")
    with transaction() as conn:
        exists = conn.execute("SELECT id FROM products WHERE id=?", (product_id,)).fetchone()
        if not exists:
            raise ValueError("Product not found.")
        conn.execute(
            "INSERT INTO batches(product_id,batch_code,quantity,initial_quantity,expiry_date) VALUES(?,?,?,?,?)",
            (product_id, batch_code.strip() or f"B-{date.today():%y%m%d}", quantity, quantity, expiry_date.isoformat()),
        )


def update_price(product_id: int, price: float) -> None:
    if price < 0:
        raise ValueError("Price cannot be negative.")
    with transaction() as conn:
        conn.execute("UPDATE products SET price=? WHERE id=?", (price, product_id))
