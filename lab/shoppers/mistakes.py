"""What the shop loses to each of its mistakes: at which step, from whom, and how many."""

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
    mistake: Mistake
    before: Reached
    share: Callable[[Customer], float]


LOSSES = (
    Loss(
        Mistake.HEAVY_PICTURES,
        Reached.PRODUCT,
        lambda customer: 0.05 if customer.device == "phone" else 0.01,
    ),
    Loss(
        Mistake.BUTTON_BELOW_TEXT,
        Reached.CART,
        lambda customer: 0.20 if customer.device == "phone" else 0.0,
    ),
    Loss(Mistake.SIZES_WITHOUT_SCALE, Reached.CART, lambda _: 0.04),
    Loss(
        Mistake.SOLD_OUT_FIRST,
        Reached.CART,
        lambda customer: 0.20 if customer.wish.opens_sold_out else 0.0,
    ),
    Loss(
        Mistake.ACCOUNT_REQUIRED,
        Reached.CHECKOUT,
        lambda customer: 0.05 if customer.has_account else 0.16,
    ),
    Loss(Mistake.DISCOUNT_BOX, Reached.CHECKOUT, lambda _: 0.01),
    Loss(
        Mistake.LATE_DELIVERY_COST,
        Reached.DELIVERY,
        lambda customer: float(customer.wish.delivery / Decimal(75)),
    ),
    Loss(
        Mistake.CARDS_ONLY,
        Reached.PAYMENT,
        lambda customer: COUNTRIES[customer.country].miss_their_way_to_pay,
    ),
)


def losses_to(mistakes: Container[Mistake]) -> tuple[Loss, ...]:
    return tuple(loss for loss in LOSSES if loss.mistake in mistakes)
