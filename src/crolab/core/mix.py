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
    nobody buys less than before. Only the share that a segment had at both times can have changed
    what it does, so a change of its rate counts for the smaller of its two shares. The share that
    it gained or lost counts at the rate of the time when it had more. So the sum is exact.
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
        rate_then, rate_now = then.value or 0.0, now.value or 0.0
        in_both = min(share_then, share_now)
        mix += (share_now - in_both) * rate_now - (share_then - in_both) * rate_then
        behaviour += in_both * (rate_now - rate_then)
        if in_both:
            variance += in_both**2 * _variance_of_the_change(then, now)
    return Movement(
        before=sum(rate.part for rate in before.values()) / visits_before,
        after=sum(rate.part for rate in after.values()) / visits_after,
        mix=mix,
        behaviour=behaviour,
        error=sqrt(variance),
    )


def _variance_of_the_change(then: Rate, now: Rate) -> float:
    """If only chance told the two times from each other. None of 20 has a variance too."""
    rate = (then.part + now.part) / (then.whole + now.whole)
    return rate * (1 - rate) * (1 / then.whole + 1 / now.whole)
