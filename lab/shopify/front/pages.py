"""The pages of the shop and the cart, rendered with the theme."""

from __future__ import annotations

from html import escape
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel, Field
from starlette.datastructures import FormData

from lab.shopify.catalogue import BY_HANDLE, BY_VARIANT, PRODUCTS
from lab.shopify.front import events
from lab.shopify.front.checkout import Checkout
from lab.shopify.front.drops import ALL, PAGES, cart_drop, collection_drop, product_drop
from lab.shopify.front.events import Event
from lab.shopify.front.head import head
from lab.shopify.front.rollouts import COOKIE, YEAR, Rollouts
from lab.shopify.front.theme import Page
from lab.shopify.store import Line, Store

CART = "cart"
JUST_ADDED = "_just_added"
MONTH = 30 * 24 * 60 * 60
MOST_OF_ONE = 20


class Added(BaseModel):
    """The form on a product page. Its `id` is the variant."""

    id: int
    quantity: Annotated[int, Field(ge=1, le=MOST_OF_ONE)] = 1


class ShopFront:
    def __init__(self, rollouts: Rollouts, store: Store) -> None:
        self.rollouts, self.store = rollouts, store

    def cart_of(self, request: Request) -> list[Line]:
        return self.store.load_cart(request.cookies.get(CART, ""))

    def answer(self, request: Request, page: Page, *seen: Event, status: int = 200) -> HTMLResponse:
        added = _just_added(request)
        cart = cart_drop(self.cart_of(request))
        header = head([events.page_viewed(), *added, *seen])
        shown = self.rollouts.choose(request)
        response = HTMLResponse(
            shown.theme.render(page, escape(request.url.path), cart, header), status
        )
        if shown.version:
            response.set_cookie(COOKIE, shown.version, max_age=YEAR, httponly=True, samesite="lax")
        if added:
            response.delete_cookie(JUST_ADDED)
        return response


def back_to(address: str) -> RedirectResponse:
    return RedirectResponse(address, status_code=303)


def _just_added(request: Request) -> list[Event]:
    """A form loads another page, so what it has put into the cart is told on that one."""
    match request.cookies.get(JUST_ADDED, "").split("x"):
        case [variant, quantity] if variant.isdigit() and quantity.isdigit():
            return [events.product_added_to_cart(Line(int(variant), int(quantity)))]
        case _:
            return []


def shop_pages(front: ShopFront) -> APIRouter:
    router = APIRouter()

    @router.get("/")
    def home(request: Request) -> Response:
        return front.answer(request, Page("index", "Hangwell"))

    @router.get("/collections/{handle}")
    def collection(request: Request, handle: str) -> Response:
        shown = collection_drop(handle)
        if shown is None:
            raise HTTPException(404)
        products = [each for each in PRODUCTS if handle == ALL or handle in each.collections]
        page = Page("collection", shown["title"], {"collection": shown})
        return front.answer(request, page, events.collection_viewed(shown["title"], products))

    @router.get("/pages/{handle}")
    def text(request: Request, handle: str) -> Response:
        if handle not in PAGES:
            raise HTTPException(404)
        return front.answer(request, Page("page", PAGES[handle]["title"], {"page": PAGES[handle]}))

    @router.post("/contact")
    def newsletter(request: Request) -> Response:
        """Nobody writes a newsletter here, so the address is not kept."""
        return back_to(request.headers.get("referer", "/"))

    return router


def product_pages(front: ShopFront) -> APIRouter:
    router = APIRouter()

    @router.get("/products/{handle}.js")
    def product_as_json(handle: str) -> dict[str, Any]:
        """Of what Shopify answers here, that which somebody has asked for."""
        if handle not in BY_HANDLE:
            raise HTTPException(404)
        sold = product_drop(BY_HANDLE[handle])
        same = {name: sold[name] for name in ("id", "title", "handle", "url", "variants")}
        return same | {"images": [sold["featured_image"]["src"]]}

    @router.get("/products/{handle}")
    def product(request: Request, handle: str, variant: int | None = None) -> Response:
        if handle not in BY_HANDLE:
            raise HTTPException(404)
        found = BY_HANDLE[handle]
        first = found.variants[0]
        chosen = next((each for each in found.variants if each.id == variant), first)
        page = Page("product", found.title, {"product": product_drop(found, variant)})
        return front.answer(request, page, events.product_viewed(found, chosen))

    return router


def cart_pages(front: ShopFront) -> APIRouter:
    router = APIRouter()
    store = front.store

    @router.get("/cart")
    def cart(request: Request) -> Response:
        seen = events.cart_viewed(request.cookies.get(CART), front.cart_of(request))
        return front.answer(request, Page("cart", "Your cart"), seen)

    @router.get("/cart.js")
    def cart_as_json(request: Request) -> dict[str, int]:
        """Of what Shopify answers here, that which somebody has asked for."""
        drop = cart_drop(front.cart_of(request))
        return {name: drop[name] for name in ("item_count", "total_price")}

    @router.post("/cart/add")
    def add(request: Request, added: Annotated[Added, Form()]) -> Response:
        if added.id not in BY_VARIANT or not BY_VARIANT[added.id][1].is_available:
            raise HTTPException(422, "Sold out")
        token = request.cookies.get(CART) or uuid4().hex
        store.save_cart(token, _with(store.load_cart(token), Line(added.id, added.quantity)))
        response = back_to("/cart")
        response.set_cookie(CART, token, max_age=MONTH, samesite="lax")
        response.set_cookie(JUST_ADDED, f"{added.id}x{added.quantity}", samesite="lax")
        return response

    @router.get("/cart/change")
    def change(request: Request, line: int, quantity: int) -> Response:
        lines = front.cart_of(request)
        if not 1 <= line <= len(lines):
            raise HTTPException(400, "There is no such line")
        lines[line - 1] = Line(lines[line - 1].variant, _allowed(quantity))
        store.save_cart(request.cookies[CART], [each for each in lines if each.quantity])
        return back_to("/cart")

    @router.post("/cart")
    async def update(request: Request) -> Response:
        """Both buttons of the cart. The browser sends the name of the one that was pressed."""
        async with request.form() as form:
            lines = _as_written(front.cart_of(request), form)
            wants_to_pay = "checkout" in form
        store.save_cart(request.cookies.get(CART, ""), lines)
        if not wants_to_pay or not lines:
            return back_to("/cart")
        token = uuid4().hex
        store.save_checkout(token, Checkout(lines=lines).model_dump_json())
        return back_to(f"/checkouts/{token}")

    return router


def _as_written(lines: list[Line], form: FormData) -> list[Line]:
    quantities = [str(quantity) for quantity in form.getlist("updates[]")]
    if len(quantities) != len(lines) or not all(each.isdecimal() for each in quantities):
        raise HTTPException(400, "The cart has changed in another window")
    changed = [
        Line(line.variant, _allowed(int(quantity)))
        for line, quantity in zip(lines, quantities, strict=True)
    ]
    return [line for line in changed if line.quantity]


def _with(lines: list[Line], new: Line) -> list[Line]:
    """The same print twice is one line."""
    others = [line for line in lines if line.variant != new.variant]
    same = sum(line.quantity for line in lines if line.variant == new.variant)
    return [*others, Line(new.variant, _allowed(same + new.quantity))]


def _allowed(quantity: int) -> int:
    return min(max(quantity, 0), MOST_OF_ONE)
