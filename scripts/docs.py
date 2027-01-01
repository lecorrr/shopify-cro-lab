"""Takes the pictures of the README, and prints the reports as the client gets them."""

from __future__ import annotations

import os
from itertools import product
from pathlib import Path

from playwright.sync_api import Browser, Page, Playwright, sync_playwright

ROOT = Path(__file__).parents[1]
PICTURES = ROOT / "docs" / "pictures"
SHOP = os.environ.get("SHOP_URL", "http://localhost:8940")
DESK = os.environ.get("DESK_URL", "http://localhost:8941")
# Without it Playwright takes the browser that it has downloaded.
CHROMIUM = os.environ.get("CHROMIUM")
# Each with its address on the desk, and with the last thing that its picture shows.
REPORTS = {"baseline": ("/", ".places"), "audit": ("/audit", ".ideas")}


def open_page(browser: Browser, address: str, **device: object) -> Page:
    """Without the question about cookies, which would lie over the picture."""
    context = browser.new_context(**{"device_scale_factor": 2, **device})  # type: ignore[arg-type]
    context.add_cookies([{"name": "_tracking_consent", "value": "no", "url": SHOP}])
    page = context.new_page()
    page.goto(address, wait_until="networkidle")
    return page


def take_pictures(playwright: Playwright, browser: Browser) -> None:
    wide = {"width": 1200, "height": 760}
    for scheme, (name, (path, last)) in product(("light", "dark"), REPORTS.items()):
        page = open_page(browser, DESK + path, viewport=wide, color_scheme=scheme)
        end = page.locator(last).evaluate("(list) => list.getBoundingClientRect().bottom")
        page.screenshot(
            path=PICTURES / f"{name}-{scheme}.png",
            full_page=True,
            clip={"x": 0, "y": 0, "width": wide["width"], "height": end + 32},
        )
    page = open_page(browser, SHOP, viewport=wide)
    page.screenshot(path=PICTURES / "shop.jpg", quality=80)
    phone = {**playwright.devices["iPhone 13"], "device_scale_factor": 2}
    page = open_page(browser, f"{SHOP}/products/eclipse", **phone)
    page.screenshot(path=PICTURES / "phone.jpg", quality=80)


def print_reports(browser: Browser) -> None:
    for name in REPORTS:
        page = open_page(browser, (ROOT / "out" / f"hangwell-{name}.html").as_uri())
        printed = ROOT / "docs" / "client" / f"{name}.pdf"
        # The tags are for those who have it read to them.
        page.pdf(path=printed, format="A4", print_background=True, tagged=True)


def main() -> None:
    PICTURES.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=CHROMIUM)
        take_pictures(playwright, browser)
        print_reports(browser)


if __name__ == "__main__":
    main()
