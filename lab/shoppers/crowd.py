"""Sends people into the shop, and decides how far each of them gets."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from itertools import accumulate
from random import Random

from lab.shoppers.baskets import Basket, keep_what_is_chosen, some_basket
from lab.shoppers.chances import (
    chance_of,
    chance_to_come_back,
    has_made_an_account,
    leaves_a_full_cart,
)
from lab.shoppers.mistakes import Customer, Wish
from lab.shoppers.storefront import Seen, Storefront, Timetable
from lab.shoppers.world import (
    BLOCK_ADS,
    BY_HOUR,
    BY_WEEKDAY,
    CAMPAIGN,
    CAMPAIGN_DAYS,
    CAMPAIGN_TIMES,
    CLOCKS_GO_BACK,
    COUNTRIES,
    SOURCES,
    SOURCES_OF_RETURNS,
    TABLETS,
    VISITS_A_DAY,
    Reached,
    Source,
    Tags,
)

_HOURS = tuple(accumulate(BY_HOUR))
_COUNTRIES = tuple(accumulate(country.share for country in COUNTRIES.values()))
BY_CHANNEL = {source.channel: source for source in SOURCES}


@dataclass(frozen=True, slots=True)
class Arrival:
    """Somebody who comes for the first time."""

    day: date
    source: Source
    tags: Tags


@dataclass(frozen=True, slots=True)
class Visitor:
    id: str
    device: str
    country: str
    # Has agreed to be counted, and has nothing in the browser that prevents it.
    is_counted: bool


@dataclass(frozen=True, slots=True)
class Visit:
    visitor: Visitor
    customer: Customer
    at: datetime
    channel: str
    tags: Tags
    reached: Reached
    basket: Basket
    # Filled in an earlier visit, so nothing is put into it now.
    has_old_basket: bool
    # On every page of a print that they open.
    seen: Seen | None = None


def arrivals(random: Random, first_day: date, last_day: date) -> Iterator[Arrival]:
    day = first_day
    while day <= last_day:
        for source in SOURCES:
            expected = VISITS_A_DAY * BY_WEEKDAY[day.weekday()] * source.share
            for _ in range(_about(random, expected)):
                yield Arrival(day, source, random.choice(source.tags))
            if source.channel == "Paid social" and _in_campaign(day):
                for _ in range(_about(random, expected * (CAMPAIGN_TIMES - 1))):
                    yield Arrival(day, source, CAMPAIGN)
        day += timedelta(days=1)


def _about(random: Random, expected: float) -> int:
    """As many as come on one day, when so many come on average."""
    return max(0, round(random.gauss(expected, expected**0.5)))


def _in_campaign(day: date) -> bool:
    first, last = CAMPAIGN_DAYS
    return first <= day <= last


class Dice:
    """Decide who somebody is, how far they get, and whether they come back."""

    def __init__(self, random: Random, timetable: Timetable) -> None:
        self._random, self._timetable = random, timetable

    def visits_of(self, arrival: Arrival) -> Iterator[Visit]:
        """The first visit, and one more a few days later if it comes to that."""
        random = self._random
        visitor, wanted = self._visitor(arrival.source), some_basket(random)
        shop = self._timetable.meet(random, arrival.day)
        basket = self._choose(wanted, shop)
        customer = Customer(
            visitor.device, visitor.country, has_account=False, wish=Wish.for_(basket)
        )
        reached = self._how_far(customer, arrival.source, shop)
        first = Visit(
            visitor=visitor,
            customer=customer,
            at=self._moment(arrival.day),
            channel=arrival.source.channel,
            tags=arrival.tags,
            reached=reached,
            basket=basket,
            has_old_basket=False,
            seen=shop.seen,
        )
        yield first
        if random.random() < chance_to_come_back(reached):
            another_day = arrival.day + timedelta(days=1 + self._days_away())
            yield self._second_visit(first, another_day)

    def _second_visit(self, first: Visit, day: date) -> Visit:
        """Whoever comes back finds the cart as they left it, and knows their password."""
        random = self._random
        channel = random.choices(list(SOURCES_OF_RETURNS), list(SOURCES_OF_RETURNS.values()))[0]
        source = BY_CHANNEL[channel]
        has_old_basket = leaves_a_full_cart(first.reached)
        basket = first.basket if has_old_basket else some_basket(random)
        at, tags = self._moment(day), random.choice(source.tags)
        shop = self._timetable.meet(random, day, first.seen)
        if not has_old_basket:
            basket = self._choose(basket, shop)
        customer = replace(
            first.customer, has_account=has_made_an_account(first.reached), wish=Wish.for_(basket)
        )
        begin = Reached.CART if has_old_basket else Reached.SHOP
        return Visit(
            visitor=first.visitor,
            customer=customer,
            at=at,
            channel=channel,
            tags=tags,
            reached=self._how_far(customer, source, shop, begin),
            basket=basket,
            has_old_basket=has_old_basket,
            seen=shop.seen,
        )

    def _visitor(self, source: Source) -> Visitor:
        random = self._random
        device = "computer"
        if random.random() < TABLETS:
            device = "tablet"
        elif random.random() < source.phones:
            device = "phone"
        country = random.choices(list(COUNTRIES), cum_weights=_COUNTRIES)[0]
        agrees = random.random() < COUNTRIES[country].agree_to_tracking
        blocks = random.random() < BLOCK_ADS[device]
        return Visitor(some_uuid(random), device, country, is_counted=agrees and not blocks)

    def _choose(self, wanted: Basket, shop: Storefront) -> Basket:
        return keep_what_is_chosen(self._random, wanted) if shop.opens_with_largest else wanted

    def _how_far(
        self, customer: Customer, source: Source, shop: Storefront, begin: Reached = Reached.SHOP
    ) -> Reached:
        reached = begin
        while reached < Reached.ORDER:
            following = Reached(reached + 1)
            if self._random.random() >= chance_of(following, customer, source, shop.losses):
                break
            reached = following
        return reached

    def _moment(self, day: date) -> datetime:
        hour = self._random.choices(range(24), cum_weights=_HOURS)[0]
        second = self._random.uniform(0, 3600)
        on_the_wall = datetime.combine(day, time(hour), UTC) + timedelta(seconds=second)
        summer = on_the_wall - timedelta(hours=2)
        return summer if summer < CLOCKS_GO_BACK else on_the_wall - timedelta(hours=1)

    def _days_away(self) -> int:
        return int(self._random.expovariate(0.4))


def some_uuid(random: Random) -> str:
    text = f"{random.getrandbits(128):032x}"
    return f"{text[:8]}-{text[8:12]}-{text[12:16]}-{text[16:20]}-{text[20:]}"
