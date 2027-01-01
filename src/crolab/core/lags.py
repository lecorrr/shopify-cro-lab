"""Where some visits go on less often than others, and how many orders that costs."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from crolab.core.funnel import Funnel, Step
from crolab.core.means import Mean, wide_of_the_mark
from crolab.core.rates import Rate, is_lower


@dataclass(frozen=True, slots=True)
class Lag:
    """A step at which some visits go on less often than others, by more than chance."""

    step: Step
    rate: Rate
    others: Rate


def find_lags(some: Funnel, others: Funnel, steps: Iterable[Step]) -> list[Lag]:
    compared = [Lag(step, some.went_on(step), others.went_on(step)) for step in steps]
    return [lag for lag in compared if is_lower(lag.rate, lag.others)]


def orders_lost(lag: Lag, some: Funnel, others: Funnel) -> float:
    """How many more there would be, if `some` went on at this step as often as the others.

    Whoever would be won there may still leave at a later step.
    """
    # As long as none of them has ordered, the others have to say how many of those who got to a
    # step order in the end.
    known = some if some.reached(Step.ORDER) else others
    would_get_there = lag.rate.whole * lag.others.part / lag.others.whole
    would_order = would_get_there * known.reached(Step.ORDER) / known.reached(lag.step)
    return would_order - some.reached(Step.ORDER)


def likely_lost(lost: float, lag: Lag, some: Funnel) -> tuple[float, float] | None:
    """Where the true number of them lies, 95 times out of 100.

    None if not one of `some` went on. Then nobody can say how many times as often the others do.
    """
    if not lag.rate.part:
        return None
    ordered = some.reached(Step.ORDER)
    off = wide_of_the_mark(Mean.of(lag.rate), Mean.of(lag.others))
    return max(0.0, (lost + ordered) / off - ordered), (lost + ordered) * off - ordered
