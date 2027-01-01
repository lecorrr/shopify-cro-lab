"""How long an A/B test has to run. It is worked out before the test begins, and never after.

Half of the visits see the shop as it is, and half of them the new one. The test ends on its last
day, unless it does harm before.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil, sqrt

from crolab.core.funnel import Funnel, Step
from crolab.core.rates import Rate

# A difference that is not there is found once in twenty times (1.96), and one that is there is
# overlooked once in five times (0.84).
_Z = 1.96 + 0.84
# People buy otherwise on a Sunday than on a Tuesday, so it is always whole weeks. After two months
# too many visitors have lost the cookie that says which of the two shops is theirs.
FEWEST_WEEKS, USUAL_WEEKS, MOST_WEEKS = 2, 4, 8
# What we count on, of all that it could bring.
HOPED_FOR = 0.5


@dataclass(frozen=True, slots=True)
class Trial:
    # A visit takes part as soon as it gets to the first, and is counted if it gets to the second.
    begins: Step
    counts: Step
    now: Rate
    # The rate of the new shop that it finds in at least four of five tests.
    then: float
    weeks: int
    # That rate is what we hope for. Otherwise nobody knows what to hope for, or it is too little
    # for the orders to show it.
    is_hoped_for: bool

    @property
    def rise(self) -> float:
        """As a share of what there is."""
        return self.then * self.now.whole / self.now.part - 1


def plan_trial(some: Funnel, step: Step, more_orders: float | None, weeks: int) -> Trial | None:
    """With the visits that got to the step before, of which there were so many in `weeks` weeks.

    By their orders, if it is known what the change could bring and there are orders enough to see
    it. Otherwise by how many get to the step itself. Before a visit there is no step, so what
    concerns all of it is told by its orders in any case.
    """
    begins = Step(max(step - 1, Step.VISIT))
    orders = Rate(some.reached(Step.ORDER), some.reached(begins))
    a_week = orders.whole / weeks
    if more_orders and orders.part:
        then = (orders.part + HOPED_FOR * more_orders) / orders.whole
        needed = ceil(2 * visits_needed(orders.part / orders.whole, then) / a_week)
        if needed <= MOST_WEEKS:
            weeks_needed = max(FEWEST_WEEKS, needed)
            return Trial(begins, Step.ORDER, orders, then, weeks_needed, is_hoped_for=True)
    if step is Step.VISIT:
        return _find_out(Step.ORDER, begins, orders, a_week, MOST_WEEKS)
    return _find_out(step, begins, some.went_on(step), a_week, USUAL_WEEKS)


def _find_out(counts: Step, begins: Step, now: Rate, a_week: float, weeks: int) -> Trial | None:
    """What so many weeks can show. None if that would have to be more than everybody."""
    if not now.part:
        return None
    then = smallest_seen(now.part / now.whole, a_week * weeks / 2)
    return Trial(begins, counts, now, then, weeks, is_hoped_for=False) if then < 1 else None


def visits_needed(now: float, then: float) -> int:
    """In each half, to tell the one rate from the other."""
    spread = now * (1 - now) + then * (1 - then)
    return ceil(_Z**2 * spread / (then - now) ** 2)


def smallest_seen(now: float, visits: float) -> float:
    """The lowest rate above this one for which so many visits in each half are enough."""
    # The formula above, solved for the difference.
    z2 = _Z**2
    slope = z2 * (1 - 2 * now)
    root = sqrt(slope**2 + 8 * (visits + z2) * z2 * now * (1 - now))
    return now + (slope + root) / (2 * (visits + z2))
