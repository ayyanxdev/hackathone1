"""Impact and operations metrics. Impact multipliers are demo assumptions, not measurements."""
from __future__ import annotations

from ecomart.database import connect


def dashboard_metrics() -> dict:
    with connect() as conn:
        orders = conn.execute(
            "SELECT COUNT(*) orders, COALESCE(SUM(food_saved_kg),0) food_saved, COALESCE(SUM(co2_saved_kg),0) co2_saved, COALESCE(SUM(total_paid),0) revenue, COALESCE(SUM(meal_donation),0) meals FROM orders WHERE status!='CANCELLED'"
        ).fetchone()
        recovery = conn.execute(
            "SELECT COALESCE(SUM(quantity),0) qty, COUNT(*) records, COALESCE(SUM(estimated_value),0) value FROM recoveries WHERE status!='CANCELLED'"
        ).fetchone()
        stock = conn.execute(
            "SELECT COALESCE(SUM(b.quantity),0) units, COUNT(DISTINCT p.id) products FROM products p LEFT JOIN batches b ON b.product_id=p.id AND date(b.expiry_date)>=date('now','localtime')"
        ).fetchone()
        urgency = conn.execute(
            "SELECT COUNT(DISTINCT p.id) FROM products p JOIN batches b ON b.product_id=p.id WHERE b.quantity>0 AND date(b.expiry_date)>=date('now','localtime') AND julianday(b.expiry_date)-julianday(date('now','localtime'))<=2"
        ).fetchone()[0]
        near_expiry = conn.execute(
            "SELECT COUNT(*) FROM batches WHERE quantity>0 AND date(expiry_date)>=date('now','localtime') AND julianday(expiry_date)-julianday(date('now','localtime'))<=5"
        ).fetchone()[0]
        risk = conn.execute(
            "SELECT COALESCE(SUM(initial_quantity),0) starting, COALESCE(SUM(quantity),0) remaining "
            "FROM batches WHERE date(expiry_date)<=date('now','localtime','+5 days')"
        ).fetchone()
        rescue_sales = conn.execute(
            "SELECT COALESCE(SUM(oi.quantity),0) FROM order_items oi JOIN orders o ON o.id=oi.order_id "
            "WHERE oi.markdown_percent>0 AND o.status!='CANCELLED'"
        ).fetchone()[0]
        donated = conn.execute(
            "SELECT COALESCE(SUM(quantity),0) FROM recoveries WHERE recovery_type='Donation' AND status!='CANCELLED'"
        ).fetchone()[0]
        biomass = conn.execute(
            "SELECT COALESCE(SUM(quantity),0) FROM recoveries WHERE recovery_type LIKE 'Biomass%' AND status!='CANCELLED'"
        ).fetchone()[0]
        return {
            "orders": int(orders["orders"]), "food_saved_kg": round(float(orders["food_saved"]), 2),
            "co2_saved_kg": round(float(orders["co2_saved"]), 2), "revenue": round(float(orders["revenue"]), 2),
            "meals": int(orders["meals"] // 50), "recovered_units": int(recovery["qty"]),
            "recovery_records": int(recovery["records"]), "biomass_value": round(float(recovery["value"]), 2),
            "stock_units": int(stock["units"]), "products": int(stock["products"]),
            "urgent_products": int(urgency), "near_expiry_batches": int(near_expiry),
            "starting_at_risk_units": int(risk["starting"]), "remaining_at_risk_units": int(risk["remaining"]),
            "rescue_sale_units": int(rescue_sales), "donated_units": int(donated), "biomass_units": int(biomass),
        }


def order_history() -> list[dict]:
    with connect() as conn:
        return [dict(row) for row in conn.execute(
            "SELECT date(created_at) day, COUNT(*) orders, SUM(total_paid) revenue, SUM(food_saved_kg) food_saved_kg FROM orders WHERE status!='CANCELLED' GROUP BY date(created_at) ORDER BY day"
        ).fetchall()]


def category_stock() -> list[dict]:
    with connect() as conn:
        return [dict(row) for row in conn.execute(
            "SELECT p.category, SUM(b.quantity) units FROM products p LEFT JOIN batches b ON b.product_id=p.id AND date(b.expiry_date)>=date('now','localtime') GROUP BY p.category ORDER BY units DESC"
        ).fetchall()]
