"""Single steps of the walk, through small shops that do what the one of `make demo` does not."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Awaitable, Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from time import sleep

import pytest
from playwright.async_api import StorageState, async_playwright

from crolab.contracts import Device
from crolab.facts import Barrier, Product
from crolab.facts import Page as Place
from walk.arrival import arrive
from walk.checkout import Buyer, Way, go_to_pay
from walk.pages import Offer, find_barriers, read_offers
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
            if self.path == "/cart":
                # Time enough for a theme to get in the way of the walk.
                sleep(0.3)
            if self.path == "/never.jpg":
                Event().wait()
            self.send_response(404 if page is None else 200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            if self.path == "/cart/add":
                self.send_header("Set-Cookie", "cart=full; Path=/")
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


LOW_TIDE = Offer(
    "products/low-tide",
    Product(id="8101", title="Low Tide", pictures=1, variants_in_stock=1, opens_in_stock=True),
)
FIELDS = ("given-name", "family-name", "address-line1", "postal-code", "address-level2")
# As in Shopify's own theme and checkout: a script puts things into the cart, a drawer that nobody
# has opened has a button to the checkout, too, nobody needs an account, and the number of the card
# is typed into a frame.
A_SHOP = {
    "/products/low-tide": f"""<p>€29.00</p>{TO_BUY.format(1)}
        <script>document.querySelector('form').onsubmit = async (event) => {{
          event.preventDefault();
          await fetch('/somebody-counts-clicks');
          await new Promise((later) => setTimeout(later, 600));
          await fetch('/cart/add', {{ method: 'POST' }});
          setTimeout(() => {{ location = '/cart' }}, 50);
        }};</script>""",
    "/cart/add": "{}",
    "/cart": """<div style="visibility:hidden"><a href="/nowhere">x</a>
          <button name="checkout">Check out</button></div>
        <p>€29.00, today for €23.20</p>
        <script>if (document.cookie.includes('cart=full')) {
          document.write('<a href="/checkout">Check out</a>');
        }</script>""",
    "/cart.js": '{"item_count": 1, "total_price": 2320}',
    "/checkout": f"""<form action="/delivery"><input autocomplete="shipping email" required>
        <select name="to" autocomplete="shipping country">
          <option>NL</option><option>IE</option><option>US</option></select>
        <select name="county" autocomplete="shipping address-level1" hidden>
          <option value="">County</option><option value="D">Dublin</option></select>
        {"".join(f'<input autocomplete="shipping {field}" required>' for field in FIELDS)}
        <button>Continue to shipping</button></form>
        <script>document.querySelector('[name=to]').onchange = ({{ target }}) => {{
          const county = document.querySelector('[name=county]');
          county.hidden = target.value !== 'IE';
          county.required = target.value === 'IE';
        }};</script>""",
    "/delivery": """<p>Standard €5.95</p>
        <form action="/pay"><button>Continue to payment</button></form>
        <div hidden>Our letter <input type="email"></div>""",
    "/pay": """<p>The Ideal Lamp €23.20 Shipping €5.95 Total €29.15 Total savings €5.80</p>
        <p>Credit card</p><iframe title="Field container for: Card number"></iframe>
        <svg width="9" height="9"><title>PayPal</title></svg>""",
}
BUYER = Buyer("audit@example.com", lambda _: asyncio.sleep(0, ""))


def pay(pages: Pages, axe: str | None = None) -> Way:
    return walk(pages, lambda shop: go_to_pay(shop, NOBODY, LOW_TIDE, BUYER, axe))


def test_a_shop_with_the_usual_theme_is_walked_up_to_the_payment() -> None:
    checkout = pay(A_SHOP).checkout
    assert [stop.page for stop in checkout.stops] == [
        *(Place.PRODUCT, Place.CART, Place.ADDRESS, Place.DELIVERY, Place.PAYMENT)
    ]
    assert (checkout.goods, checkout.total) == (Decimal("23.20"), Decimal("29.15"))
    assert checkout.ways_to_pay == {"NL": ("card", "PayPal"), "IE": ("card", "PayPal")}


def test_every_way_to_pay_is_known_by_its_name() -> None:
    more = ("iDEAL", "Bancontact", "PayPal", "Klarna", "EPS", "Apple Pay", "Google Pay", "Shop Pay")
    payment = A_SHOP["/pay"].replace("PayPal", ", ".join(more))
    assert pay(A_SHOP | {"/pay": payment}).checkout.ways_to_pay["NL"] == ("card", *more)


@pytest.mark.parametrize(
    ("changed", "missed"),
    [
        ({"/cart.js": "{}"}, r"/cart\.js does not answer as Shopify does"),
        ({"/cart": "<p>Your cart is empty</p>"}, "/cart has no buttonToCheckout"),
        ({"/checkout": A_SHOP["/pay"]}, "/checkout came without a question for an address"),
        (
            {"/pay": A_SHOP["/pay"].replace("Credit card", "Kreditkarte")},
            r"/pay\? asks for the number of a card in words that we do not know",
        ),
        # It delivers to nobody there, and asks again.
        (
            {"/delivery?to=IE&county=D": A_SHOP["/checkout"]},
            r"/delivery\?to=IE&county=D is as far as somebody from Ireland gets in 10 pages",
        ),
    ],
)
def test_a_checkout_that_is_not_understood_is_named(changed: Pages, missed: str) -> None:
    with pytest.raises(LookupError, match=rf"^http://127\.0\.0\.1:\d+{missed}$"):
        pay(A_SHOP | changed)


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
