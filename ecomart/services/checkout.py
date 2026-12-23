"""FEFO checkout, order persistence and modeled impact calculations."""
from __future__ import annotations

from datetime import date
import uuid

from ecomart.database import transaction
from ecomart.services.pricing import discount_percent, effective_price, nearest_sellable_days


def _impact_for_item(unit: str, quantity: int, discounted: bool, plastic_free: bool) -> tuple[float, int]:
    # This deliberately preserves the original Java demo's estimate assumptions.
    unit_kg = 1.0 if unit.lower() == "kg" else 0.45
    food_kg = unit_kg * quantity if discounted else unit_kg * 0.25 * quantity
    points = (12 if discounted else 4) * quantity
    if plastic_free:
        points += 5 * quantity
    return food_kg, points


def place_order(cart: dict[int, int], customer_name: str, phone: str = "", address: str = "",
                payment_method: str = "Cash on delivery", meal_donation: bool = False,
                coins_to_use: int = 0, db_path=None) -> dict:
    if not cart:
        raise ValueError("Your cart is empty.")
    if not customer_name.strip():
        raise ValueError("Please enter the shopper name.")

    order_ref = f"ECO-{uuid.uuid4().hex[:8].upper()}"
    with transaction(db_path) as conn:
        prepared: list[dict] = []
        subtotal = 0.0
        food_saved = 0.0
        points_earned = 0

        for product_id, quantity in cart.items():
            quantity = int(quantity)
            if quantity <= 0:
                raise ValueError("Cart quantities must be positive.")
            product = conn.execute("SELECT * FROM products WHERE id=?", (int(product_id),)).fetchone()
            if not product:
                raise ValueError("A cart item is no longer available.")
            batches = conn.execute(
                "SELECT * FROM batches WHERE product_id=? AND quantity>0 AND date(expiry_date)>=date('now','localtime') ORDER BY expiry_date, id",
                (int(product_id),),
            ).fetchall()
            available = sum(int(batch["quantity"]) for batch in batches)
            if available < quantity:
                raise ValueError(f"Not enough sellable stock for {product['name']}. Available: {available}.")
            nearest = min((date.fromisoformat(batch["expiry_date"]) - date.today()).days for batch in batches)
            discount = discount_percent(nearest, int(product["alert_days"]))
            price = effective_price(float(product["price"]), nearest, int(product["alert_days"]))
            line_subtotal = price * quantity
            subtotal += line_subtotal
            unit_food_saved, unit_points = _impact_for_item(
                str(product["unit"]), quantity, discount > 0,
                any(token in str(product["packaging"]).lower() for token in ("plastic-free", "plastic free", "reusable", "recyclable", "paper", "cardboard")),
            )
            food_saved += unit_food_saved
            points_earned += unit_points
            prepared.append({
                "product": dict(product), "quantity": quantity, "price": price,
                "subtotal": line_subtotal, "batches": [dict(batch) for batch in batches],
            })

        customer = None
        phone_clean = phone.strip() or None
        if phone_clean:
            customer = conn.execute("SELECT * FROM customers WHERE phone=?", (phone_clean,)).fetchone()
        if customer:
            customer_id = int(customer["id"])
            available_coins = int(customer["leaf_coins"])
        else:
            cur = conn.execute(
                "INSERT INTO customers(name,phone) VALUES(?,?)",
                (customer_name.strip(), phone_clean),
            )
            customer_id = int(cur.lastrowid)
            available_coins = 0
        coins = max(0, min(int(coins_to_use), available_coins, int(subtotal)))
        meal_amount = 50 if meal_donation else 0
        total_paid = max(0.0, subtotal - coins) + meal_amount
        points_earned += 20 if meal_donation else 0
        co2_saved = food_saved * 2.5

        cur = conn.execute(
            "INSERT INTO orders(order_ref,customer_id,customer_name,delivery_address,payment_method,total_paid,coins_used,meal_donation,food_saved_kg,co2_saved_kg,eco_points_earned) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (order_ref, customer_id, customer_name.strip(), address.strip(), payment_method,
             round(total_paid, 2), coins, meal_amount, round(food_saved, 2), round(co2_saved, 2), points_earned),
        )
        order_id = int(cur.lastrowid)

        for item in prepared:
            remaining = int(item["quantity"])
            for batch in item["batches"]:
                if remaining <= 0:
                    break
                take = min(remaining, int(batch["quantity"]))
                conn.execute("UPDATE batches SET quantity=quantity-? WHERE id=?", (take, int(batch["id"])))
                remaining -= take
            product = item["product"]
            conn.execute(
                "INSERT INTO order_items(order_id,product_id,product_name,quantity,unit,unit_price,subtotal,markdown_percent) VALUES(?,?,?,?,?,?,?,?)",
                (order_id, int(product["id"]), product["name"], int(item["quantity"]), product["unit"],
                 float(item["price"]), round(float(item["subtotal"]), 2),
                 discount_percent(nearest_sellable_days(item["batches"]), int(product["alert_days"]))),
            )

        conn.execute(
            "UPDATE customers SET name=?, leaf_coins=MAX(0,leaf_coins-?)+?, eco_points=eco_points+?, order_streak=order_streak+1 WHERE id=?",
            (customer_name.strip(), coins, points_earned, points_earned, customer_id),
        )

    return {
        "order_ref": order_ref,
        "subtotal": round(subtotal, 2),
        "coins_used": coins,
        "meal_donation": meal_amount,
        "total_paid": round(total_paid, 2),
        "food_saved_kg": round(food_saved, 2),
        "co2_saved_kg": round(co2_saved, 2),
        "eco_points_earned": points_earned,
        "item_count": sum(int(row["quantity"]) for row in prepared),
        "payment_method": payment_method,
    }


def get_customer_wallet(phone: str, db_path=None) -> dict | None:
    from ecomart.database import connect
    if not phone.strip():
        return None
    with connect(db_path) as conn:
        row = conn.execute("SELECT name,phone,leaf_coins,eco_points,order_streak FROM customers WHERE phone=?", (phone.strip(),)).fetchone()
    return dict(row) if row else None
