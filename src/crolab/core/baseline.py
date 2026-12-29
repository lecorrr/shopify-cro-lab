"""What the baseline report has to say: how a shop does before anybody changes it."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass

from crolab.contracts import Device
from crolab.core.channels import Channel
from crolab.core.counts import DayOfOrders, Sales, VisitCount, funnel_of, funnels_by, sales_of
from crolab.core.funnel import NOBODY, Funnel, Step, add_up
from crolab.core.mix import Movement, explain
from crolab.core.periods import Period
from crolab.core.rates import Rate, is_lower

# A country is known from the moment somebody gives an address.
STEPS_WITH_A_COUNTRY = (Step.DELIVERY, Step.PAYMENT, Step.ORDER)


@dataclass(frozen=True, slots=True)
class Results:
    period: Period
    funnel: Funnel
    sales: Sales


@dataclass(frozen=True, slots=True)
class Lag:
    """A step at which some visits go on less often than others, by more than chance."""

    step: Step
    rate: Rate
    others: Rate


@dataclass(frozen=True, slots=True)
class Opportunity:
    """What it could bring at most, if a group went on at one step as often as the others do."""

    group: Device | str
    lag: Lag
    # As a share of all orders. Whoever would be won there may still leave at a later step.
    more_orders: float


@dataclass(frozen=True, slots=True)
class Shift:
    """The channel that gained most, as shares of all visits."""

    channel: Channel
    before: Rate
    after: Rate
    funnel: Funnel


@dataclass(frozen=True, slots=True)
class Baseline:
    whole: Results
    first_half: Results
    second_half: Results
    weeks: tuple[Results, ...]
    devices: Mapping[Device, Funnel]
    channels: Mapping[Channel, Funnel]
    countries: Mapping[str, Funnel]
    # From the first half to the second one.
    movement: Movement | None
    shift: Shift | None

    @property
    def opportunities(self) -> list[Opportunity]:
        """The largest first. Phones are held against computers, a country against all others."""
        phone = self.devices.get(Device.PHONE, NOBODY)
        computer = self.devices.get(Device.COMPUTER, NOBODY)
        found = [*self._places(Device.PHONE, phone, computer, list(Step)[1:])]
        for country, funnel in self.countries.items():
            others = add_up(other for name, other in self.countries.items() if name != country)
            found += self._places(country, funnel, others, STEPS_WITH_A_COUNTRY)
        return sorted(found, key=lambda each: each.more_orders, reverse=True)

    def _places(
        self, group: Device | str, some: Funnel, others: Funnel, steps: Iterable[Step]
    ) -> Iterator[Opportunity]:
        orders = some.reached(Step.ORDER)
        # As long as none of them has ordered, the others have to say how many of those who got to a
        # step order in the end.
        known = some if orders else others
        if not known.reached(Step.ORDER):
            return
        for lag in find_lags(some, others, steps):
            would_get_there = lag.rate.whole * lag.others.part / lag.others.whole
            would_order = would_get_there * known.reached(Step.ORDER) / known.reached(lag.step)
            more = (would_order - orders) / self.whole.funnel.reached(Step.ORDER)
            yield Opportunity(group, lag, more)


def find_lags(some: Funnel, others: Funnel, steps: Iterable[Step]) -> list[Lag]:
    compared = [Lag(step, some.went_on(step), others.went_on(step)) for step in steps]
    return [lag for lag in compared if is_lower(lag.rate, lag.others)]


def build_baseline(period: Period, visits: list[VisitCount], days: list[DayOfOrders]) -> Baseline:
    def results(part: Period) -> Results:
        return Results(
            period=part,
            funnel=funnel_of(count for count in visits if count.day in part),
            sales=sales_of(day for day in days if day.day in part),
        )

    first, second = period.halves()
    before = [count for count in visits if count.day in first]
    after = [count for count in visits if count.day in second]
    return Baseline(
        whole=results(period),
        first_half=results(first),
        second_half=results(second),
        weeks=tuple(results(week) for week in period.each_week()),
        devices=funnels_by(visits, lambda count: count.device),
        channels=funnels_by(visits, lambda count: count.channel),
        countries={
            country: funnel
            for country, funnel in funnels_by(visits, lambda count: count.country).items()
            if country is not None
        },
        movement=explain(_conversion_by_kind(before), _conversion_by_kind(after)),
        shift=_largest_shift(before, after),
    )


def _conversion_by_kind(counts: list[VisitCount]) -> dict[tuple[Channel, Device], Rate]:
    kinds = funnels_by(counts, lambda count: (count.channel, count.device))
    return {kind: funnel.conversion for kind, funnel in kinds.items()}


def _largest_shift(before: list[VisitCount], after: list[VisitCount]) -> Shift | None:
    earlier = funnels_by(before, lambda count: count.channel)
    later = funnels_by(after, lambda count: count.channel)
    then, now = add_up(earlier.values()).visits, add_up(later.values()).visits
    if not then or not now:
        return None
    shifts = [
        Shift(
            channel=channel,
            before=Rate(earlier.get(channel, NOBODY).visits, then),
            after=Rate(funnel.visits, now),
            funnel=funnel,
        )
        for channel, funnel in later.items()
    ]
    return max(shifts, key=lambda shift: shift.after.part / now - shift.before.part / then)
