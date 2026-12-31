"""From the cart to the page where somebody would pay, and no further.

This knows Shopify's checkout as it is on three pages. Nothing here presses the button that pays.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from playwright.async_api import Page, StorageState
from pydantic import BaseModel

from crolab.contracts import Device
from crolab.core.countries import CARD, country_name
from crolab.facts import Barrier, Checkout, Stop
from crolab.facts import Page as Place
from walk.pages import CART, Offer, find_barriers, put_into_cart
from walk.shop import Shop, find, go, read, snap

# Museums, so that every address exists and nobody lives there.
ADDRESSES: Mapping[str, Mapping[str, str]] = {
    "NL": {
        "address-line1": "Museumstraat 1",
        "postal-code": "1071 XX",
        "address-level2": "Amsterdam",
    },
    "DE": {"address-line1": "Bodestraße 1", "postal-code": "10178", "address-level2": "Berlin"},
    "BE": {
        "address-line1": "Regentschapsstraat 3",
        "postal-code": "1000",
        "address-level2": "Brussel",
    },
    "FR": {"address-line1": "Rue de Rivoli 99", "postal-code": "75001", "address-level2": "Paris"},
    "AT": {
        "address-line1": "Maria-Theresien-Platz 1",
        "postal-code": "1010",
        "address-level2": "Wien",
    },
    "IE": {
        "address-line1": "Merrion Square West",
        "postal-code": "D02 K303",
        "address-level2": "Dublin",
    },
}
NAME = {"given-name": "Audit", "family-name": "No Order"}
# Of these countries, Shopify wants to know it in one.
COUNTIES = {"IE": "Dublin"}
MOST_PAGES = 10

_COUNTRY = '[autocomplete~="country"]'
_COUNTY = '[autocomplete~="address-level1"]'
_CODE = '[autocomplete="one-time-code"]'
_EMAIL = '[type="email"], [autocomplete~="email"]'
# What tells one page from another. The delivery has nothing of its own but a choice.
_FIELDS = {
    Place.ADDRESS: '[autocomplete~="address-line1"]',
    # Shopify keeps the fields of a card in frames that the page cannot look into.
    Place.PAYMENT: '[autocomplete="cc-number"], iframe[title*="card number" i]',
    Place.SIGN_IN: f"{_CODE}, {_EMAIL}",
}
_WAYS_TO_PAY = {
    CARD: r"credit card|debit card|card number",
    # As it is written, because a lamp in the cart may be ideal, too.
    "iDEAL": r"(?-i:iDEAL|IDEAL)",
    "Bancontact": r"bancontact",
    "PayPal": r"paypal",
    "Klarna": r"klarna",
    "EPS": r"eps",
    "Apple Pay": r"apple pay",
    "Google Pay": r"google pay",
    "Shop Pay": r"shop pay",
}


class _Cart(BaseModel):
    """As `/cart.js` tells it, in cents and after every discount."""

    total_price: int


@dataclass(frozen=True, slots=True)
class Buyer:
    email: str
    # What the shop has sent to that address, if it wants somebody to sign in.
    read_code: Callable[[Page], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class Way:
    checkout: Checkout
    barriers: list[Barrier]
    photographs: dict[str, bytes]


async def go_to_pay(
    shop: Shop, before: StorageState, offer: Offer, buyer: Buyer, axe: str | None
) -> Way:
    async with shop.visit(Device.PHONE, before) as page:
        stops, barriers, photographs = [], [], {}

        async def stop(place: Place) -> None:
            amounts = await page.evaluate("crolab.amounts()")
            stops.append(Stop(page=place, amounts=amounts))
            if place not in {Place.PRODUCT, Place.CART}:
                photographs[place.value] = await snap(page)
                barriers.extend(await find_barriers(page, place, Device.PHONE, axe))

        await go(page, offer.path)
        await stop(Place.PRODUCT)
        await put_into_cart(page)
        await go(page, CART)
        await stop(Place.CART)
        cart = await read(page, f"{CART}.js", _Cart)
        to_checkout = await find(page, "buttonToCheckout")
        async with page.expect_navigation():
            await to_checkout.click()

        countries: list[str] = []
        address = ""
        async for place in _pages_until_payment(page, "somebody"):
            if place is not stops[-1].page:
                await stop(place)
            if place is Place.SIGN_IN:
                await _sign_in(page, buyer)
            if place is Place.ADDRESS:
                address, countries = page.url, await _countries(page)
                await _fill_in(page, countries[0], buyer)
        if not countries:
            raise LookupError(f"{page.url} came without a question for an address")

        total = await page.evaluate("crolab.total()")
        ways = {countries[0]: await _ways_to_pay(page)}
        for country in countries[1:]:
            await _go_on_from(page, address, country, buyer)
            ways[country] = await _ways_to_pay(page)
    goods = Decimal(cart.total_price) / 100
    checkout = Checkout(goods=goods, total=total, stops=tuple(stops), ways_to_pay=ways)
    return Way(checkout, barriers, photographs)


async def _go_on_from(page: Page, address: str, country: str, buyer: Buyer) -> None:
    """To the payment once more, as somebody who lives elsewhere."""
    await go(page, address)
    async for place in _pages_until_payment(page, f"somebody from {country_name(country)}"):
        if place is Place.ADDRESS:
            await _fill_in(page, country, buyer)


async def _pages_until_payment(page: Page, who: str) -> AsyncIterator[Place]:
    """Whoever gets one of them has to fill it in before they ask for the next."""
    for _ in range(MOST_PAGES):
        place = await _place_of(page)
        yield place
        if place is Place.PAYMENT:
            return
        await _go_on(page)
    raise LookupError(f"{page.url} is as far as {who} gets in {MOST_PAGES} pages")


async def _place_of(page: Page) -> Place:
    for place, field in _FIELDS.items():
        if await page.locator(field).locator("visible=true").count():
            return place
    return Place.DELIVERY


async def _go_on(page: Page) -> None:
    async with page.expect_navigation():
        await page.get_by_role("button", name=re.compile("^continue", re.IGNORECASE)).click()


async def _sign_in(page: Page, buyer: Buyer) -> None:
    code = page.locator(_CODE)
    if await code.is_visible():
        await code.fill(await buyer.read_code(page))
    else:
        await page.locator(_EMAIL).fill(buyer.email)


async def _countries(page: Page) -> list[str]:
    offered = await page.locator(f"{_COUNTRY} option").evaluate_all(
        "all => all.map(each => each.value)"
    )
    known = [country for country in ADDRESSES if country in offered]
    if not known:
        raise LookupError(f"we have an address in none of the countries: {', '.join(offered)}")
    return known


async def _fill_in(page: Page, country: str, buyer: Buyer) -> None:
    await page.locator(_COUNTRY).select_option(country)
    for field, value in {**NAME, **ADDRESSES[country]}.items():
        await page.locator(f'[autocomplete~="{field}"]').fill(value)
    # Whoever needs no account is asked for it here, and somebody in Ireland for a county.
    email, county = page.locator(_EMAIL), page.locator(_COUNTY)
    if await email.is_visible():
        await email.fill(buyer.email)
    if country in COUNTIES and await county.is_visible():
        await county.select_option(label=COUNTIES[country])


async def _ways_to_pay(page: Page) -> tuple[str, ...]:
    words = await page.evaluate("crolab.words()")
    ways = tuple(
        way
        for way, name in _WAYS_TO_PAY.items()
        if re.search(rf"\b({name})\b", words, re.IGNORECASE)
    )
    if CARD not in ways:
        # A field for its number is on this page, so other ways may stand there unread as well.
        raise LookupError(f"{page.url} asks for the number of a card in words that we do not know")
    return ways
