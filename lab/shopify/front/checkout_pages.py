"""Shopify's checkout, in three pages behind a sign-in. Nothing here is a real payment."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from pydantic import BaseModel

from lab.shopify.catalogue import BY_VARIANT
from lab.shopify.front import events
from lab.shopify.front.checkout import COUNTRIES, STEPS, Address, Checkout, Email, Filled
from lab.shopify.front.head import head
from lab.shopify.store import NewOrder, Store, stamp

# The numbers that Shopify's own test gateway knows: 1 pays, 2 is declined, 3 breaks.
PAYS, DECLINED = "1", "2"


class Card(BaseModel):
    number: Filled
    name: Filled
    expiry: Filled
    security_code: Filled


def money(amount: Decimal) -> str:
    return f"€{amount:.2f}"


class CheckoutPages:
    def __init__(self, store: Store, now: Callable[[], datetime]) -> None:
        self._store, self._now = store, now
        self._jinja = Environment(
            loader=FileSystemLoader(Path(__file__).with_name("templates")),
            autoescape=True,
            undefined=StrictUndefined,
        )
        self._jinja.filters["money"] = money

    def load(self, token: str) -> Checkout:
        state = self._store.load_checkout(token)
        if state is None:
            raise HTTPException(404)
        return Checkout.model_validate_json(state)

    def go_on(self, token: str, checkout: Checkout, *happened: str) -> Response:
        """Remembers what the customer has done, for the pixel on the page that comes next."""
        checkout.news += happened
        self._store.save_checkout(token, checkout.model_dump_json())
        return RedirectResponse(f"/checkouts/{token}/{checkout.next_step}", 303)

    def show(self, token: str, step: str, problem: str = "") -> Response:
        checkout = self.load(token)
        if not checkout.is_open(step):
            return self.go_on(token, checkout)
        news = [events.checkout_event(name, token, checkout) for name in checkout.news]
        order = self._store.order_of(token)
        page = self._jinja.get_template(f"{step}.html").render(
            # Shopify runs no pixel on the page where a customer signs in.
            head="" if step == "sign-in" else head([events.page_viewed(), *news]),
            token=token,
            checkout=checkout,
            lines=[(line, *BY_VARIANT[line.variant]) for line in checkout.lines],
            countries=COUNTRIES,
            order_name=order.name if order else None,
            problem=problem,
        )
        checkout.news = []
        self._store.save_checkout(token, checkout.model_dump_json())
        return HTMLResponse(page)

    def sign_in(self, token: str, code: str) -> Response:
        checkout = self.load(token)
        if code.strip() != checkout.code:
            return self.show(token, "sign-in", "That is not the code. Look at it once more.")
        checkout.is_signed_in = True
        return self.go_on(token, checkout, "checkout_started")

    def pay(self, token: str, card: Card) -> Response:
        checkout = self.load(token)
        if checkout.next_step != "payment":
            return self.go_on(token, checkout)
        if card.number != PAYS:
            self.go_on(token, checkout, "payment_info_submitted")
            problem = "Your card was declined." if card.number == DECLINED else "Try again later."
            return self.show(token, "payment", problem)
        self._store.add_orders([_order(token, checkout, stamp(self._now()))])
        placed = self._store.order_of(token)
        checkout.order = str(placed.id) if placed else None
        return self.go_on(token, checkout, "payment_info_submitted", "checkout_completed")


def checkout_pages(store: Store, now: Callable[[], datetime]) -> APIRouter:
    router = APIRouter(prefix="/checkouts/{token}")
    pages = CheckoutPages(store, now)

    @router.get("")
    def enter(token: str) -> Response:
        return pages.go_on(token, pages.load(token))

    @router.get("/{step}")
    def show(token: str, step: str) -> Response:
        if step not in STEPS:
            raise HTTPException(404)
        return pages.show(token, step)

    @router.post("/sign-in")
    def ask_for_code(token: str, email: Annotated[Email, Form()]) -> Response:
        checkout = pages.load(token)
        checkout.email = email
        return pages.go_on(token, checkout)

    @router.post("/code")
    def sign_in(token: str, code: Annotated[str, Form()]) -> Response:
        return pages.sign_in(token, code)

    @router.post("/information")
    def information(token: str, address: Annotated[Address, Form()]) -> Response:
        checkout = pages.load(token)
        checkout.address, checkout.delivery = address, None
        submitted = ("checkout_contact_info_submitted", "checkout_address_info_submitted")
        return pages.go_on(token, checkout, *submitted)

    @router.post("/shipping")
    def shipping(token: str) -> Response:
        checkout = pages.load(token)
        checkout.delivery = checkout.delivery_price
        return pages.go_on(token, checkout, "checkout_shipping_info_submitted")

    @router.post("/payment")
    def payment(token: str, card: Annotated[Card, Form()]) -> Response:
        return pages.pay(token, card)

    return router


def _order(token: str, checkout: Checkout, at: str) -> NewOrder:
    """Paid with the test gateway, so Shopify marks it as a test and no report counts it."""
    return NewOrder(
        created_at=at,
        updated_at=at,
        cancelled_at=None,
        test=True,
        checkout_token=token,
        subtotal=str(checkout.goods),
        delivery=str(checkout.delivery),
    )
