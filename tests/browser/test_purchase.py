"""What leaves the browser of a customer, from the first page to the thank-you page."""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from playwright.sync_api import BrowserContext, Page, Playwright, Request, expect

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


def go_to_the_cart(page: Page, answer: str) -> None:
    page.goto(f"{SHOP}/collections/all?utm_source=instagram&utm_medium=paid_social")
    page.get_by_role("button", name=answer).click()
    page.get_by_role("link", name=re.compile("Eclipse")).first.click()
    page.get_by_role("radio", name="Oak").check()
    page.get_by_role("radio", name="50 × 70 cm").check()
    page.get_by_role("button", name="Add to cart").click()
    page.wait_for_url("**/cart")


def check_out(page: Page) -> None:
    page.get_by_role("button", name="Check out").click()
    page.get_by_label("E-mail address").fill(PERSONAL["E-mail address"])
    page.get_by_role("button", name="Continue").click()
    page.get_by_label("Six-digit code").fill(page.locator(".note strong").inner_text())
    page.get_by_role("button", name="Continue").click()
    page.get_by_label("Country").select_option("NL")
    for label in list(PERSONAL)[1:]:
        page.get_by_label(label).fill(PERSONAL[label])
    page.get_by_role("button", name="Continue to shipping").click()
    page.get_by_role("button", name="Continue to payment").click()


def pay(page: Page, card: str) -> None:
    page.get_by_label("Card number").fill(card)
    page.get_by_label("Name on card").fill("M Jansen")
    page.get_by_label(re.compile("Expiration")).fill("12 / 29")
    page.get_by_label("Security code").fill("123")
    page.get_by_role("button", name=re.compile("Pay")).click()


@pytest.mark.parametrize("device", ["iPhone 13", "Desktop Chrome"])
def test_a_purchase_is_seen_from_the_first_page_to_the_last(
    visitor: NewContext, playwright: Playwright, device: str
) -> None:
    context = visitor(**playwright.devices[device])
    sent, page = listen(context), context.new_page()
    go_to_the_cart(page, "Yes, count me")
    check_out(page)
    pay(page, "2")  # is declined
    expect(page.get_by_role("alert")).to_be_visible()
    pay(page, "1")
    page.wait_for_url("**/thank-you")
    page.wait_for_load_state("networkidle")

    assert {hit["name"] for hit in sent} == {name.value for name in HitName}
    typed = json.dumps(sent)
    assert [each for each in PERSONAL.values() if each in typed] == []

    page.goto(f"{DESK}/live")
    of_this_visitor = page.get_by_role("row").filter(has_text=sent[0]["visitor"][:8])
    bought = of_this_visitor.filter(has_text=HitName.CHECKOUT_COMPLETED)
    expect(bought).to_have_count(1)
    expect(bought).to_contain_text("phone" if device == "iPhone 13" else "computer")
    landing = of_this_visitor.filter(has_text=HitName.COLLECTION_VIEWED).first
    expect(landing).to_contain_text("Paid social")


def test_whoever_says_no_leaves_nothing_behind(visitor: NewContext) -> None:
    context = visitor()
    sent, page = listen(context), context.new_page()
    go_to_the_cart(page, "No")
    page.wait_for_load_state("networkidle")
    assert sent == []
