"""What the shop loses to each of its mistakes: at which step, from whom, and how many."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from lab.shopify.catalogue import SOLD_OUT, delivery_cost
from lab.shoppers.baskets import Basket
from lab.shoppers.world import COUNTRIES, Mistake, Reached

SOLD_OUT_PRINTS = {handle for handle, _, _ in SOLD_OUT}


@dataclass(frozen=True, slots=True)
class Customer:
    device: str
    country: str
    has_account: bool
    basket: Basket


@dataclass(frozen=True, slots=True)
class Loss:
    mistake: Mistake
    before: Reached
    share: Callable[[Customer], float]


def _by_delivery_cost(customer: Customer) -> float:
    cost = delivery_cost(customer.basket.goods, customer.basket.variants)
    return float(cost / Decimal(75))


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
        lambda customer: 0.20 if customer.basket.first.handle in SOLD_OUT_PRINTS else 0.0,
    ),
    Loss(
        Mistake.ACCOUNT_REQUIRED,
        Reached.CHECKOUT,
        lambda customer: 0.05 if customer.has_account else 0.16,
    ),
    Loss(Mistake.DISCOUNT_BOX, Reached.CHECKOUT, lambda _: 0.01),
    Loss(Mistake.LATE_DELIVERY_COST, Reached.DELIVERY, _by_delivery_cost),
    Loss(
        Mistake.CARDS_ONLY,
        Reached.PAYMENT,
        lambda customer: COUNTRIES[customer.country].miss_their_way_to_pay,
    ),
)
