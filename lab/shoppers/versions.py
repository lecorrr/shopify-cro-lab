"""What a version of the shop makes people do, on average. No shop can know it.

As in lab.shoppers.mending nobody is sent through the shop for this. It adds up the chances of those
who did come, on the visit on which they met an A/B test. What they do on a later one is left out,
because it is more in both versions alike.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from decimal import Decimal
from functools import cache

from crolab.plans import Measure
from lab.shoppers.baskets import Basket, what_is_kept
from lab.shoppers.chances import how_it_ends
from lab.shoppers.crowd import BY_CHANNEL
from lab.shoppers.mistakes import Customer, Wish
from lab.shoppers.storefront import Storefront
from lab.shoppers.world import Reached


@dataclass(frozen=True, slots=True)
class Looker:
    """Somebody who looks at a print while a test runs, and what they would like to have."""

    channel: str
    customer: Customer
    basket: Basket


@dataclass(frozen=True, slots=True)
class Expected:
    """From every visitor."""

    carts: float
    # How many orders, by what they are worth.
    orders: Mapping[Decimal, float]

    def __getitem__(self, measure: Measure) -> float:
        match measure:
            case Measure.CART:
                return self.carts
            case Measure.ORDER:
                return sum(self.orders.values())
            case Measure.REVENUE:
                return sum(float(worth) * orders for worth, orders in self.orders.items())

    def more(self, *, carts: float, orders: float) -> Expected:
        """So many times as many."""
        each = {worth: orders * share for worth, share in self.orders.items()}
        return Expected(carts * self.carts, each)


def expect(lookers: Mapping[Looker, int], shop: Storefront) -> Expected:
    everybody = sum(lookers.values())
    carts = 0.0
    orders: defaultdict[Decimal, float] = defaultdict(float)

    @cache
    def ends(channel: str, customer: Customer) -> dict[Reached, float]:
        return how_it_ends(customer, BY_CHANNEL[channel], shop.losses, Reached.PRODUCT)

    for looker, people in lookers.items():
        for chance, basket in _what_they_take(looker.basket, shop):
            share = chance * people / everybody
            customer = replace(looker.customer, wish=Wish.for_(basket))
            reached = ends(looker.channel, customer)
            carts += share * (1 - reached[Reached.PRODUCT])
            orders[basket.goods] += share * reached[Reached.ORDER]
    return Expected(carts, dict(orders))


def _what_they_take(wanted: Basket, shop: Storefront) -> Iterator[tuple[float, Basket]]:
    if shop.opens_with_largest:
        yield from what_is_kept(wanted)
    else:
        yield 1.0, wanted
