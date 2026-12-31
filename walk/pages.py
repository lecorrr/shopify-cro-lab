"""The shop from its home page to the cart, and everything that it sells."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from math import ceil

from playwright.async_api import Page, Request, Route, StorageState
from pydantic import BaseModel

from crolab.contracts import Device
from crolab.facts import Barrier, Cards, Link, Pictures, Product
from crolab.facts import Page as Place
from walk.arrival import HOME
from walk.shop import Shop, find, go, read, snap, stop_at_an_error

LIST = "collections/all"
CART = "cart"
CHOSEN = 'form[action*="/cart/add"] [name="id"]'
WCAG_22_AA = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]


class _Variant(BaseModel):
    id: int
    available: bool


class _Sold(BaseModel):
    """As `/products/{handle}.js` tells it."""

    id: int
    title: str
    images: list[str]
    variants: list[_Variant]


@dataclass(frozen=True, slots=True)
class Offer:
    path: str
    product: Product


async def read_offers(shop: Shop, before: StorageState) -> list[Offer]:
    """All on the first page of the list, without their pictures."""

    async def without_pictures(route: Route) -> None:
        if route.request.resource_type == "image":
            await route.abort()
        else:
            await route.continue_()

    async with shop.visit(Device.PHONE, before) as page:
        await page.route("**/*", without_pictures)
        await go(page, LIST)
        handles: list[str] = await page.evaluate("crolab.handles()")
        if not handles:
            raise LookupError(f"{page.url} lists no product")
        return [await _read_offer(page, f"products/{handle}") for handle in handles]


async def _read_offer(page: Page, path: str) -> Offer:
    sold = await read(page, f"{path}.js", _Sold)
    await go(page, path, until="domcontentloaded")
    field = page.locator(CHOSEN)
    if not await field.count():
        raise LookupError(f"{page.url} has no form to buy it")
    chosen = await field.first.input_value()
    variant = next((each for each in sold.variants if str(each.id) == chosen), None)
    if variant is None:
        raise LookupError(f"{page.url} has chosen no variant that it sells")
    product = Product(
        id=str(sold.id),
        title=sold.title,
        pictures=len(sold.images),
        variants_in_stock=sum(each.available for each in sold.variants),
        opens_in_stock=variant.available,
    )
    return Offer(path, product)


@dataclass(frozen=True, slots=True)
class Around:
    """What there is between the home page and the cart, on one device."""

    way_to_products: float
    links: list[Link]
    cards: Cards
    price: float
    button_to_buy: float
    button_to_checkout: float
    asks_for_a_code: bool
    pictures: list[Pictures]
    barriers: list[Barrier]
    photographs: dict[str, bytes]


@asynccontextmanager
async def _open(
    shop: Shop, device: Device, before: StorageState, path: str
) -> AsyncIterator[tuple[Page, list[Request]]]:
    """In a browser that has none of its files yet, together with everything that is sent for it."""
    async with shop.visit(device, before) as page:
        sent: list[Request] = []
        page.on("requestfinished", sent.append)
        await go(page, path)
        await page.evaluate("crolab.loadAll()")
        yield page, sent


async def _measure_pictures(
    page: Page, sent: list[Request], place: Place, device: Device
) -> Pictures | None:
    images = [each for each in sent if each.resource_type == "image"]
    drawings = [each.url for each in images if await _is_drawing(each)]
    widths = await page.evaluate("drawings => crolab.widths(drawings)", drawings)
    if not widths:
        return None
    weight = sum([(await each.sizes())["responseBodySize"] for each in images])
    widest = max(widths, key=lambda each: each["sent_width"] / each["shown_width"])
    return Pictures(page=place, device=device, megabytes=round(weight / 1_000_000, 1), **widest)


async def _is_drawing(image: Request) -> bool:
    answer = await image.response()
    return answer is not None and "svg" in (await answer.header_value("content-type") or "")


async def find_barriers(page: Page, place: Place, device: Device, axe: str | None) -> list[Barrier]:
    if axe is None:
        return []
    await page.evaluate(axe)
    found = await page.evaluate(
        "tags => axe.run(document, { runOnly: tags, resultTypes: ['violations'] })", WCAG_22_AA
    )
    return [
        Barrier(page=place, device=device, rule=each["id"], says=each["help"])
        for each in found["violations"]
    ]


async def look_around(
    shop: Shop, device: Device, before: StorageState, offer: Offer, axe: str | None
) -> Around:
    pictures, barriers, photographs = [], [], {}

    async def look(page: Page, sent: list[Request], place: Place) -> None:
        pictures.append(await _measure_pictures(page, sent, place, device))
        barriers.extend(await find_barriers(page, place, device, axe))

    async with _open(shop, device, before, HOME) as (page, sent):
        await look(page, sent, Place.HOME)
        way, links = await _ends_at(page, "wayToProducts"), await page.evaluate("crolab.links()")
        await page.evaluate("scrollTo(0, document.body.scrollHeight)")
        photographs["footer"] = await snap(page)

    async with _open(shop, device, before, LIST) as (page, sent):
        await look(page, sent, Place.COLLECTION)
        cards = Cards.model_validate(await page.evaluate("crolab.cards()"))

    async with _open(shop, device, before, offer.path) as (page, sent):
        await look(page, sent, Place.PRODUCT)
        price, button = await _ends_at(page, "price"), await _ends_at(page, "buttonToBuy")
        photographs |= await _screen_by_screen(page, ceil(button))
        await put_into_cart(page)
        with_cart = await page.context.storage_state()

    async with _open(shop, device, with_cart, CART) as (page, sent):
        await look(page, sent, Place.CART)
        to_checkout = await _ends_at(page, "buttonToCheckout")
        photographs["cart"] = await snap(page)
        asks_for_a_code = await page.evaluate("crolab.asksForACode()")
        if asks_for_a_code:
            await page.evaluate("crolab.mark('codeField')")
            photographs["code-field"] = await snap(page)

    return Around(
        way_to_products=way,
        links=links,
        cards=cards,
        price=price,
        button_to_buy=button,
        button_to_checkout=to_checkout,
        asks_for_a_code=asks_for_a_code,
        pictures=[each for each in pictures if each],
        barriers=barriers,
        photographs=photographs,
    )


async def put_into_cart(page: Page) -> None:
    button = await find(page, "buttonToBuy")
    # Some themes send the form from a script, and a moment later that opens the cart.
    async with page.expect_response(lambda answer: "/cart/add" in answer.url) as sent:
        await button.click()
    stop_at_an_error(await sent.value)
    await page.wait_for_timeout(1000)
    await page.wait_for_load_state()


async def _ends_at(page: Page, thing: str) -> float:
    screens: float = await page.evaluate("found => crolab.endsAt(found)", await find(page, thing))
    return round(screens, 1)


async def _screen_by_screen(page: Page, screens: int) -> dict[str, bytes]:
    """From the top to the button, which is marked."""
    await page.evaluate("crolab.mark('buttonToBuy')")
    photographs = {}
    for number in range(screens):
        await page.evaluate("number => scrollTo(0, number * innerHeight)", number)
        photographs[f"product-{number + 1}"] = await snap(page)
    return photographs


async def photograph_button(shop: Shop, before: StorageState, offer: Offer) -> bytes:
    """As it greets whoever opens a product that is sold out."""
    async with shop.visit(Device.PHONE, before) as page:
        await go(page, offer.path)
        await page.evaluate("crolab.mark('buttonToBuy')")
        await (await find(page, "buttonToBuy")).scroll_into_view_if_needed()
        return await snap(page)
