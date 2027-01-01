"""Counts of visits and orders, and how they are put together."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol

from crolab.contracts import Device, Version
from crolab.core.channels import Channel
from crolab.core.funnel import Funnel, Step
from crolab.core.rates import Rate


class Counted(Protocol):
    """Visits that got equally far, and have more in common."""

    @property
    def furthest_step(self) -> Step: ...
    @property
    def visits(self) -> int: ...
    @property
    def revenue(self) -> Decimal: ...


@dataclass(frozen=True, slots=True)
class VisitCount:
    """By when they came, and how."""

    day: date
    device: Device
    channel: Channel
    country: str | None
    furthest_step: Step
    visits: int
    revenue: Decimal


@dataclass(frozen=True, slots=True)
class PathCount:
    """By what they met on their way through the shop."""

    device: Device
    # None if they opened none. Some come back to a full cart, and get far without it.
    first_product: int | None
    # What was in their checkout. None if they never got there.
    goods: Decimal | None
    # None before they give an address.
    country: str | None
    furthest_step: Step
    visits: int
    revenue: Decimal


@dataclass(frozen=True, slots=True)
class VersionCount:
    """Visitors of an A/B test, and what they did from the visit on in which it met them."""

    device: Device
    # None if they saw both.
    version: Version | None
    visitors: int
    # How many of them had something in the cart, and how many bought.
    carts: int
    buyers: int
    revenue: Decimal
    # What each of them paid, squared and added up. It tells how far apart they are.
    squares: Decimal


@dataclass(frozen=True, slots=True)
class DayOfOrders:
    """What Shopify took on one day, and how many of these orders the pixel has seen too."""

    day: date
    orders: int
    seen_by_pixel: int
    subtotal: Decimal
    delivery: Decimal


@dataclass(frozen=True, slots=True)
class Sales:
    """What Shopify took over some time. Complete, whoever agreed to be counted or not."""

    orders: int
    seen_by_pixel: int
    subtotal: Decimal

    @property
    def seen(self) -> Rate:
        """If it falls from one week to the next, the pixel is broken or the banner has changed."""
        return Rate(self.seen_by_pixel, self.orders)

    @property
    def average_order(self) -> Decimal | None:
        return self.subtotal / self.orders if self.orders else None


def funnel_of(counts: Iterable[Counted]) -> Funnel:
    ended_at = dict.fromkeys(Step, 0)
    revenue = Decimal(0)
    for count in counts:
        ended_at[count.furthest_step] += count.visits
        revenue += count.revenue
    return Funnel(tuple(ended_at.values()), revenue)


def funnels_by[Some: Counted, Key: Hashable](
    counts: Iterable[Some], key: Callable[[Some], Key]
) -> dict[Key, Funnel]:
    """The one with the most visits first."""
    groups: defaultdict[Key, list[Some]] = defaultdict(list)
    for count in counts:
        groups[key(count)].append(count)
    funnels = [(name, funnel_of(group)) for name, group in groups.items()]
    return dict(sorted(funnels, key=lambda named: named[1].visits, reverse=True))


def sales_of(days: Iterable[DayOfOrders]) -> Sales:
    every = list(days)
    return Sales(
        orders=sum(day.orders for day in every),
        seen_by_pixel=sum(day.seen_by_pixel for day in every),
        subtotal=sum((day.subtotal for day in every), Decimal(0)),
    )
