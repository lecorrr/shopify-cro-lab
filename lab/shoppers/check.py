"""Holds what the desk has counted against what really happened."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal

from psycopg import Connection

from crolab.core.counts import DayOfOrders, PathCount, VisitCount
from crolab.core.periods import Period
from crolab.db.hits import count_paths, count_visits
from crolab.db.orders import count_orders
from lab.shoppers.truth import Kind, Truth, Way
from lab.shoppers.world import Reached

STEPS = {
    Reached.SHOP: "visits that the pixel saw",
    Reached.PRODUCT: "  that looked at a print",
    Reached.CART: "  that had one in the cart",
    Reached.CHECKOUT: "  that were in the checkout",
    Reached.ADDRESS: "  that gave an address",
    Reached.DELIVERY: "  that chose the delivery",
    Reached.PAYMENT: "  that tried to pay",
    Reached.ORDER: "  that ordered",
}


@dataclass(frozen=True, slots=True)
class Figure:
    what: str
    desk: Decimal | int
    truth: Decimal | int

    @property
    def is_equal(self) -> bool:
        return self.desk == self.truth


def compare(connection: Connection, period: Period, truth: Truth) -> list[Figure]:
    return [
        *_orders(count_orders(connection, period), truth),
        *_visits(count_visits(connection, period), truth),
        _ways(count_paths(connection, period), truth),
    ]


def _orders(days: list[DayOfOrders], truth: Truth) -> Iterator[Figure]:
    yield Figure("orders", sum(day.orders for day in days), truth.orders)
    yield Figure("  that the pixel saw", sum(day.seen_by_pixel for day in days), truth.seen_orders)
    yield Figure("paid for prints", sum(day.subtotal for day in days), truth.goods)
    yield Figure("paid for delivery", sum(day.delivery for day in days), truth.delivery)


def _visits(counts: list[VisitCount], truth: Truth) -> Iterator[Figure]:
    for step, what in STEPS.items():
        desk = sum(count.visits for count in counts if count.furthest_step >= step)
        real = sum(visits for kind, visits in truth.visits.items() if kind.reached >= step)
        yield Figure(what, desk, real)
    yield Figure(
        "paid in these visits",
        sum(count.revenue for count in counts),
        sum(truth.money.values()),
    )
    desk_found = {
        Kind(count.day, count.device, count.channel, count.country, count.furthest_step): (
            count.visits,
            count.revenue,
        )
        for count in counts
    }
    really = {kind: (visits, truth.money[kind]) for kind, visits in truth.visits.items()}
    equal = sum(desk_found.get(kind) == what for kind, what in really.items())
    yield Figure("kinds of visits with the right number and sum", equal, len(really))


def _ways(counts: list[PathCount], truth: Truth) -> Figure:
    desk_found = {
        Way(each.device, each.first_product, each.goods, each.country, each.furthest_step): (
            each.visits
        )
        for each in counts
    }
    equal = sum(desk_found.get(way) == visits for way, visits in truth.ways.items())
    return Figure("ways through the shop with the right number", equal, len(truth.ways))
