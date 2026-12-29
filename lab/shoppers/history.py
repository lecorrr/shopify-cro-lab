"""Ten weeks in the life of the shop. The same seed always tells the same story."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from random import Random

from lab.shopify.store import NewOrder, stamp
from lab.shoppers.crowd import Crowd, Visitor
from lab.shoppers.footsteps import Walk, as_hit, walk
from lab.shoppers.world import EVERY_MISTAKE, PIXEL_SINCE, SENT_TWICE, TODAY, Mistake

SEED = 2026

type Hit = dict[str, object]


@dataclass(frozen=True, slots=True)
class Person:
    visitor: Visitor
    walks: list[Walk]


def everybody(mistakes: frozenset[Mistake] = EVERY_MISTAKE) -> Iterator[Person]:
    who, how = Random(SEED), Random(SEED + 1)
    for visits in Crowd(who, mistakes).people():
        walks = [_until_today(walk(visit, how)) for visit in visits if visit.at < TODAY]
        if walks:
            yield Person(visits[0].visitor, walks)


def _until_today(walk: Walk) -> Walk:
    """Without what nobody can know yet, and what nobody has written down."""
    order = walk.order if walk.order and walk.order.created_at < stamp(TODAY) else None
    told = [footstep for footstep in walk.footsteps if PIXEL_SINCE <= footstep.at < TODAY]
    return replace(walk, footsteps=told, order=order)


def hits_of(people: Iterable[Person], random: Random) -> list[Hit]:
    """Some of them come twice, because the answer to the first time was lost on the way."""
    hits = [
        as_hit(footstep, walk.visit, random)
        for person in people
        if person.visitor.is_counted
        for walk in person.walks
        for footstep in walk.footsteps
    ]
    return hits + random.sample(hits, round(len(hits) * SENT_TWICE))


def orders_of(people: Iterable[Person]) -> list[NewOrder]:
    return [walk.order for person in people for walk in person.walks if walk.order]


def tests_by_the_agency() -> list[NewOrder]:
    """The checkout is tried out after every change of the theme, and no report may count that."""
    days = [datetime(2026, 9, day, 9, 30, tzinfo=UTC) for day in (8, 14, 21, 28)]
    return [
        NewOrder(
            created_at=stamp(at),
            updated_at=stamp(at),
            cancelled_at=None,
            test=True,
            checkout_token=f"tried-out-on-{at:%Y-%m-%d}",
            subtotal="24.95",
            delivery="5.95",
        )
        for at in days
    ]
