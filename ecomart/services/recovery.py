"""Donation / biomass recommendations and simple recovery tracking."""
from __future__ import annotations

from datetime import date
import uuid

from ecomart.database import connect, transaction
from ecomart.services.inventory import list_products, get_batches

DONATION_PARTNERS = [
    {"name": "Community Langar Kitchen (demo)", "type": "Langar", "distance": 0.6, "min_days": 0,
     "categories": {"Vegetable", "Meat", "Grocery", "Bakery", "Fruit"}},
    {"name": "Neighbourhood Care Home (demo)", "type": "Orphanage", "distance": 1.8, "min_days": 1,
     "categories": {"Dairy", "Bakery", "Fruit", "Grocery"}},
    {"name": "Community Support Centre (demo)", "type": "Community", "distance": 2.5, "min_days": 1,
     "categories": {"Dairy", "Bakery", "Fruit", "Grocery", "Vegetable"}},
    {"name": "Senior Support Home (demo)", "type": "Old age home", "distance": 3.2, "min_days": 1,
     "categories": {"Dairy", "Bakery", "Fruit", "Grocery"}},
]
BIOMASS_PARTNERS = [
    {"name": "BioGas Partner (demo)", "distance": 4.5, "categories": {"Vegetable", "Fruit", "Bakery", "Dairy", "Meat", "Grocery"}},
    {"name": "Compost Works (demo)", "distance": 9.0, "categories": {"Vegetable", "Fruit", "Bakery"}},
]


def recovery_suggestions() -> list[dict]:
    suggestions: list[dict] = []
    for product in list_products(show_out_of_stock=True):
        if product["category"] == "Household":
            continue
        for batch in get_batches(int(product["id"])):
            quantity = int(batch["quantity"])
            if quantity <= 0:
                continue
            days = (date.fromisoformat(batch["expiry_date"]) - date.today()).days
            category = product["category"]
            if days < 0:
                partner = next((p for p in BIOMASS_PARTNERS if category in p["categories"]), None)
                if partner:
                    suggestions.append(_suggestion(product, batch, "Biomass", partner, 0.0,
                                                   f"Expired {abs(days)} day(s) ago. Do not donate or sell for human consumption."))
            elif category in {"Fruit", "Vegetable"} and days <= int(product["unfresh_days"]):
                partner = next((p for p in BIOMASS_PARTNERS if category in p["categories"]), None)
                if partner:
                    sale_value = float(product["price"]) * 0.60 * quantity
                    suggestions.append(_suggestion(product, batch, "Biomass sale", partner, sale_value,
                                                   f"Produce is near its freshness threshold; estimated biomass sale at 60% of listed unit price."))
            elif days <= 2:
                partner = next((p for p in DONATION_PARTNERS
                                if category in p["categories"] and days >= int(p["min_days"])), None)
                if partner:
                    suggestions.append(_suggestion(product, batch, "Donation", partner, 0.0,
                                                   f"Safe-to-donate demo rule: {days} day(s) left and partner accepts this category."))
                else:
                    partner = next((p for p in BIOMASS_PARTNERS if category in p["categories"]), None)
                    if partner:
                        suggestions.append(_suggestion(product, batch, "Biomass", partner, 0.0,
                                                       "No suitable donation partner found; route away from human consumption if unsafe."))
    return sorted(suggestions, key=lambda s: (s["days_left"], s["product_name"]))


def _suggestion(product: dict, batch: dict, kind: str, partner: dict, value: float, note: str) -> dict:
    days = (date.fromisoformat(batch["expiry_date"]) - date.today()).days
    return {
        "product_id": int(product["id"]), "product_name": product["name"],
        "batch_id": int(batch["id"]), "batch_code": batch["batch_code"],
        "quantity": int(batch["quantity"]), "days_left": days, "type": kind,
        "partner": partner["name"], "distance": float(partner["distance"]),
        "estimated_value": round(value, 2), "note": note,
    }


def approve_recovery(suggestion: dict, quantity: int) -> str:
    quantity = int(quantity)
    if quantity <= 0 or quantity > int(suggestion["quantity"]):
        raise ValueError("Choose a quantity that is available in this batch.")
    reference = f"REC-{uuid.uuid4().hex[:7].upper()}"
    with transaction() as conn:
        batch = conn.execute("SELECT quantity FROM batches WHERE id=?", (int(suggestion["batch_id"]),)).fetchone()
        if not batch or int(batch["quantity"]) < quantity:
            raise ValueError("Stock changed. Refresh suggestions and try again.")
        conn.execute("UPDATE batches SET quantity=quantity-? WHERE id=?", (quantity, int(suggestion["batch_id"])))
        estimated = float(suggestion["estimated_value"]) * quantity / max(1, int(suggestion["quantity"]))
        conn.execute(
            "INSERT INTO recoveries(recovery_ref,product_id,product_name,batch_id,quantity,recovery_type,partner_name,estimated_value,note) VALUES(?,?,?,?,?,?,?,?,?)",
            (reference, int(suggestion["product_id"]), suggestion["product_name"], int(suggestion["batch_id"]),
             quantity, suggestion["type"], suggestion["partner"], round(estimated, 2), suggestion["note"]),
        )
    return reference


def list_recoveries() -> list[dict]:
    with connect() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM recoveries ORDER BY id DESC").fetchall()]


def update_recovery_status(recovery_id: int, status: str) -> None:
    allowed = {"PENDING", "CONFIRMED", "COLLECTED", "CANCELLED"}
    if status not in allowed:
        raise ValueError("Invalid recovery status.")
    with transaction() as conn:
        row = conn.execute("SELECT * FROM recoveries WHERE id=?", (recovery_id,)).fetchone()
        if not row:
            raise ValueError("Recovery record not found.")
        if row["status"] in {"COLLECTED", "CANCELLED"}:
            raise ValueError("A closed recovery cannot be changed.")
        if status == "CANCELLED":
            conn.execute("UPDATE batches SET quantity=quantity+? WHERE id=?", (int(row["quantity"]), int(row["batch_id"])))
        conn.execute("UPDATE recoveries SET status=? WHERE id=?", (status, recovery_id))
