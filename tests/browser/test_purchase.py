"""The list that the counting is accepted by, but for its last line, which needs a night.

See docs/client/measurement-plan.md.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from time import monotonic
from typing import Any

import pytest
from playwright.sync_api import BrowserContext, Locator, Page, Playwright, Request, Route, expect

from crolab.contracts import HitName
from tests.browser.conftest import DESK, SHOP, NewContext

pytestmark = pytest.mark.browser

# What a customer types, and what must therefore never reach the desk.
PERSONAL = {
    "E-mail address": "mila@example.com",
    "First name": "Mila",
    "Last name": "Jansen",
    "Street and number": "Kinderhuissingel 12",
    "Postal code": "2013 AS",
    "City": "Haarlem",
}


def listen(context: BrowserContext) -> list[dict[str, Any]]:
    """Fills up with everything that the browser sends to the desk."""
    sent: list[dict[str, Any]] = []

    def note(request: Request) -> None:
        if request.url == f"{DESK}/collect" and request.post_data:
            sent.extend(json.loads(request.post_data)["hits"])

    context.on("request", note)
    return sent


class LiveView:
    """The desk, open in a window beside the shop."""

    def __init__(self, window: BrowserContext, customer: BrowserContext) -> None:
        self._page, self._customer = window.new_page(), customer

    def shows(self, what: str, times: int = 1) -> Locator:
        """Waits for it, because no customer leaves a page as fast as this robot would."""
        give_up = monotonic() + 10
        while True:
            self._page.goto(f"{DESK}/live")
            of_this_browser = self._page.get_by_role("row").filter(has_text=self._visitor())
            rows = of_this_browser.filter(has_text=what)
            if (count := rows.count()) == times:
                return rows
            assert monotonic() < give_up, f"{what} is there {count} times, and not {times}"

    def _visitor(self) -> str:
        """The number of this browser, which it has from the moment its owner agreed."""
        cookies = self._customer.cookies(SHOP)
        names = [cookie["value"] for cookie in cookies if cookie["name"] == "_client_id"]
        return names[0][:8] if names else "nobody yet"


def arrive(page: Page, answer: str | None) -> None:
    page.goto(f"{SHOP}/collections/all?utm_source=instagram&utm_medium=paid_social")
    if answer:
        page.get_by_role("button", name=answer).click()


def open_a_print(page: Page) -> None:
    page.get_by_role("link", name=re.compile("Eclipse")).first.click()
    page.wait_for_url("**/products/eclipse")


def put_it_into_the_cart(page: Page) -> None:
    page.get_by_role("radio", name="Oak").check()
    page.get_by_role("radio", name="50 × 70 cm").check()
    page.get_by_role("button", name="Add to cart").click()
    page.wait_for_url("**/cart")


def sign_in(page: Page) -> None:
    page.get_by_role("button", name="Check out").click()
    page.get_by_label("E-mail address").fill(PERSONAL["E-mail address"])
    page.get_by_role("button", name="Continue").click()
    page.get_by_label("Six-digit code").fill(page.locator(".note strong").inner_text())
    page.get_by_role("button", name="Continue").click()


def give_an_address(page: Page) -> None:
    page.get_by_label("Country").select_option("NL")
    for label in list(PERSONAL)[1:]:
        page.get_by_label(label).fill(PERSONAL[label])
    page.get_by_role("button", name="Continue to shipping").click()


def pay(page: Page, card: str) -> None:
    page.get_by_label("Card number").fill(card)
    page.get_by_label("Name on card").fill("M Jansen")
    page.get_by_label(re.compile("Expiration")).fill("12 / 29")
    page.get_by_label("Security code").fill("123")
    page.get_by_role("button", name=re.compile("Pay")).click()


@pytest.mark.parametrize(
    ("device", "kind"), [("iPhone 13", "phone"), ("Desktop Chrome", "computer")]
)
def test_a_purchase_is_seen_from_the_first_page_to_the_last(
    visitor: NewContext, playwright: Playwright, device: str, kind: str
) -> None:
    context = visitor(**playwright.devices[device])
    sent, page, live = listen(context), context.new_page(), LiveView(visitor(), context)
    arrive(page, "Yes, count me")
    landing = live.shows(HitName.COLLECTION_VIEWED)
    expect(landing).to_contain_text(kind)
    expect(landing).to_contain_text("Paid social")
    open_a_print(page)
    live.shows(HitName.PRODUCT_VIEWED)
    put_it_into_the_cart(page)
    live.shows(HitName.PRODUCT_ADDED_TO_CART)
    live.shows(HitName.CART_VIEWED)
    sign_in(page)
    checkout = live.shows(HitName.CHECKOUT_STARTED).get_by_role("cell").last.inner_text()
    give_an_address(page)
    live.shows(HitName.CHECKOUT_CONTACT_INFO_SUBMITTED)
    live.shows(HitName.CHECKOUT_ADDRESS_INFO_SUBMITTED)
    page.get_by_role("button", name="Continue to payment").click()
    live.shows(HitName.CHECKOUT_SHIPPING_INFO_SUBMITTED)
    pay(page, "2")  # is declined
    expect(page.get_by_role("alert")).to_be_visible()
    live.shows(HitName.PAYMENT_INFO_SUBMITTED)
    live.shows(HitName.CHECKOUT_COMPLETED, times=0)
    pay(page, "1")
    expect(live.shows(HitName.CHECKOUT_COMPLETED)).to_contain_text(checkout)
    page.reload()
    page.wait_for_load_state("networkidle")
    live.shows(HitName.CHECKOUT_COMPLETED)

    typed = json.dumps(sent)
    assert HitName.CHECKOUT_COMPLETED in typed
    assert [each for each in PERSONAL.values() if each in typed] == []


@pytest.mark.parametrize(
    "goes_wrong",
    [lambda route: route.abort(), lambda _route: None],
    ids=["no network", "never an answer"],
)
def test_what_the_desk_missed_comes_with_the_next_page(
    visitor: NewContext, goes_wrong: Callable[[Route], None]
) -> None:
    context = visitor()
    page, live = context.new_page(), LiveView(visitor(), context)
    context.route(f"{DESK}/collect", goes_wrong)
    page.goto(f"{SHOP}/products/eclipse")
    page.get_by_role("button", name="Yes, count me").click()
    page.wait_for_function("JSON.parse(localStorage.crolab_unsent ?? '[]').length === 2")
    live.shows("/products/eclipse", times=0)

    context.unroute(f"{DESK}/collect")
    page.goto(f"{SHOP}/collections/all")
    live.shows("/collections/all", times=2)
    live.shows("/products/eclipse", times=2)


@pytest.mark.parametrize("answer", ["No", None], ids=["says no", "says nothing"])
def test_whoever_does_not_agree_leaves_nothing_behind(
    visitor: NewContext, answer: str | None
) -> None:
    context = visitor()
    sent, page = listen(context), context.new_page()
    arrive(page, answer)
    page.wait_for_load_state("networkidle")
    for step in (open_a_print, put_it_into_the_cart):
        step(page)
        page.wait_for_load_state("networkidle")
    assert sent == []
    assert page.evaluate("Object.keys(localStorage)") == []
    assert "_client_id" not in {cookie["name"] for cookie in context.cookies()}
