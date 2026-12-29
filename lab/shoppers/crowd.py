"""Sends people into the shop, and decides how far each of them gets."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from itertools import accumulate
from random import Random

from lab.shoppers.baskets import Basket, some_basket
from lab.shoppers.mistakes import LOSSES, Customer
from lab.shoppers.world import (
    BLOCK_ADS,
    BY_HOUR,
    BY_WEEKDAY,
    CAMPAIGN,
    CAMPAIGN_DAYS,
    CAMPAIGN_TIMES,
    CLOCKS_GO_BACK,
    COME_BACK_AFTER,
    COME_BACK_WITH_A_CART,
    COUNTRIES,
    EVERY_MISTAKE,
    FIRST_DAY,
    GO_ON,
    SOURCES,
    SOURCES_OF_RETURNS,
    TABLETS,
    TODAY,
    VISITS_A_DAY,
    Mistake,
    Reached,
    Source,
    Tags,
)

_HOURS = tuple(accumulate(BY_HOUR))
_COUNTRIES = tuple(accumulate(country.share for country in COUNTRIES.values()))
_BY_CHANNEL = {source.channel: source for source in SOURCES}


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
    at: datetime
    channel: str
    tags: Tags
    reached: Reached
    basket: Basket
    # Filled in an earlier visit, so nothing is put into it now.
    has_old_basket: bool


class Crowd:
    def __init__(self, random: Random, mistakes: frozenset[Mistake] = EVERY_MISTAKE) -> None:
        self._random = random
        self._losses = [loss for loss in LOSSES if loss.mistake in mistakes]

    def people(self) -> Iterator[list[Visit]]:
        """The visits of one person after the other."""
        day = FIRST_DAY
        while day <= TODAY.date():
            for source in SOURCES:
                expected = VISITS_A_DAY * BY_WEEKDAY[day.weekday()] * source.share
                for _ in range(self._about(expected)):
                    yield self._person(day, source, self._random.choice(source.tags))
                if source.channel == "Paid social" and _in_campaign(day):
                    for _ in range(self._about(expected * (CAMPAIGN_TIMES - 1))):
                        yield self._person(day, source, CAMPAIGN)
            day += timedelta(days=1)

    def _person(self, day: date, source: Source, tags: Tags) -> list[Visit]:
        """The first visit, and one more a few days later if it comes to that."""
        random = self._random
        visitor, basket = self._visitor(source), some_basket(random)
        reached = self._how_far(visitor, source, basket)
        first = Visit(
            visitor=visitor,
            at=self._moment(day),
            channel=source.channel,
            tags=tags,
            reached=reached,
            basket=basket,
            has_old_basket=False,
        )
        if random.random() >= COME_BACK_AFTER.get(reached, COME_BACK_WITH_A_CART):
            return [first]
        return [first, self._second_visit(first, day + timedelta(days=1 + self._days_away()))]

    def _second_visit(self, first: Visit, day: date) -> Visit:
        random = self._random
        channel = random.choices(list(SOURCES_OF_RETURNS), list(SOURCES_OF_RETURNS.values()))[0]
        source = _BY_CHANNEL[channel]
        has_old_basket = Reached.CART <= first.reached < Reached.ORDER
        basket = first.basket if has_old_basket else some_basket(random)
        return Visit(
            visitor=first.visitor,
            at=self._moment(day),
            channel=channel,
            tags=random.choice(source.tags),
            reached=self._how_far(first.visitor, source, basket, before=first.reached),
            basket=basket,
            has_old_basket=has_old_basket,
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

    def _how_far(
        self, visitor: Visitor, source: Source, basket: Basket, before: Reached = Reached.SHOP
    ) -> Reached:
        """Whoever comes back finds the cart as they left it, and knows their password."""
        customer = Customer(visitor.device, visitor.country, before >= Reached.CHECKOUT, basket)
        reached = Reached.CART if Reached.CART <= before < Reached.ORDER else Reached.SHOP
        while reached < Reached.ORDER:
            following = Reached(reached + 1)
            if self._random.random() >= self._chance(customer, source, following):
                break
            reached = following
        return reached

    def _chance(self, customer: Customer, source: Source, step: Reached) -> float:
        chance = GO_ON[customer.device][step - 2]
        if step is Reached.PRODUCT:
            chance *= source.curiosity
        if step is Reached.CART:
            chance *= source.desire
        for loss in self._losses:
            if loss.before is step:
                chance *= 1 - loss.share(customer)
        return chance

    def _moment(self, day: date) -> datetime:
        hour = self._random.choices(range(24), cum_weights=_HOURS)[0]
        second = self._random.uniform(0, 3600)
        on_the_wall = datetime.combine(day, time(hour), UTC) + timedelta(seconds=second)
        summer = on_the_wall - timedelta(hours=2)
        return summer if summer < CLOCKS_GO_BACK else on_the_wall - timedelta(hours=1)

    def _days_away(self) -> int:
        return int(self._random.expovariate(0.4))

    def _about(self, expected: float) -> int:
        """As many as come on one day, when so many come on average."""
        return max(0, round(self._random.gauss(expected, expected**0.5)))


def _in_campaign(day: date) -> bool:
    first, last = CAMPAIGN_DAYS
    return first <= day <= last


def some_uuid(random: Random) -> str:
    text = f"{random.getrandbits(128):032x}"
    return f"{text[:8]}-{text[8:12]}-{text[12:16]}-{text[16:20]}-{text[20:]}"
