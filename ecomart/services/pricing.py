"""Expiry markdown strategy ported from the original EcoMart rules."""
from __future__ import annotations

from datetime import date
from typing import Iterable


def days_until(expiry_date: str, today: date | None = None) -> int:
    return (date.fromisoformat(expiry_date) - (today or date.today())).days


def nearest_sellable_days(batches: Iterable[dict], today: date | None = None) -> int | None:
    remaining = [
        days_until(str(b["expiry_date"]), today)
        for b in batches
        if int(b["quantity"]) > 0 and days_until(str(b["expiry_date"]), today) >= 0
    ]
    return min(remaining) if remaining else None


def discount_percent(nearest_days: int | None, alert_days: int) -> int:
    if nearest_days is None:
        return 0
    if nearest_days <= 2:
        return 50
    if nearest_days <= 5:
        return 35
    if nearest_days <= alert_days or nearest_days <= 10:
        return 20
    return 0


def effective_price(base_price: float, nearest_days: int | None, alert_days: int) -> float:
    discount = discount_percent(nearest_days, alert_days)
    return round(float(base_price) * (1 - discount / 100), 2)


def freshness_status(category: str, days_left: int | None, unfresh_days: int = 2) -> str:
    if days_left is None:
        return "OUT OF STOCK"
    if days_left < 0:
        return "EXPIRED"
    if category.lower() in {"fruit", "vegetable"} and days_left <= unfresh_days:
        return "UNFRESH SOON"
    if days_left <= 2:
        return "RESCUE NOW"
    if days_left <= 5:
        return "WATCH SOON"
    return "FRESH"
