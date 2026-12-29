"""Why a rate moved: other visits came, or the same kind of visits did something else."""

from __future__ import annotations

from collections.abc import Hashable, Mapping
from dataclasses import dataclass

from crolab.core.rates import Rate


@dataclass(frozen=True, slots=True)
class Movement:
    """`mix` and `behaviour` add up to `after - before`, with nothing left over."""

    before: float
    after: float
    mix: float
    behaviour: float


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
    mix = behaviour = 0.0
    nobody = Rate(0, 0)
    for segment in before.keys() | after.keys():
        then, now = before.get(segment, nobody), after.get(segment, nobody)
        share_then, share_now = then.whole / visits_before, now.whole / visits_after
        # A segment that was not there at one of the times has no rate then. It only came or went.
        known = [rate.value for rate in (then, now) if rate.value is not None] or [0.0]
        rate_then, rate_now = known[0], known[-1]
        mix += (share_now - share_then) * (rate_then + rate_now) / 2
        behaviour += (rate_now - rate_then) * (share_then + share_now) / 2
    return Movement(
        before=sum(rate.part for rate in before.values()) / visits_before,
        after=sum(rate.part for rate in after.values()) / visits_after,
        mix=mix,
        behaviour=behaviour,
    )
