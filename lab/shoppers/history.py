"""23 weeks in the life of the shop. The same seed and the same decisions tell the same story."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from random import Random

from lab.shopify.store import NewOrder, stamp
from lab.shoppers.crowd import Dice, Visitor, arrivals
from lab.shoppers.footsteps import Walk, as_hit, walk
from lab.shoppers.storefront import Timetable
from lab.shoppers.world import FIRST_DAY, PIXEL_SINCE, REPORTED, SENT_TWICE, TODAY

SEED = 2026
# Of a thousand who come back, four have stayed away for longer.
COME_BACK_WITHIN = timedelta(weeks=2)

type Hit = dict[str, object]


@dataclass(frozen=True, slots=True)
class Person:
    visitor: Visitor
    walks: list[Walk]


def everybody(timetable: Timetable) -> Iterator[Person]:
    yield from _until_the_report()
    yield from _since_the_report(timetable)


def _until_the_report() -> Iterator[Person]:
    """All from the same dice, one after the other, so what was reported of them stays as it was."""
    who, how = Random(SEED), Random(SEED + 1)
    dice = Dice(who, Timetable({}))
    for arrival in arrivals(who, FIRST_DAY, REPORTED.date()):
        visits = [visit for visit in dice.visits_of(arrival) if visit.at < REPORTED]
        if visits:
            yield Person(visits[0].visitor, [_until_today(walk(visit, how)) for visit in visits])


def _since_the_report(timetable: Timetable) -> Iterator[Person]:
    """Each with dice of their own, so that nobody is changed by what others meet in the shop."""
    who = Random(SEED + 3)
    for arrival in arrivals(who, (REPORTED - COME_BACK_WITHIN).date(), TODAY.date()):
        dice = Random(who.getrandbits(64))
        # A visit is drawn only when the one before it has been walked. So it does not change what
        # somebody has done when it is decided later what they will find.
        walks = [
            _until_today(walk(visit, dice))
            for visit in Dice(dice, timetable).visits_of(arrival)
            if REPORTED <= visit.at < TODAY
        ]
        if walks:
            yield Person(walks[0].visit.visitor, walks)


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
    days = [datetime(2026, 7, day, 9, 30, tzinfo=UTC) for day in (1, 6, 13, 20)]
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
