"""How the pages stand on a small and on a large screen."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import ConsoleMessage, Page, expect

from tests.browser.conftest import DESK, SHOP, NewContext
from walk.pages import WCAG_22_AA

pytestmark = pytest.mark.browser

ROOT = Path(__file__).parents[2]
PAGES = [
    f"{DESK}/",
    f"{DESK}/audit",
    f"{DESK}/tests",
    f"{DESK}/live",
    f"{SHOP}/",
    f"{SHOP}/collections/all",
    f"{SHOP}/products/eclipse",
    f"{SHOP}/cart",
]
# What sticks out on the right, except in a box that scrolls by itself.
STICKS_OUT = """() => [...document.querySelectorAll('body *')]
  .filter((e) => !e.closest('.scroll, .strip, svg') && getComputedStyle(e).position !== 'absolute')
  .filter((e) => e.getBoundingClientRect().right > document.documentElement.clientWidth + 1)
  .map((e) => `${e.tagName} ${e.className}`)"""
FROM_THE_MIDDLE = """() => {
  const middle = (e) => (({ top, height }) => top + height / 2)(e.getBoundingClientRect());
  return [...document.querySelectorAll('.figure :is(.bar, .dot)')]
    // In the list of the audit a mark stands beside the first line of its row.
    .filter((mark) => !mark.closest('.ideas'))
    .map((mark) => Math.abs(middle(mark) - middle(mark.closest('tr'))));
}"""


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


@pytest.mark.parametrize("path", ["/", "/audit", "/tests"])
@pytest.mark.parametrize("text", ["13px", "16px", "24px"])
def test_a_mark_stays_in_the_middle_of_its_row(visitor: NewContext, path: str, text: str) -> None:
    """In print the text is smaller, and some readers make it larger."""
    page = visitor().new_page()
    page.goto(DESK + path)
    page.evaluate("(size) => { document.documentElement.style.fontSize = size }", text)
    assert max(page.evaluate(FROM_THE_MIDDLE)) < 1.5


def test_whoever_pays_for_the_work_reads_one_page(visitor: NewContext) -> None:
    """In print the list of what to do first ends on the page that has the title."""
    # A4, and what its margins leave of it.
    page = visitor(viewport={"width": 794, "height": 1123}).new_page()
    page.goto(f"{DESK}/audit")
    page.emulate_media(media="print")
    page.evaluate("document.querySelector('main').style.width = '680px'")
    ends_at = page.locator(".ideas").evaluate("(list) => list.getBoundingClientRect().bottom")
    assert ends_at <= 1001


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("path", ["/", "/audit", "/tests", "/live"])
def test_the_desk_keeps_the_rule_that_it_holds_a_shop_against(
    visitor: NewContext, path: str, scheme: str
) -> None:
    page = visitor(viewport={"width": 390, "height": 800}, color_scheme=scheme).new_page()
    page.goto(DESK + path)
    page.evaluate("document.querySelectorAll('details').forEach((each) => { each.open = true })")
    page.evaluate((ROOT / "node_modules" / "axe-core" / "axe.min.js").read_text())
    found = page.evaluate("tags => axe.run(document, { runOnly: tags })", WCAG_22_AA)
    # The live hits load themselves anew every three seconds. That is all they are for.
    allowed = {"meta-refresh"} if path == "/live" else set()
    assert {each["id"] for each in found["violations"]} == allowed


def test_a_week_opens_its_counts_for_the_keyboard(visitor: NewContext) -> None:
    page = visitor().new_page()
    page.goto(DESK)
    week = page.get_by_role("listitem").filter(has_text="3 Aug")
    counts = week.locator(".tip")
    expect(counts).to_be_hidden()
    week.focus()
    expect(counts).to_be_visible()
    expect(counts).to_contain_text(re.compile(r"\d+,\d+ visits"))
