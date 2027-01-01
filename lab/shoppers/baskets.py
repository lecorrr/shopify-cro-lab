"""What people put into the cart."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from decimal import Decimal
from itertools import product
from math import prod
from random import Random

from lab.shopify.catalogue import (
    BY_HANDLE,
    BY_VARIANT,
    FRAMES,
    SIZES,
    Product,
    Variant,
    delivery_cost,
)
from lab.shopify.store import Line
from lab.shoppers.world import KEEP_THE_LARGEST

POPULAR = {
    "low-tide": 16,
    "ridge-line": 14,
    "two-arches": 11,
    "single-stem": 11,
    "eclipse": 10,
    "corner-shop": 8,
    "far-side": 7,
    "spring-tide": 6,
    "long-grass": 6,
    "slow-orbit": 5,
    "contour-four": 4,
    "contour-nine": 2,
}
_SIZES = (0.50, 0.34, 0.16)
_FRAMES = (0.68, 0.19, 0.13)
_HOW_MANY_PRINTS = (0.78, 0.17, 0.05)
_TWO_OF_THE_SAME = 0.05
_LARGEST = {
    variant.id: next(
        each.id
        for each in product.variants
        if (each.size, each.frame) == (SIZES[-1][0], variant.frame)
    )
    for product, variant in BY_VARIANT.values()
}


@dataclass(frozen=True, slots=True)
class Basket:
    lines: tuple[Line, ...]

    @property
    def first(self) -> Product:
        return BY_VARIANT[self.lines[0].variant][0]

    @property
    def variants(self) -> list[Variant]:
        return [BY_VARIANT[line.variant][1] for line in self.lines]

    @property
    def quantity(self) -> int:
        return sum(line.quantity for line in self.lines)

    @property
    def goods(self) -> Decimal:
        return sum(
            (BY_VARIANT[line.variant][1].price * line.quantity for line in self.lines), Decimal()
        )

    @property
    def delivery(self) -> Decimal:
        return delivery_cost(self.goods, self.variants)


def some_prints(random: Random, count: int) -> list[Product]:
    """Different ones, and the popular ones more often."""
    left = dict(POPULAR)
    chosen = []
    for _ in range(count):
        handle = random.choices(list(left), list(left.values()))[0]
        del left[handle]
        chosen.append(BY_HANDLE[handle])
    return chosen


def some_basket(random: Random) -> Basket:
    how_many = random.choices((1, 2, 3), _HOW_MANY_PRINTS)[0]
    return Basket(
        tuple(
            Line(_some_variant(random, product).id, 2 if random.random() < _TWO_OF_THE_SAME else 1)
            for product in some_prints(random, how_many)
        )
    )


def keep_what_is_chosen(random: Random, basket: Basket) -> Basket:
    """Where the largest size is chosen already, some who want a smaller one leave it so."""
    return _keep(basket, [random.random() < KEEP_THE_LARGEST for _ in basket.lines])


def what_is_kept(basket: Basket) -> Iterator[tuple[float, Basket]]:
    """Everything that the basket can become there, and how likely each of it is."""
    for keeps in product((True, False), repeat=len(basket.lines)):
        chance = prod(KEEP_THE_LARGEST if each else 1 - KEEP_THE_LARGEST for each in keeps)
        yield chance, _keep(basket, keeps)


def _keep(basket: Basket, keeps: Sequence[bool]) -> Basket:
    return Basket(
        tuple(
            Line(_LARGEST[line.variant], line.quantity) if keep else line
            for line, keep in zip(basket.lines, keeps, strict=True)
        )
    )


def _some_variant(random: Random, product: Product) -> Variant:
    size = random.choices([name for name, _, _ in SIZES], _SIZES)[0]
    frame = random.choices(FRAMES, _FRAMES)[0]
    wanted = next(each for each in product.variants if (each.size, each.frame) == (size, frame))
    # Whoever wanted what is sold out takes the next larger one.
    return (
        wanted if wanted.is_available else next(v for v in product.variants if v.id > wanted.id + 2)
    )
