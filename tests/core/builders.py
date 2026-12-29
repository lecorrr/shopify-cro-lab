"""Counts for a baseline of four weeks, without a database."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from crolab.contracts import Device
from crolab.core.baseline import Baseline, build_baseline
from crolab.core.channels import Channel
from crolab.core.counts import DayOfOrders, VisitCount
from crolab.core.funnel import Step
from crolab.core.periods import Period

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


def orders(number: int, *, week: int, seen: int = 0) -> DayOfOrders:
    day = MONDAY + timedelta(weeks=week - 1, days=2)
    return DayOfOrders(day, number, seen, Decimal(50) * number, Decimal("5.95") * number)


def build(*counts: VisitCount, days: tuple[DayOfOrders, ...] = ()) -> Baseline:
    return build_baseline(FOUR_WEEKS, list(counts), list(days))
