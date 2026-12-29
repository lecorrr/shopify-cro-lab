"""A checkout from the first step to the order, and what it has to know at each.

A shop can say little about these steps, unless it pays for Shopify Plus. What Hangwell has chosen
in its settings is that customers need an account and pay by card.
"""

from __future__ import annotations

import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from lab.shopify.catalogue import BY_VARIANT, delivery_cost
from lab.shopify.store import Line

CURRENCY = "EUR"
STEPS = ("sign-in", "information", "shipping", "payment", "thank-you")

Filled = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Email = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
]


@dataclass(frozen=True, slots=True)
class Country:
    name: str
    vat: int


COUNTRIES: Mapping[str, Country] = {
    "AT": Country("Austria", 20),
    "BE": Country("Belgium", 21),
    "FR": Country("France", 20),
    "DE": Country("Germany", 19),
    "IE": Country("Ireland", 23),
    "NL": Country("Netherlands", 21),
}


class Address(BaseModel):
    country: Annotated[str, Field(pattern=f"^({'|'.join(COUNTRIES)})$")]
    first_name: Filled
    last_name: Filled
    street: Filled
    postal_code: Filled
    city: Filled


def _code() -> str:
    return f"{secrets.randbelow(1_000_000):06}"


class Checkout(BaseModel):
    lines: list[Line]
    # Shopify sends it by e-mail. This shop shows it on the page instead.
    code: str = Field(default_factory=_code)
    email: Email | None = None
    is_signed_in: bool = False
    address: Address | None = None
    delivery: Decimal | None = None
    order: str | None = None
    # What has happened since the last page, for the pixel on the next one.
    news: list[str] = []

    @property
    def goods(self) -> Decimal:
        return sum(
            (BY_VARIANT[line.variant][1].price * line.quantity for line in self.lines), Decimal()
        )

    @property
    def delivery_price(self) -> Decimal:
        return delivery_cost(self.goods, [BY_VARIANT[line.variant][1] for line in self.lines])

    @property
    def total(self) -> Decimal:
        return self.goods + (self.delivery or Decimal())

    @property
    def country(self) -> str | None:
        return self.address.country if self.address else None

    @property
    def vat(self) -> Decimal:
        """It is in the prices already."""
        rate = COUNTRIES[self.country or "NL"].vat
        return (self.total * rate / (100 + rate)).quantize(Decimal("0.01"))

    @property
    def next_step(self) -> str:
        if self.order:
            return "thank-you"
        if not self.is_signed_in:
            return "sign-in"
        if self.address is None:
            return "information"
        return "shipping" if self.delivery is None else "payment"

    def is_open(self, step: str) -> bool:
        """A customer can go back, but not ahead, and once the order is placed nowhere else."""
        if self.next_step in ("sign-in", "thank-you"):
            return step == self.next_step
        return step != "sign-in" and STEPS.index(step) <= STEPS.index(self.next_step)
