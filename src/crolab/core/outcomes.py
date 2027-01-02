"""What an A/B test has found out. These rules hold for all of them.

It is read once, after its last day. Whoever looks every day, and stops as soon as the two differ,
finds a difference in every fourth pair of versions that are the same. Until then somebody checks on
every Monday whether the new version does harm, and stops it if it does. Chance looks like harm once
in a thousand times, so a few looks more do not matter.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from math import sqrt

from crolab.contracts import Device, Version
from crolab.core.counts import VersionCount
from crolab.core.means import Change, Mean, change_of
from crolab.core.rates import BEYOND_CHANCE, Rate, is_lower
from crolab.plans import Measure, Plan


class Outcome(StrEnum):
    # Nobody has seen the new version yet.
    PLANNED = "planned"
    RUNNING = "running"
    WON = "won"
    LOST = "lost"
    UNDECIDED = "undecided"
    # It has run, and nobody can say anything.
    VOID = "void"


class Trouble(StrEnum):
    """Why a test should not go on, or should not be believed."""

    HARM = "harm"
    # One version was seen by more visitors than the other. Then something has sorted them that is
    # not chance, and may have sorted the buyers too.
    UNEVEN = "uneven"
    # Before its last day, although it did no harm.
    STOPPED = "stopped"
    NOBODY = "nobody"
    # The desk may have missed some of its orders, and nobody shows them to it any more.
    FORGOTTEN = "forgotten"


@dataclass(frozen=True, slots=True)
class Group:
    """Those who saw one version and not the other."""

    visitors: int
    carts: int
    buyers: int
    revenue: Decimal
    squares: Decimal

    @property
    def had_a_cart(self) -> Rate:
        return Rate(self.carts, self.visitors)

    @property
    def bought(self) -> Rate:
        return Rate(self.buyers, self.visitors)

    @property
    def average_order(self) -> Mean:
        """Of all that one of them has bought. Few buy twice within a test."""
        return Mean(self.buyers, self.revenue, self.squares)

    def per_visitor(self, measure: Measure) -> Mean:
        match measure:
            case Measure.CART:
                return Mean.of(self.had_a_cart)
            case Measure.ORDER:
                return Mean.of(self.bought)
            case Measure.REVENUE:
                return Mean(self.visitors, self.revenue, self.squares)


@dataclass(frozen=True, slots=True)
class Look:
    """At both groups, with all that they have done until then."""

    old: Group
    new: Group
    # They count for neither.
    saw_both: int

    @property
    def visitors(self) -> int:
        return self.old.visitors + self.new.visitors

    @property
    def is_uneven(self) -> bool:
        """By more than chance, if everybody gets one of the two by the toss of a coin."""
        off = abs(self.new.visitors - self.old.visitors)
        return off > BEYOND_CHANCE * sqrt(self.visitors)

    @property
    def harm(self) -> Measure | None:
        """What fewer have done of those who saw the new version, by more than chance."""
        if is_lower(self.new.had_a_cart, self.old.had_a_cart):
            return Measure.CART
        if is_lower(self.new.bought, self.old.bought):
            return Measure.ORDER
        return None

    def change(self, measure: Measure) -> Change | None:
        return change_of(self.old.per_visitor(measure), self.new.per_visitor(measure))


@dataclass(frozen=True, slots=True)
class Result:
    outcome: Outcome
    trouble: Trouble | None
    # What it follows from: what the new version has harmed, or else what was to decide.
    measure: Measure
    # After each of its weeks that is over.
    mondays: tuple[Look, ...]
    so_far: Look


def look_at(counts: Iterable[VersionCount], device: Device | None) -> Look:
    """With one device only, if the versions are the same for all others."""
    seen = [count for count in counts if device in {None, count.device}]
    return Look(
        _group(count for count in seen if count.version is Version.CONTROL),
        _group(count for count in seen if count.version is Version.TREATMENT),
        sum(count.visitors for count in seen if count.version is None),
    )


def _group(counts: Iterable[VersionCount]) -> Group:
    every = list(counts)
    return Group(
        visitors=sum(count.visitors for count in every),
        carts=sum(count.carts for count in every),
        buyers=sum(count.buyers for count in every),
        revenue=sum((count.revenue for count in every), Decimal(0)),
        squares=sum((count.squares for count in every), Decimal(0)),
    )


def judge(plan: Plan, mondays: Sequence[Look], so_far: Look) -> Result:
    harmed = next(filter(None, (look.harm for look in mondays)), None)
    trouble = _find_trouble(plan, mondays, so_far, harmed)
    return Result(
        outcome=_outcome(plan, mondays, so_far, trouble),
        trouble=trouble,
        measure=harmed if harmed and trouble is Trouble.HARM else plan.decides,
        mondays=tuple(mondays),
        so_far=so_far,
    )


def _find_trouble(
    plan: Plan, mondays: Sequence[Look], so_far: Look, harmed: Measure | None
) -> Trouble | None:
    if any(look.is_uneven for look in mondays):
        return Trouble.UNEVEN
    if harmed:
        return Trouble.HARM
    if plan.after.stopped:
        return Trouble.STOPPED
    return Trouble.NOBODY if mondays and not so_far.visitors else None


def _outcome(plan: Plan, mondays: Sequence[Look], so_far: Look, trouble: Trouble | None) -> Outcome:
    if not mondays and not so_far.visitors:
        return Outcome.PLANNED
    if len(mondays) < plan.ran.weeks:
        return Outcome.RUNNING
    if trouble:
        return Outcome.LOST if trouble is Trouble.HARM else Outcome.VOID
    change = so_far.change(plan.decides)
    if change and change.low > 0:
        return Outcome.WON
    return Outcome.LOST if change and change.high < 0 else Outcome.UNDECIDED
