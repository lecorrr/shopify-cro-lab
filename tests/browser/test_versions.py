"""The new version of each A/B test, looked at as a draft."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import FloatRect, Locator, Playwright, expect

from crolab.contracts import HitName
from crolab.trials_folder import read_plans
from lab.shopify.catalogue import SIZES
from tests.browser.conftest import SHOP, NewContext
from tests.browser.live import LiveView

pytestmark = pytest.mark.browser

PRINT = f"{SHOP}/products/eclipse"
LOW_BUTTON, ROOM = "?preview_theme_id=150000000101", "?preview_theme_id=150000000103"
# Of the drawn room, in centimetres.
ROOM_WIDTH = 280


def box_of(what: Locator) -> FloatRect:
    box = what.bounding_box()
    assert box is not None
    return box


def test_the_desk_hears_from_the_theme_which_version_somebody_has_seen(
    visitor: NewContext,
) -> None:
    context = visitor()
    page, live = context.new_page(), LiveView(visitor(), context)
    page.goto(PRINT + ROOM)
    page.get_by_role("button", name="Yes, count me").click()
    expect(live.shows(HitName.TRIAL_SEEN)).to_contain_text("picture-to-scale, treatment")
    page.goto(PRINT)
    live.shows(HitName.PRODUCT_VIEWED, times=2)
    live.shows(HitName.TRIAL_SEEN)


@pytest.mark.parametrize(("version", "is_below"), [("", True), (LOW_BUTTON, False)])
def test_on_a_phone_the_button_moves_above_the_text(
    visitor: NewContext, playwright: Playwright, version: str, is_below: bool
) -> None:
    page = visitor(**playwright.devices["iPhone 13"]).new_page()
    page.goto(PRINT + version)
    button, text = page.get_by_role("button", name="Add to cart"), page.locator(".product__text")
    assert (box_of(button)["y"] > box_of(text)["y"]) is is_below


@pytest.mark.parametrize("device", ["iPhone 13", "Desktop Chrome"])
@pytest.mark.parametrize("trial", read_plans(Path("trials")))
def test_every_size_of_a_new_version_can_be_put_into_the_cart(
    visitor: NewContext, playwright: Playwright, trial: str, device: str
) -> None:
    draft = read_plans(Path("trials"))[trial].draft.theme
    page = visitor(**playwright.devices[device]).new_page()
    broken: list[str] = []
    page.on("pageerror", lambda error: broken.append(str(error)))
    for size, _, _ in SIZES:
        page.goto(f"{PRINT}?preview_theme_id={draft}")
        page.get_by_role("radio", name=size).check()
        page.get_by_role("button", name="Add to cart").click()
        page.wait_for_url("**/cart")
        expect(page.get_by_role("main")).to_contain_text(size)
    assert not broken


def test_the_room_shows_every_size_to_scale(visitor: NewContext) -> None:
    page = visitor().new_page()
    page.goto(PRINT + ROOM)
    wall = page.locator(".room__wall")
    centimetre = box_of(wall)["width"] / ROOM_WIDTH
    for width, height in ((30, 40), (70, 100), (50, 70)):
        page.get_by_role("radio", name=f"{width} × {height} cm").check()
        hung = box_of(wall.locator(".hung"))
        size = (hung["width"] / centimetre, hung["height"] / centimetre)
        # A centimetre is about one pixel here.
        assert size == pytest.approx((width, height), abs=1)
