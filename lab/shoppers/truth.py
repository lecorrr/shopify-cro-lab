"""What really happened, counted from the shoppers themselves.

The desk counts the same in SQL, from the hits. This code shares nothing with it on purpose: where
both agree, one of them would have to make the mistake of the other.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from operator import attrgetter

from lab.shoppers.footsteps import Footstep, Walk
from lab.shoppers.history import Person
from lab.shoppers.mending import Newcomer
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


@dataclass(slots=True)
class Truth:
    # What the desk has to find.
    visits: Counter[Kind] = field(default_factory=Counter)
    ways: Counter[Way] = field(default_factory=Counter)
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


def count(people: Iterable[Person], first_day: date, last_day: date) -> Truth:
    truth = Truth()
    for person in people:
        first_visit = person.walks[0].visit
        if first_day <= _day(first_visit.at) <= last_day:
            truth.newcomers[Newcomer.of(first_visit)] += 1
        for walk in person.walks:
            _count_order(truth, person, walk, first_day, last_day)
        for visit in _visits(person):
            if first_day <= _day(visit[0].footstep.at) <= last_day:
                _count_visit(truth, person, visit)
    return truth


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
    for step in visit:
        order = step.walk.order
        if step.footstep.told.reached is Reached.ORDER and order and not order.cancelled_at:
            truth.money[kind] += Decimal(order.subtotal)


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


def _count_order(truth: Truth, person: Person, walk: Walk, first_day: date, last_day: date) -> None:
    order = walk.order
    if order is None or order.cancelled_at:
        return
    if not first_day <= datetime.fromisoformat(order.created_at).date() <= last_day:
        return
    truth.orders += 1
    truth.goods += Decimal(order.subtotal)
    truth.delivery += Decimal(order.delivery)
    seen = any(footstep.told.reached is Reached.ORDER for footstep in walk.footsteps)
    truth.seen_orders += seen and person.visitor.is_counted
