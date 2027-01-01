"""What really happened, counted from the shoppers themselves.

The desk counts the same in SQL, from the hits. This code shares nothing with it on purpose: where
both agree, one of them would have to make the mistake of the other.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from operator import attrgetter

from crolab.contracts import Version
from crolab.core.periods import Period
from crolab.plans import Plan
from lab.shoppers.crowd import Visit
from lab.shoppers.footsteps import Footstep, Walk
from lab.shoppers.history import Person
from lab.shoppers.mending import Newcomer
from lab.shoppers.versions import Looker
from lab.shoppers.world import Reached

HALF_AN_HOUR = timedelta(minutes=30)


@dataclass(frozen=True, slots=True)
class Kind:
    """Visits that have all of this in common."""

    day: date
    device: str
    channel: str
    country: str | None
    reached: int


@dataclass(frozen=True, slots=True)
class Way:
    """Visits that met the same in the shop."""

    device: str
    first_product: int | None
    goods: Decimal | None
    country: str | None
    reached: int


@dataclass(frozen=True, slots=True)
class Taker:
    """Somebody who took part in an A/B test, and did this from the first version on they saw."""

    trial: str
    # As they were when they saw it.
    who: Looker
    # None if they saw both.
    version: Version | None
    had_a_cart: bool
    spent: Decimal


@dataclass(slots=True)
class Truth:
    # What the desk has to find.
    visits: Counter[Kind] = field(default_factory=Counter)
    ways: Counter[Way] = field(default_factory=Counter)
    takers: Counter[Taker] = field(default_factory=Counter)
    money: defaultdict[Kind, Decimal] = field(default_factory=lambda: defaultdict(Decimal))
    orders: int = 0
    seen_orders: int = 0
    goods: Decimal = Decimal(0)
    delivery: Decimal = Decimal(0)
    # What no shop can know: the same with everybody who was not counted, and who they are.
    everybody: int = 0
    everybody_who_bought: int = 0
    newcomers: Counter[Newcomer] = field(default_factory=Counter)


@dataclass(frozen=True, slots=True)
class _Step:
    footstep: Footstep
    walk: Walk


def count(people: Iterable[Person], baseline: Period, trials: Mapping[str, Plan]) -> Truth:
    truth = Truth()
    for person in people:
        first_visit = person.walks[0].visit
        if _day(first_visit.at) in baseline:
            truth.newcomers[Newcomer(first_visit.channel, first_visit.customer)] += 1
        for walk in person.walks:
            _count_order(truth, person, walk, baseline)
        visits = list(_visits(person))
        for visit in visits:
            if _day(visit[0].footstep.at) in baseline:
                _count_visit(truth, person, visit)
        if person.visitor.is_counted and any(walk.visit.seen for walk in person.walks):
            truth.takers.update(_takers(person, visits, trials))
    return truth


def _takers(
    person: Person, visits: Sequence[list[_Step]], trials: Mapping[str, Plan]
) -> Iterator[Taker]:
    for name, plan in trials.items():
        during = [visit for visit in visits if _day(visit[0].footstep.at) in plan.ran]
        while during and not _sights(during[0], name):
            del during[0]
        if not during:
            continue
        steps = [step for visit in during for step in visit]
        sights = _sights(steps, name)
        versions = {version for _, version in sights}
        first, _ = sights[0]
        yield Taker(
            trial=name,
            who=Looker(first.channel, first.customer, first.basket),
            version=versions.pop() if len(versions) == 1 else None,
            had_a_cart=any(step.footstep.told.reached >= Reached.CART for step in steps),
            spent=sum((_spent_at(step) for step in steps), Decimal(0)),
        )


def _sights(steps: Iterable[_Step], trial: str) -> list[tuple[Visit, Version]]:
    """Every time that somebody saw a version of it, and on which visit."""
    return [
        (step.walk.visit, Version(str(told.details["version"])))
        for step in steps
        if (told := step.footstep.told).name == "trial_seen" and told.details["trial"] == trial
    ]


def _day(moment: datetime) -> date:
    return moment.astimezone(UTC).date()


def _visits(person: Person) -> Iterator[list[_Step]]:
    """Cut where half an hour passes without anything, and where the day ends in Greenwich."""
    steps = [_Step(footstep, walk) for walk in person.walks for footstep in walk.footsteps]
    visit: list[_Step] = []
    for step in sorted(steps, key=attrgetter("footstep.at")):
        if visit:
            before, now = visit[-1].footstep.at, step.footstep.at
            if now - before >= HALF_AN_HOUR or _day(now) != _day(before):
                yield visit
                visit = []
        visit.append(step)
    if visit:
        yield visit


def _count_visit(truth: Truth, person: Person, visit: list[_Step]) -> None:
    truth.everybody += 1
    truth.everybody_who_bought += any(
        step.footstep.told.reached is Reached.PAYMENT and step.walk.order is not None
        for step in visit
    )
    if not person.visitor.is_counted:
        return
    first = visit[0]
    gave_address = any("country" in step.footstep.told.details for step in visit)
    kind = Kind(
        day=_day(first.footstep.at),
        device=person.visitor.device,
        # Whoever goes on after a long pause comes from nowhere, as far as the browser knows.
        channel=first.walk.visit.channel if first.footstep.is_on_first_page else "Direct",
        country=person.visitor.country if gave_address else None,
        reached=max(step.footstep.told.reached for step in visit),
    )
    truth.visits[kind] += 1
    truth.ways[_way(person, visit, kind)] += 1
    if spent := sum(map(_spent_at, visit)):
        truth.money[kind] += spent


def _spent_at(step: _Step) -> Decimal:
    """The pixel tells of an order, and the shop knows what it was worth."""
    order = step.walk.order
    if step.footstep.told.reached is Reached.ORDER and order and not order.cancelled_at:
        return Decimal(order.subtotal)
    return Decimal(0)


def _way(person: Person, visit: list[_Step], kind: Kind) -> Way:
    opened = [step for step in visit if step.footstep.told.name == "product_viewed"]
    checkouts = [step.walk for step in visit if step.footstep.told.reached >= Reached.CHECKOUT]
    return Way(
        device=person.visitor.device,
        first_product=int(opened[0].footstep.told.details["product"]) if opened else None,
        goods=checkouts[-1].visit.basket.goods if checkouts else None,
        country=kind.country,
        reached=kind.reached,
    )


def _count_order(truth: Truth, person: Person, walk: Walk, baseline: Period) -> None:
    order = walk.order
    if order is None or order.cancelled_at:
        return
    if datetime.fromisoformat(order.created_at).date() not in baseline:
        return
    truth.orders += 1
    truth.goods += Decimal(order.subtotal)
    truth.delivery += Decimal(order.delivery)
    seen = any(footstep.told.reached is Reached.ORDER for footstep in walk.footsteps)
    truth.seen_orders += seen and person.visitor.is_counted
