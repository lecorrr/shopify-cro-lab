"""Why a rate moved: other visits came, or the same kind of visits did something else."""

from __future__ import annotations

from collections.abc import Hashable, Mapping
from dataclasses import dataclass
from math import sqrt

from crolab.core.rates import BEYOND_CHANCE, Rate


@dataclass(frozen=True, slots=True)
class Movement:
    """`mix` and `behaviour` add up to `after - before`, with nothing left over."""

    before: float
    after: float
    mix: float
    behaviour: float
    # The standard error of `behaviour`. How many visits of each kind came is counted, not sampled.
    error: float

    @property
    def is_other_behaviour(self) -> bool:
        """Did the same kinds of visits do something else, by more than chance?"""
        return abs(self.behaviour) > BEYOND_CHANCE * self.error


def explain[Segment: Hashable](
    before: Mapping[Segment, Rate], after: Mapping[Segment, Rate]
) -> Movement | None:
    """None if one of the two times had no visits.

    A campaign that brings many visitors who only look pulls the rate of the whole shop down, while
    nobody buys less than before. A change of a segment's share is counted at the mean of its two
    rates, a change of its rate at the mean of its two shares, which is what makes the sum exact.
    """
    visits_before = sum(rate.whole for rate in before.values())
    visits_after = sum(rate.whole for rate in after.values())
    if not visits_before or not visits_after:
        return None
    mix = behaviour = variance = 0.0
    nobody = Rate(0, 0)
    for segment in before.keys() | after.keys():
        then, now = before.get(segment, nobody), after.get(segment, nobody)
        share_then, share_now = then.whole / visits_before, now.whole / visits_after
        # A segment that was not there at one of the times has no rate then. It only came or went.
        known = [rate.value for rate in (then, now) if rate.value is not None] or [0.0]
        rate_then, rate_now = known[0], known[-1]
        mix += (share_now - share_then) * (rate_then + rate_now) / 2
        share = (share_then + share_now) / 2
        behaviour += (rate_now - rate_then) * share
        if then.whole and now.whole:
            variance += share**2 * (_variance(then) + _variance(now))
    return Movement(
        before=sum(rate.part for rate in before.values()) / visits_before,
        after=sum(rate.part for rate in after.values()) / visits_after,
        mix=mix,
        behaviour=behaviour,
        error=sqrt(variance),
    )


def _variance(rate: Rate) -> float:
    share = rate.part / rate.whole
    return share * (1 - share) / rate.whole
