"""What a walk through a shop finds. Only what is there, and no word on whether that is good.

Every number is as round here as anybody will read it, so that a verdict never turns on a digit that
is not shown. Money is in the currency of the shop.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from crolab.contracts import Device, ShopifyId, Text

# Seconds that the walk waits for a page, and that it watches whether something opens by itself.
PATIENCE = 20
WATCHED_FOR = 12

Count = Annotated[int, Field(ge=0)]
Width = Annotated[int, Field(gt=0)]
Measure = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Amount = Annotated[Decimal, Field(ge=0, decimal_places=2)]
CountryCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Page(StrEnum):
    HOME = "home"
    COLLECTION = "collection"
    PRODUCT = "product"
    CART = "cart"
    # Those of the checkout. Where a shop has several of them on one page, it is the first.
    SIGN_IN = "sign-in"
    ADDRESS = "address"
    DELIVERY = "delivery"
    PAYMENT = "payment"


class Loading(Fact):
    """How a page comes to a phone that has a slow connection."""

    page: Page
    # Seconds until the largest thing on the first screen was there. None after all of PATIENCE.
    largest_after: Measure | None
    # What a browser counts as moved, while nobody has touched anything.
    shift: Measure


class Pictures(Fact):
    """The pictures of a page, and the one of them that is sent largest for its place."""

    page: Page
    device: Device
    megabytes: Measure
    sent_width: Width
    shown_width: Width


class Ends(Fact):
    """Where a thing ends, in screens from the top of its page: 2.3 is on the third screen."""

    phone: Measure
    computer: Measure


class Barrier(Fact):
    """What axe-core has found that keeps people with a disability out."""

    page: Page
    device: Device
    rule: Text
    says: Text


class Cards(Fact):
    """The products on the first page of the list."""

    shown: Count
    with_picture: Count
    with_name: Count
    with_price: Count


class Product(Fact):
    id: ShopifyId
    title: Text
    pictures: Count
    variants_in_stock: Count
    opens_in_stock: bool


class Button(Fact):
    says: Text
    # Colours, border and font, as the browser has worked them out.
    look: Text


class CookieQuestion(Fact):
    agree: Button
    refuse: Button | None


class PopUp(Fact):
    """What opened by itself over the page."""

    device: Device
    after: Measure
    # Of the screen, so 1 is all of it.
    covers: Measure


class Link(Fact):
    says: Text
    path: Text


class Stop(Fact):
    """A page on the way from a product to the payment, and every amount of money that it names."""

    page: Page
    amounts: tuple[Amount, ...]


class Checkout(Fact):
    # What the cart asks for, after every discount that the shop gives by itself.
    goods: Amount
    # What the page to pay asks for. None if it does not say so.
    total: Amount | None
    # With an address in the first of the countries.
    stops: tuple[Stop, ...]
    ways_to_pay: Mapping[CountryCode, tuple[str, ...]]

    @model_validator(mode="after")
    def _is_walked_to_the_end(self) -> Self:
        if not self.stops or self.stops[-1].page is not Page.PAYMENT:
            raise ValueError("the last stop of a checkout is the payment")
        return self


class Facts(Fact):
    shop: Text
    walked_on: date
    loading: Annotated[tuple[Loading, ...], Field(min_length=1)]
    pictures: Annotated[tuple[Pictures, ...], Field(min_length=1)]
    way_to_products: Ends
    price: Ends
    button_to_buy: Ends
    button_to_checkout: Ends
    # None if nobody has looked for them.
    barriers: tuple[Barrier, ...] | None
    cards: Cards
    products: Annotated[tuple[Product, ...], Field(min_length=1)]
    cookie_question: CookieQuestion | None
    pop_ups: tuple[PopUp, ...]
    asks_for_a_code: bool
    links: tuple[Link, ...]
    checkout: Checkout
