"""Single steps of the walk, through small shops that do what the one of `make demo` does not."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Awaitable, Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread

import pytest
from playwright.async_api import StorageState, async_playwright

from crolab.contracts import Device
from crolab.facts import Barrier
from crolab.facts import Page as Place
from walk.arrival import arrive
from walk.pages import find_barriers, read_offers
from walk.shop import Shop, go, shop_at

pytestmark = pytest.mark.browser

type Pages = dict[str, str]

NOBODY: StorageState = {"cookies": [], "origins": []}
AXE = Path("node_modules/axe-core/axe.min.js")


@contextmanager
def shop_of(pages: Pages) -> Iterator[str]:
    """One that has these pages and no other."""

    class Answer(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            page = pages.get(self.path, pages.get(self.path.partition("?")[0]))
            if self.path == "/never.jpg":
                Event().wait()
            self.send_response(404 if page is None else 200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write((page or "Not found").encode())

        do_POST = do_GET

        def log_message(self, *_: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Answer) as server:
        Thread(target=server.serve_forever).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()


def walk[Found](pages: Pages, step: Callable[[Shop], Awaitable[Found]]) -> Found:
    async def one_step(url: str) -> Found:
        async with async_playwright() as playwright:
            chromium = os.environ.get("CHROMIUM")
            browser = await playwright.chromium.launch(executable_path=chromium)
            return await step(shop_at(url, playwright, browser))

    # In a thread of its own, because the tests beside it have a Playwright that waits in this one.
    with shop_of(pages) as url, ThreadPoolExecutor() as pool:
        return pool.submit(asyncio.run, one_step(url)).result()


LIST = {"/collections/all": '<a href="/products/low-tide">Low Tide</a>'}
SOLD = {
    "/products/low-tide.js": """{"id": 8101, "title": "Low Tide", "images": [],
        "variants": [{"id": 1, "available": true}]}"""
}
TO_BUY = '<form action="/cart/add"><input name="id" value="{}"><button>Add to cart</button></form>'


@pytest.mark.parametrize(
    ("pages", "missed"),
    [
        ({}, "/collections/all answers with 404"),
        ({"/collections/all": "<p>We open soon</p>"}, "/collections/all lists no product"),
        (LIST, "/products/low-tide.js answers with 404"),
        (
            LIST | {"/products/low-tide.js": "{}"},
            "/products/low-tide.js does not answer as Shopify does",
        ),
        (
            LIST | SOLD | {"/products/low-tide": "<p>Ask us for it</p>"},
            "/products/low-tide has no form to buy it",
        ),
        (
            LIST | SOLD | {"/products/low-tide": TO_BUY.format(2)},
            "/products/low-tide has chosen no variant that it sells",
        ),
    ],
)
def test_a_product_that_cannot_be_read_is_named(pages: Pages, missed: str) -> None:
    with pytest.raises(LookupError, match=rf"^http://127\.0\.0\.1:\d+{missed}$"):
        walk(pages, lambda shop: read_offers(shop, NOBODY))


def test_what_keeps_people_out_is_found() -> None:
    axe = AXE.read_text()

    async def look(shop: Shop) -> list[Barrier]:
        async with shop.visit() as page:
            await go(page, "./")
            return await find_barriers(page, Place.HOME, Device.PHONE, axe)

    home = '<html lang="en"><title>Prints</title><main><h1>Prints</h1><img src="x"></main>'
    assert [found.rule for found in walk({"/": home}, look)] == ["image-alt"]


HOME = """<div>Cookies? <button>Yes</button><button onclick="{}">No</button></div>
    <script>setTimeout(() => document.body.insertAdjacentHTML('beforeend',
      '<p style="position:fixed;inset:0">News</p>'), 1000)</script><img src="/never.jpg">"""


def test_a_window_is_noticed_while_the_pictures_are_still_on_their_way() -> None:
    first = walk({"/": HOME.format("parentNode.remove()")}, lambda shop: arrive(shop, Device.PHONE))
    assert first.pop_up


def test_whoever_is_asked_about_cookies_again_after_a_no_goes_no_further() -> None:
    with pytest.raises(LookupError, match="asks about cookies again after “No”"):
        walk({"/": HOME.format("")}, lambda shop: arrive(shop, Device.PHONE))
