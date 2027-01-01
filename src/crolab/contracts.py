"""What crosses a border: hits from the pixel, orders from Shopify.

Moments carry a time zone. Money is a Decimal in the currency of the shop, with VAT, as an EU shop
shows its prices.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


class HitName(StrEnum):
    """Shopify's standard events, those of them that the pixel sends on, and one of our theme."""

    PAGE_VIEWED = "page_viewed"
    COLLECTION_VIEWED = "collection_viewed"
    PRODUCT_VIEWED = "product_viewed"
    PRODUCT_ADDED_TO_CART = "product_added_to_cart"
    CART_VIEWED = "cart_viewed"
    CHECKOUT_STARTED = "checkout_started"
    CHECKOUT_CONTACT_INFO_SUBMITTED = "checkout_contact_info_submitted"
    CHECKOUT_ADDRESS_INFO_SUBMITTED = "checkout_address_info_submitted"
    CHECKOUT_SHIPPING_INFO_SUBMITTED = "checkout_shipping_info_submitted"
    PAYMENT_INFO_SUBMITTED = "payment_info_submitted"
    CHECKOUT_COMPLETED = "checkout_completed"
    TRIAL_SEEN = "trial_seen"


IN_CHECKOUT = frozenset(
    {
        HitName.CHECKOUT_STARTED,
        HitName.CHECKOUT_CONTACT_INFO_SUBMITTED,
        HitName.CHECKOUT_ADDRESS_INFO_SUBMITTED,
        HitName.CHECKOUT_SHIPPING_INFO_SUBMITTED,
        HitName.PAYMENT_INFO_SUBMITTED,
        HitName.CHECKOUT_COMPLETED,
    }
)


class Device(StrEnum):
    PHONE = "phone"
    TABLET = "tablet"
    COMPUTER = "computer"


class Version(StrEnum):
    """Of a shop in an A/B test: as it is, or with the change that is tried out."""

    CONTROL = "control"
    TREATMENT = "treatment"


def _cut_after(most: int) -> BeforeValidator:
    """Not refused, because a visit that loses its first hit looks as if it came from nowhere."""

    def cut(text: object) -> object:
        return re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", text)[:most] if isinstance(text, str) else text

    return BeforeValidator(cut)


# Shopify does not say what these look like, only that they are texts.
Token = Annotated[str, StringConstraints(pattern=r"^[!-~]{1,255}$")]
# The folder of its plan in trials/.
TrialName = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=60)]
# As many digits as always fit into a bigint.
ShopifyId = Annotated[str, StringConstraints(pattern=r"^[0-9]{1,18}$")]
Tag = Annotated[str, _cut_after(100), StringConstraints(strip_whitespace=True)]
# What a shop has written: a name, a link, a button.
Text = Annotated[str, _cut_after(500), StringConstraints(strip_whitespace=True)]


class Hit(BaseModel):
    """One event of one visitor. Name, e-mail and address stay in the browser."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: Token
    name: HitName
    at: AwareDatetime
    visitor: Token
    device: Device
    path: Annotated[str, _cut_after(300), StringConstraints(pattern=r"^/")]
    referrer: Tag | None = None
    utm_source: Tag | None = None
    utm_medium: Tag | None = None
    utm_campaign: Tag | None = None
    product: ShopifyId | None = None
    variant: ShopifyId | None = None
    quantity: Annotated[int, Field(ge=0, le=1_000_000)] | None = None
    amount: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)] | None = None
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")] | None = None
    checkout: Token | None = None
    country: Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")] | None = None
    trial: TrialName | None = None
    version: Version | None = None

    @model_validator(mode="after")
    def _names_its_checkout(self) -> Self:
        if self.name in IN_CHECKOUT and self.checkout is None:
            raise ValueError(f"{self.name} without the token of its checkout")
        return self

    @model_validator(mode="after")
    def _names_its_trial(self) -> Self:
        named = [self.trial is not None, self.version is not None]
        if named != [self.name is HitName.TRIAL_SEEN] * 2:
            raise ValueError("a trial and its version belong to trial_seen, and both of them")
        return self


@dataclass(frozen=True, slots=True)
class Order:
    """An order as Shopify has it. `subtotal` is after discounts and before delivery."""

    order_id: int
    name: str
    created_at: datetime
    updated_at: datetime
    cancelled_at: datetime | None
    is_test: bool
    checkout: str | None
    subtotal: Decimal
    delivery: Decimal
    currency: str
