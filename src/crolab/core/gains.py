"""What a change brings in a month, because that is what a client counts in."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from crolab.core.counts import Sales
from crolab.core.outcomes import Look
from crolab.plans import Measure

_DAYS_IN_A_MONTH = 365.25 / 12


@dataclass(frozen=True, slots=True)
class Gain:
    """In a month like those that were counted."""

    orders: float
    revenue: Decimal
    # The true number of orders lies between these two, 95 times out of 100, if nothing but chance
    # has moved it. None if only a survey knows it.
    likely: tuple[float, float] | None


def a_month(number: float, weeks: int) -> float:
    return number * _DAYS_IN_A_MONTH / (7 * weeks)


def gain_from(look: Look, sales: Sales, weeks: int) -> Gain | None:
    """If everybody sees the new version of an A/B test, and orders as often as half of them did.

    `sales` are those of the weeks in which it ran. Whoever did not agree to be counted is taken to
    do as the others. None if nobody can say by how much more they order.
    """
    change = look.change(Measure.ORDER)
    of_visitors, seen = look.old.bought.value, sales.seen.value
    average = look.old.average_order.value
    if not (change and of_visitors and seen and average):
        return None
    now = a_month(of_visitors * look.visitors / seen, weeks)
    return Gain(
        orders=now * change.value,
        revenue=Decimal(now * change.value) * average,
        likely=(now * change.low, now * change.high),
    )
