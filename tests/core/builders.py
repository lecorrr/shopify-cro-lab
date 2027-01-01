"""Counts of four weeks, what a walk has found and what somebody says to it, and an A/B test."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from crolab.contracts import Device
from crolab.core.baseline import Baseline, build_baseline
from crolab.core.channels import Channel
from crolab.core.counts import DayOfOrders, PathCount, VisitCount
from crolab.core.funnel import Step
from crolab.core.outcomes import Group, Look
from crolab.core.periods import Period
from crolab.facts import Facts, Page
from crolab.findings import Finding, How
from crolab.plans import Plan

MONDAY = date(2026, 9, 7)
FOUR_WEEKS = Period(MONDAY, 4)


def visits(number: int, step: Step = Step.VISIT, *, week: int = 1, **changes: Any) -> VisitCount:
    usual: dict[str, Any] = {
        "day": MONDAY + timedelta(weeks=week - 1, days=2),
        "device": Device.PHONE,
        "channel": Channel.DIRECT,
        "country": None,
        "revenue": Decimal(0),
    }
    return VisitCount(furthest_step=step, visits=number, **usual | changes)


def paths(number: int, step: Step = Step.VISIT, **changes: Any) -> PathCount:
    usual: dict[str, Any] = {
        "device": Device.PHONE,
        "first_product": None,
        "goods": None,
        "country": None,
        "revenue": Decimal(0),
    }
    return PathCount(furthest_step=step, visits=number, **usual | changes)


def orders(number: int, *, week: int, seen: int = 0) -> DayOfOrders:
    day = MONDAY + timedelta(weeks=week - 1, days=2)
    return DayOfOrders(day, number, seen, Decimal(50) * number, Decimal("5.95") * number)


def build(*counts: VisitCount, days: tuple[DayOfOrders, ...] = ()) -> Baseline:
    return build_baseline(FOUR_WEEKS, list(counts), list(days))


def facts(**changes: Any) -> Facts:
    """Of a shop that breaks no rule."""
    usual: dict[str, Any] = {
        "shop": "https://shop.example",
        "walked_on": MONDAY,
        "loading": [{"page": Page.HOME, "largest_after": 2.5, "shift": 0}],
        "pictures": [
            {
                "page": Page.PRODUCT,
                "device": Device.PHONE,
                "megabytes": 0.4,
                "sent_width": 1200,
                "shown_width": 600,
            }
        ],
        "way_to_products": {"phone": 1, "computer": 0.6},
        "price": {"phone": 1, "computer": 0.4},
        "button_to_buy": {"phone": 2, "computer": 0.7},
        "button_to_checkout": {"phone": 1.3, "computer": 2},
        "barriers": [],
        "cards": {"shown": 12, "with_picture": 12, "with_name": 12, "with_price": 12},
        "products": [product()],
        "cookie_question": {
            "agree": {"says": "Yes", "look": "black"},
            "refuse": {"says": "No", "look": "black"},
        },
        "pop_ups": [],
        "asks_for_a_code": False,
        "links": [
            {"says": "Contact", "path": "/pages/contact"},
            {"says": "Your data", "path": "/policies/privacy-policy"},
            {"says": "Terms of service", "path": "/policies/terms"},
            {"says": "Returns", "path": "/pages/returns"},
            {"says": "Withdraw from contract here", "path": "/pages/withdraw"},
        ],
        "checkout": checkout(),
    }
    return Facts.model_validate(usual | changes)


def product(**changes: Any) -> dict[str, Any]:
    usual = {
        "id": "8101",
        "title": "Low Tide",
        "pictures": 3,
        "variants_in_stock": 9,
        "opens_in_stock": True,
    }
    return usual | changes


def checkout(**changes: Any) -> dict[str, Any]:
    """The delivery costs €5.95, and the cart says so already."""
    usual = {
        "goods": "29.00",
        "total": "34.95",
        "stops": [
            {"page": Page.PRODUCT, "amounts": ["29.00"]},
            {"page": Page.CART, "amounts": ["29.00", "5.95"]},
            {"page": Page.PAYMENT, "amounts": ["29.00", "5.95", "34.95"]},
        ],
        "ways_to_pay": {"NL": ["card", "iDEAL"], "FR": ["card"]},
    }
    return usual | changes


def finding(*rules: str, **changes: Any) -> Finding:
    usual: dict[str, Any] = {
        "rules": rules,
        "title": f"Something about {' and '.join(rules)}",
        "why": "It costs orders.",
        "change": "Mend it.",
        "how": How.DO,
        "because": "Nobody will miss it.",
        "days": 1,
    }
    return Finding.model_validate(usual | changes)


def group(buyers: int, *, of: int = 7000, carts: int = 800, each: int = 60) -> Group:
    return Group(of, carts, buyers, Decimal(buyers * each), Decimal(buyers * each**2))


def look(old: Group, new: Group) -> Look:
    return Look(old, new, saw_both=20)


def plan(**changes: Any) -> Plan:
    usual: dict[str, Any] = {
        "title": "A button that is higher up",
        "written": MONDAY - timedelta(days=4),
        "begins": MONDAY,
        "weeks": 4,
        "decides": "order",
        "why": "It is far down.",
        "change": "Move it up.",
        "expect": "More orders.",
        "then": {"won": "Keep it.", "lost": "Drop it.", "undecided": "Drop it too."},
        "draft": {"theme": 101, "settings": {"button": "high"}},
    }
    return Plan.model_validate(usual | changes)
