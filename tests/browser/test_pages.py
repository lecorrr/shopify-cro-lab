"""How the pages stand on a small and on a large screen."""

import pytest
from playwright.sync_api import ConsoleMessage, Page, expect

from tests.browser.conftest import DESK, SHOP, NewContext

pytestmark = pytest.mark.browser

PAGES = [
    f"{DESK}/",
    f"{DESK}/live",
    f"{SHOP}/",
    f"{SHOP}/collections/all",
    f"{SHOP}/products/eclipse",
    f"{SHOP}/cart",
]
# What sticks out on the right, except in a box that scrolls by itself.
STICKS_OUT = """() => [...document.querySelectorAll('body *')]
  .filter((e) => !e.closest('.scroll, svg') && getComputedStyle(e).position !== 'absolute')
  .filter((e) => e.getBoundingClientRect().right > document.documentElement.clientWidth + 1)
  .map((e) => `${e.tagName} ${e.className}`)"""


def complaints_of(page: Page) -> list[str]:
    said: list[str] = []

    def note(message: ConsoleMessage) -> None:
        if message.type == "error":
            said.append(message.text)

    page.on("console", note)
    page.on("pageerror", lambda error: said.append(str(error)))
    return said


@pytest.mark.parametrize("width", [320, 390, 768, 1440])
def test_nothing_sticks_out_and_nothing_is_blocked(visitor: NewContext, width: int) -> None:
    page = visitor(viewport={"width": width, "height": 800}).new_page()
    complaints = complaints_of(page)
    found = {}
    for address in PAGES:
        page.goto(address)
        found[address] = page.evaluate(STICKS_OUT)
    assert found == {address: [] for address in PAGES}
    assert complaints == []


def test_a_week_opens_its_counts_for_the_keyboard(visitor: NewContext) -> None:
    page = visitor().new_page()
    page.goto(DESK)
    week = page.get_by_role("listitem").filter(has_text="12 Oct")
    counts = week.locator(".tip")
    expect(counts).to_be_hidden()
    week.focus()
    expect(counts).to_be_visible()
    expect(counts).to_contain_text("17,780 visits")
