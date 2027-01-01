"""What the shop loses to each of its mistakes: before which step, from whom, and how many."""

from __future__ import annotations

from collections.abc import Callable, Container
from dataclasses import dataclass
from decimal import Decimal
from typing import Self

from lab.shopify.catalogue import SOLD_OUT
from lab.shoppers.baskets import Basket
from lab.shoppers.world import COUNTRIES, Mistake, Reached

SOLD_OUT_PRINTS = {handle for handle, _, _ in SOLD_OUT}


@dataclass(frozen=True, slots=True)
class Wish:
    """A basket, as far as a mistake of the shop has to do with it."""

    opens_sold_out: bool
    delivery: Decimal

    @classmethod
    def for_(cls, basket: Basket) -> Self:
        return cls(basket.first.handle in SOLD_OUT_PRINTS, basket.delivery)


@dataclass(frozen=True, slots=True)
class Customer:
    device: str
    country: str
    has_account: bool
    wish: Wish


@dataclass(frozen=True, slots=True)
class Loss:
    before: Reached
    share: Callable[[Customer], float]


LOSSES = {
    Mistake.HEAVY_PICTURES: Loss(
        Reached.PRODUCT, lambda customer: 0.05 if customer.device == "phone" else 0.01
    ),
    Mistake.BUTTON_BELOW_TEXT: Loss(
        Reached.CART, lambda customer: 0.20 if customer.device == "phone" else 0.0
    ),
    Mistake.SIZES_WITHOUT_SCALE: Loss(Reached.CART, lambda _: 0.04),
    Mistake.SOLD_OUT_FIRST: Loss(
        Reached.CART, lambda customer: 0.20 if customer.wish.opens_sold_out else 0.0
    ),
    Mistake.ACCOUNT_REQUIRED: Loss(
        Reached.CHECKOUT, lambda customer: 0.05 if customer.has_account else 0.16
    ),
    Mistake.DISCOUNT_BOX: Loss(Reached.CHECKOUT, lambda _: 0.01),
    Mistake.LATE_DELIVERY_COST: Loss(
        Reached.DELIVERY, lambda customer: float(customer.wish.delivery / Decimal(75))
    ),
    Mistake.CARDS_ONLY: Loss(
        Reached.PAYMENT, lambda customer: COUNTRIES[customer.country].miss_their_way_to_pay
    ),
}


def losses_to(mistakes: Container[Mistake]) -> tuple[Loss, ...]:
    return tuple(loss for mistake, loss in LOSSES.items() if mistake in mistakes)
