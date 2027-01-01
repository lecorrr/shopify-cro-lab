"""Holds what the A/B tests say of the new versions against what each of them really does."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from random import Random

from crolab.contracts import Version
from crolab.core.outcomes import Outcome
from crolab.plans import Measure, Plan
from crolab.web.trials import Tried
from lab.shoppers.history import SEED
from lab.shoppers.repeats import FalseAlarms, false_alarms, repeat
from lab.shoppers.storefront import Seen, Timetable
from lab.shoppers.truth import Taker
from lab.shoppers.versions import Expected, Looker, expect


@dataclass(frozen=True, slots=True)
class Comparison:
    """What an A/B test says, and what is so."""

    plan: Plan
    # By how much the new version has changed each of them, as a share of what it was. Without those
    # of which the test says nothing.
    said: Mapping[Measure, float]
    really: Mapping[Measure, float]
    # Of a thousand tests like it.
    ends: Counter[Outcome]
    # What visitors do in the shop as it was, and how many took part in a week.
    shop: Expected
    a_week: int


def hold_against_truth(
    tried: Iterable[Tried], takers: Mapping[Taker, int], timetable: Timetable
) -> list[Comparison]:
    """Without the tests in which nobody has bought anything yet."""
    return [
        _hold(each, lookers, timetable)
        for each in tried
        if (lookers := _who_saw_the_old_version(each, takers)) and each.result.so_far.old.buyers
    ]


def two_that_are_the_same(tested: Comparison) -> FalseAlarms:
    """With as many visitors as that test had, and with what was to decide it."""
    return false_alarms(tested.plan, tested.shop, tested.a_week, Random(SEED + 5))


def _who_saw_the_old_version(tried: Tried, takers: Mapping[Taker, int]) -> Counter[Looker]:
    """What they put into the cart is what they wanted, unless a size was chosen for them."""
    lookers: Counter[Looker] = Counter()
    for taker, people in takers.items():
        is_among_them = tried.plan.device in {None, taker.who.customer.device}
        if (taker.trial, taker.version) == (tried.trial.name, Version.CONTROL) and is_among_them:
            lookers[taker.who] += people
    return lookers


def _hold(tried: Tried, lookers: Counter[Looker], timetable: Timetable) -> Comparison:
    plan, look = tried.plan, tried.result.so_far
    # On its first day the shop has not got yet what was decided that morning.
    old, new = (
        expect(lookers, timetable.shop_on(plan.ran.last_day, Seen(tried.trial.name, version)))
        for version in Version
    )
    # The same people come back later, and that is more in both versions. How much more is asked of
    # both halves together, because one of them alone may have been lucky.
    halves = (look.old, old), (look.new, new)
    later = {
        "carts": sum(half.carts for half, _ in halves)
        / sum(half.visitors * each[Measure.CART] for half, each in halves),
        "orders": sum(half.buyers for half, _ in halves)
        / sum(half.visitors * each[Measure.ORDER] for half, each in halves),
    }
    shop, a_week = old.more(**later), round(look.visitors / plan.ran.weeks)
    changes = {measure: look.change(measure) for measure in Measure} if tried.change else {}
    return Comparison(
        plan=plan,
        said={measure: change.value for measure, change in changes.items() if change},
        really={measure: new[measure] / old[measure] - 1 for measure in Measure},
        ends=repeat(plan, shop, new.more(**later), a_week, Random(SEED + 4)),
        shop=shop,
        a_week=a_week,
    )
