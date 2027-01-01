"""How far visits get, and the rates that follow from it."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from enum import IntEnum

from crolab.contracts import HitName
from crolab.core.rates import Rate


class Step(IntEnum):
    """A visit counts for every step up to the furthest it reached.

    So whoever comes back to a cart they filled last week has reached the cart, although nothing was
    put into it during this visit.
    """

    VISIT = 1
    PRODUCT = 2
    CART = 3
    CHECKOUT = 4
    DETAILS = 5
    DELIVERY = 6
    PAYMENT = 7
    ORDER = 8


_REACHED_BY = {
    HitName.PAGE_VIEWED: Step.VISIT,
    HitName.COLLECTION_VIEWED: Step.VISIT,
    HitName.PRODUCT_VIEWED: Step.PRODUCT,
    HitName.PRODUCT_ADDED_TO_CART: Step.CART,
    HitName.CART_VIEWED: Step.CART,
    HitName.CHECKOUT_STARTED: Step.CHECKOUT,
    HitName.CHECKOUT_CONTACT_INFO_SUBMITTED: Step.CHECKOUT,
    HitName.CHECKOUT_ADDRESS_INFO_SUBMITTED: Step.DETAILS,
    HitName.CHECKOUT_SHIPPING_INFO_SUBMITTED: Step.DELIVERY,
    HitName.PAYMENT_INFO_SUBMITTED: Step.PAYMENT,
    HitName.CHECKOUT_COMPLETED: Step.ORDER,
    HitName.TRIAL_SEEN: Step.VISIT,
}


def step_reached(name: HitName, quantity: int | None) -> Step:
    """An empty cart is a page like any other."""
    if name is HitName.CART_VIEWED and not quantity:
        return Step.VISIT
    return _REACHED_BY[name]


@dataclass(frozen=True, slots=True)
class Funnel:
    """Visits by the furthest step they reached, and what those with an order paid."""

    ended_at: tuple[int, ...]
    revenue: Decimal = Decimal(0)

    def __post_init__(self) -> None:
        if len(self.ended_at) != len(Step):
            raise ValueError(f"a funnel has {len(Step)} steps, not {len(self.ended_at)}")

    @property
    def visits(self) -> int:
        return self.reached(Step.VISIT)

    def reached(self, step: Step) -> int:
        return sum(self.ended_at[step - 1 :])

    def share(self, step: Step) -> Rate:
        """Of all visits, those that got at least this far."""
        return Rate(self.reached(step), self.visits)

    def went_on(self, step: Step) -> Rate:
        """Of the visits that reached the step before, those that reached this one."""
        if step is Step.VISIT:
            raise ValueError("nothing comes before the visit")
        return Rate(self.reached(step), self.reached(Step(step - 1)))

    @property
    def conversion(self) -> Rate:
        return self.share(Step.ORDER)

    @property
    def cart_abandonment(self) -> Rate:
        return Rate(self.reached(Step.ORDER), self.reached(Step.CART)).others

    @property
    def checkout_abandonment(self) -> Rate:
        return Rate(self.reached(Step.ORDER), self.reached(Step.CHECKOUT)).others

    @property
    def revenue_per_visit(self) -> Decimal | None:
        return self.revenue / self.visits if self.visits else None


NOBODY = Funnel((0,) * len(Step))


def add_up(funnels: Iterable[Funnel]) -> Funnel:
    """Counts are added and rates made from the sums. Rates themselves never are averaged."""
    every = list(funnels)
    if not every:
        return NOBODY
    return Funnel(
        tuple(map(sum, zip(*(funnel.ended_at for funnel in every), strict=True))),
        sum((funnel.revenue for funnel in every), Decimal(0)),
    )
