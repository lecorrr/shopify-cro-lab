"""A crowd for the tests, and the plan of an A/B test that it walks into."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from datetime import date
from itertools import islice
from random import Random
from typing import Any

from crolab.plans import Plan
from lab.shoppers.crowd import Dice, Visit, arrivals
from lab.shoppers.storefront import Timetable
from lab.shoppers.world import EVERY_MISTAKE, TODAY, Mistake
from tests.core.builders import plan

MONDAY = date(2026, 7, 6)


def some_people(
    number: int,
    *,
    seed: int = 3,
    plans: Mapping[str, Plan] | None = None,
    mistakes: frozenset[Mistake] = EVERY_MISTAKE,
    since: date = date(2026, 6, 15),
) -> Iterator[list[Visit]]:
    """The visits of one after the other, all from the same dice."""
    random = Random(seed)
    dice = Dice(random, Timetable(plans or {}, mistakes))
    for arrival in islice(arrivals(random, since, TODAY.date()), number):
        yield list(dice.visits_of(arrival))


def four_weeks(name: str, **changes: Any) -> dict[str, Plan]:
    return {name: plan(written=date(2026, 7, 1), begins=MONDAY, weeks=4, **changes)}
