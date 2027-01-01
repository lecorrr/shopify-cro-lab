"""Plays A/B tests a thousand times each, to see what the rules are worth by which they are judged.

One test alone does not show it, because chance has a part in how it ends.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from itertools import accumulate
from random import Random

from crolab.core.outcomes import Group, Look, Outcome, judge
from crolab.plans import After, Measure, Plan
from lab.shoppers.versions import Expected

TIMES = 1_000
_NOBODY = Group(0, 0, 0, Decimal(0), Decimal(0))


@dataclass(frozen=True, slots=True)
class FalseAlarms:
    """How many of them find a difference between two versions that are the same."""

    judged_once: int
    looked_at_every_day: int
    by_our_rules: int


class _Visitors:
    """Everybody who sees one of the versions, with all that they have done so far."""

    def __init__(self, random: Random, expected: Expected) -> None:
        self._random, self._carts = random, expected.carts
        self._orders_of_carts = expected[Measure.ORDER] / expected.carts
        self._worths = list(expected.orders)
        self._weights = list(accumulate(expected.orders.values()))
        self.group = _NOBODY

    def come(self, number: int) -> None:
        carts = self._random.binomialvariate(number, self._carts)
        buyers = self._random.binomialvariate(carts, self._orders_of_carts)
        spent = self._random.choices(self._worths, cum_weights=self._weights, k=buyers)
        so_far = self.group
        self.group = Group(
            visitors=so_far.visitors + number,
            carts=so_far.carts + carts,
            buyers=so_far.buyers + buyers,
            revenue=so_far.revenue + sum(spent),
            squares=so_far.squares + sum(each**2 for each in spent),
        )


def repeat(
    plan: Plan, old: Expected, new: Expected, a_week: int, random: Random
) -> Counter[Outcome]:
    """Judged as the real one is, and with as many visitors."""
    again = plan.model_copy(update={"after": After()})
    ends: Counter[Outcome] = Counter()
    for _ in range(TIMES):
        mondays = _play(random, old, new, [a_week] * plan.weeks)
        ends[judge(again, mondays, mondays[-1]).outcome] += 1
    return ends


def false_alarms(plan: Plan, shop: Expected, a_week: int, random: Random) -> FalseAlarms:
    """Both versions are the shop as it is."""
    again = plan.model_copy(update={"after": After()})
    once = every_day = by_rules = 0
    for _ in range(TIMES):
        days = _play(random, shop, shop, [a_week // 7] * 7 * plan.weeks)
        once += _differs(days[-1], plan.decides)
        every_day += any(_differs(day, plan.decides) for day in days)
        result = judge(again, days[6::7], days[-1])
        by_rules += result.outcome in {Outcome.WON, Outcome.LOST}
    return FalseAlarms(once, every_day, by_rules)


def _play(random: Random, old: Expected, new: Expected, visitors: Iterable[int]) -> list[Look]:
    """What there is to see after each stretch of time, in which so many come."""
    some, others = _Visitors(random, old), _Visitors(random, new)
    looks = []
    for number in visitors:
        see_the_new_one = random.binomialvariate(number, 0.5)
        some.come(number - see_the_new_one)
        others.come(see_the_new_one)
        looks.append(Look(some.group, others.group, saw_both=0))
    return looks


def _differs(look: Look, measure: Measure) -> bool:
    change = look.change(measure)
    return change is not None and not change.low <= 0 <= change.high
