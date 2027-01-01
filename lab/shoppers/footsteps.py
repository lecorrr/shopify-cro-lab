"""What a visit leaves behind: hits, as the pixel would send them, and maybe an order."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from random import Random

from lab.shopify.catalogue import BY_VARIANT, COLLECTIONS, Product
from lab.shopify.store import Line, NewOrder, stamp
from lab.shoppers.baskets import Basket
from lab.shoppers.crowd import Visit, some_uuid
from lab.shoppers.storefront import Seen
from lab.shoppers.world import (
    CANCEL_THE_ORDER,
    CLOSE_BEFORE_THE_LAST_PAGE,
    LEAVE_THE_PHONE_FOR_A_WHILE,
    LOOK_INTO_AN_EMPTY_CART,
    TODAY,
    Reached,
)

type Details = dict[str, str | float]


@dataclass(frozen=True, slots=True)
class Told:
    """One event that a page tells the pixel, and how far somebody is who causes it."""

    name: str
    reached: Reached = Reached.SHOP
    details: Details = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Page:
    path: str
    events: tuple[Told, ...]


@dataclass(frozen=True, slots=True)
class Footstep:
    at: datetime
    path: str
    told: Told
    is_on_first_page: bool


@dataclass(frozen=True, slots=True)
class Walk:
    visit: Visit
    footsteps: list[Footstep]
    order: NewOrder | None


def walk(visit: Visit, random: Random) -> Walk:
    checkout = f"{random.getrandbits(128):032x}"
    closes_early = random.random() < CLOSE_BEFORE_THE_LAST_PAGE
    pages = list(pages_of(visit, checkout, random, sees_thanks=not closes_early))
    footsteps = steps_on(pages, visit.at, random)
    order = None
    if visit.reached is Reached.ORDER:
        order = _order(visit.basket, checkout, footsteps[-1].at, random)
    return Walk(visit, footsteps, order)


def steps_on(pages: list[Page], begin: datetime, random: Random) -> list[Footstep]:
    # Of those who open more than one page, some are called to dinner in between.
    dinner = 0
    if len(pages) > 1 and random.random() < LEAVE_THE_PHONE_FOR_A_WHILE:
        dinner = random.randrange(1, len(pages))
    steps = []
    at = begin
    for number, page in enumerate(pages):
        if number:
            at += timedelta(seconds=4 + random.expovariate(1 / 25))
        if number and number == dinner:
            at += timedelta(minutes=random.uniform(30, 150))
        for place, told in enumerate(page.events):
            moment = at + timedelta(milliseconds=40 * place)
            steps.append(Footstep(moment, page.path, told, is_on_first_page=number == 0))
    return steps


def pages_of(
    visit: Visit, checkout: str, random: Random, *, sees_thanks: bool = True
) -> Iterator[Page]:
    if visit.has_old_basket:
        yield _cart(visit.basket)
    elif visit.reached is Reached.SHOP:
        yield from _looking_around(random)
    else:
        yield from _shopping(visit, random)
    if visit.reached >= Reached.CHECKOUT:
        yield from _checkout(visit, checkout, sees_thanks=sees_thanks)


def _looking_around(random: Random) -> Iterator[Page]:
    for _ in range(random.choices((1, 2, 3), (62, 26, 12))[0]):
        if random.random() < 0.45:
            yield Page("/", (Told("page_viewed"),))
        else:
            yield _collection(random.choice(list(COLLECTIONS)))
    if random.random() < LOOK_INTO_AN_EMPTY_CART:
        nothing: Details = {"amount": 0.0, "currency": "EUR", "quantity": 0}
        yield Page("/cart", (Told("page_viewed"), Told("cart_viewed", details=nothing)))


def _shopping(visit: Visit, random: Random) -> Iterator[Page]:
    if random.random() < 0.6:
        yield _collection(random.choice(visit.basket.first.collections))
    yield _product(visit.basket.first, visit.seen)
    if visit.reached < Reached.CART:
        return
    lines: list[Line] = []
    for line in visit.basket.lines:
        if lines:
            yield _product(BY_VARIANT[line.variant][0], visit.seen)
        # The page of a print adds one of it. How many it should be is said in the cart.
        yield _cart(Basket((*lines, Line(line.variant, 1))), just_added=line.variant)
        lines.append(line)
        if line.quantity > 1:
            yield _cart(Basket(tuple(lines)))


def _checkout(visit: Visit, checkout: str, *, sees_thanks: bool) -> Iterator[Page]:
    basket, reached = visit.basket, visit.reached
    details: Details = {
        **_money(basket.goods),
        "checkout": checkout,
        "quantity": basket.quantity,
    }
    address: Details = {**details, "country": visit.visitor.country}

    def page(name: str, *told: Told) -> Page:
        return Page(f"/checkouts/{checkout}/{name}", (Told("page_viewed"), *told))

    yield page("information", Told("checkout_started", Reached.CHECKOUT, details))
    if reached >= Reached.ADDRESS:
        contact = Told("checkout_contact_info_submitted", Reached.CHECKOUT, address)
        sent_to = Told("checkout_address_info_submitted", Reached.ADDRESS, address)
        yield page("shipping", contact, sent_to)
    if reached >= Reached.DELIVERY:
        yield page("payment", Told("checkout_shipping_info_submitted", Reached.DELIVERY, address))
    if reached < Reached.PAYMENT:
        return
    paid = Told("payment_info_submitted", Reached.PAYMENT, address)
    if reached is Reached.ORDER and sees_thanks:
        yield page("thank-you", paid, Told("checkout_completed", Reached.ORDER, address))
    else:
        yield page("payment", paid)


def _collection(handle: str) -> Page:
    return Page(f"/collections/{handle}", (Told("page_viewed"), Told("collection_viewed")))


def _product(product: Product, seen: Seen | None) -> Page:
    # Shopify tells the first variant, whichever the theme has chosen for the visitor.
    first = product.variants[0]
    details = _variant(product, first.id) | _money(first.price)
    told = [Told("page_viewed"), Told("product_viewed", Reached.PRODUCT, details)]
    if seen:
        told.append(Told("trial_seen", details={"trial": seen.trial, "version": seen.version}))
    return Page(f"/products/{product.handle}", tuple(told))


def _cart(basket: Basket, just_added: int | None = None) -> Page:
    events = [Told("page_viewed")]
    if just_added is not None:
        product, variant = BY_VARIANT[just_added]
        details = _variant(product, just_added) | _money(variant.price) | {"quantity": 1}
        events.append(Told("product_added_to_cart", Reached.CART, details))
    contents = _money(basket.goods) | {"quantity": basket.quantity}
    return Page("/cart", (*events, Told("cart_viewed", Reached.CART, contents)))


def _variant(product: Product, variant: int) -> Details:
    return {"product": str(product.id), "variant": str(variant)}


def _money(amount: Decimal) -> Details:
    return {"amount": float(amount), "currency": "EUR"}


def _order(basket: Basket, checkout: str, at: datetime, random: Random) -> NewOrder:
    """Changed once more when it is sent, or when the customer thinks better of it."""
    changed = min(at + timedelta(hours=random.uniform(3, 60)), TODAY)
    is_cancelled = random.random() < CANCEL_THE_ORDER and changed < TODAY
    return NewOrder(
        created_at=stamp(at),
        updated_at=stamp(changed),
        cancelled_at=stamp(changed) if is_cancelled else None,
        test=False,
        checkout_token=checkout,
        subtotal=str(basket.goods),
        delivery=str(basket.delivery),
    )


def as_hit(footstep: Footstep, visit: Visit, random: Random) -> dict[str, object]:
    """In the words of the pixel. Only the first page of a visit knows where it came from."""
    hit: dict[str, object] = {
        "id": f"sh-{some_uuid(random)}",
        "name": footstep.told.name,
        "at": footstep.at.astimezone(UTC).isoformat(timespec="milliseconds"),
        "visitor": visit.visitor.id,
        "device": visit.visitor.device,
        # As the pixel does it: what stands behind this word could be a key.
        "path": "/checkouts" if footstep.path.startswith("/checkouts/") else footstep.path,
        **footstep.told.details,
    }
    if footstep.is_on_first_page:
        tags = visit.tags
        hit |= {
            "referrer": tags.referrer,
            "utm_source": tags.source,
            "utm_medium": tags.medium,
            "utm_campaign": tags.campaign,
        }
    return hit
