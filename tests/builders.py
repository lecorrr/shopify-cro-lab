"""Hits and orders that differ from an ordinary one in what the test is about."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import count
from typing import Any

from crolab.contracts import Device, Hit, HitName, Order

NOON = datetime(2026, 9, 9, 12, tzinfo=UTC)
CHECKOUT = "checkout-0001"
_numbers = count(1)


def hit(name: HitName = HitName.PAGE_VIEWED, *, minutes: float = 0, **changes: Any) -> Hit:
    usual: dict[str, Any] = {
        "id": f"event-{next(_numbers):06}",
        "at": NOON + timedelta(minutes=minutes),
        "visitor": "visitor-0001",
        "device": Device.PHONE,
        "path": "/",
    }
    return Hit.model_validate(usual | {"name": name} | changes)


def order(**changes: Any) -> Order:
    usual: dict[str, Any] = {
        "order_id": 5001,
        "name": "#1001",
        "created_at": NOON,
        "updated_at": NOON,
        "cancelled_at": None,
        "is_test": False,
        "checkout": CHECKOUT,
        "subtotal": Decimal("59.90"),
        "delivery": Decimal("5.95"),
        "currency": "EUR",
    }
    return Order(**usual | changes)
