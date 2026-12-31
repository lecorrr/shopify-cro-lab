"""What the walk measures inside a page, on small pages that everybody can check with their eyes."""

from __future__ import annotations

from typing import Any

import pytest
from playwright.sync_api import Browser, Page

from walk import LOOK

pytestmark = pytest.mark.browser

SHOP = "http://shop.localhost/"
RED_DOT = (
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAUAAAAFCAYAAACNbyblAAAAHElEQVQI12P4"
    "//8/w38GIAXDIBKE0DHxgljNBAAO9TXL0Y4OHwAAAABJRU5ErkJggg=="
)


@pytest.fixture
def show(browser: Browser) -> Any:
    """Opens a page of a shop that has no other, and nothing leaves this machine for it."""
    context = browser.new_context(viewport={"width": 400, "height": 800}, device_scale_factor=2)
    context.add_init_script(path=LOOK)

    def show(body: str) -> Page:
        page = context.new_page()
        html = f"<!doctype html><meta charset='utf-8'><style>body{{margin:0}}</style>{body}"
        page.route("**/*", lambda route: route.fulfill(status=404))
        page.route(SHOP, lambda route: route.fulfill(content_type="text/html", body=html))
        page.goto(SHOP)
        return page

    yield show
    context.close()


@pytest.mark.parametrize(
    ("text", "amounts"),
    [
        ("€29.00", ["29.00"]),
        ("from 29,00 €", ["29.00"]),
        ("€1,234.50, or 1.234,50 €", ["1234.50"]),
        ("€ 99 and €5.95", ["99.00", "5.95"]),
        ("1&nbsp;234,50 € and 1&#8239;234,60 €", ["1234.50", "1234.60"]),
        ("Barolo 2019<br>€ 39.00", ["39.00"]),
        ("Barolo 2019 €39.00", ["39.00"]),
        ("30 × 40 cm", []),
    ],
)
def test_amounts_are_read_however_they_are_written(
    show: Any, text: str, amounts: list[str]
) -> None:
    assert show(f"<p>{text}</p>").evaluate("crolab.amounts()") == amounts


@pytest.mark.parametrize(
    ("text", "total"),
    [
        ("Subtotal €24.95 Shipping €5.95 Total €30.90 Including €5.36 VAT", "30.90"),
        ("Total Eclipse €24.95 Shipping €5.95 Total €30.90", "30.90"),
        ("Total €105.86 Total savings €14.99", "105.86"),
        ("Order summary €30.90", "30.90"),
        ("Subtotal €24.95 Free shipping from €99.00", None),
    ],
)
def test_the_total_is_what_the_page_calls_so(show: Any, text: str, total: str | None) -> None:
    assert show(f"<p>{text}</p>").evaluate("crolab.total()") == total


def test_where_a_thing_ends_is_counted_in_screens(show: Any) -> None:
    page = show("""
        <nav style="position:absolute;left:-300px;width:300px"><a href="/collections/all">Menu</a>
        </nav>
        <div style="max-height:0;overflow:hidden"><a href="/collections/cats">Folded</a></div>
        <a href="/pages/about">About</a>
        <div style="height:0">
          <a href="/collections/all" style="position:absolute;top:360px;height:40px">Prints</a>
        </div>
        <main>
          <p style="position:absolute;top:780px;height:20px;margin:0">
            <span>€</span><span>29.00</span>
          </p>
          <form action="/cart/add">
            <input name="size">
            <button name="add" style="position:absolute;top:1960px;height:40px">Buy</button>
          </form>
        </main>
        <button name="checkout" style="display:none">Pay</button>
    """)
    things = "['wayToProducts', 'price', 'buttonToBuy'].map(crolab.find)"
    assert page.evaluate(f"{things}.map(crolab.endsAt)") == [0.5, 1, 2.5]
    page.evaluate("scrollTo(0, 900)")
    assert page.evaluate(f"{things}.map(crolab.endsAt)") == [0.5, 1, 2.5]
    assert page.evaluate("crolab.find('buttonToCheckout')") is None


def test_a_card_is_what_belongs_to_one_product_alone(show: Any) -> None:
    page = show(f"""
        <main>
          <ul>
            <li><a href="/products/one"><img src="{RED_DOT}"></a>
                <div><a href="/products/one?variant=2">One</a><p>€29.00</p></div></li>
            <li><a href="/products/two">Two, from €39.00</a></li>
            <li><a href="/products/three"><img src="{RED_DOT}"></a><p>From €49.00 EUR</p></li>
            <li><a href="/products/four"><img src="/gone.png" width="9" height="9"> Four</a></li>
          </ul>
        </main>
        <a href="/products/five">Seen before</a>
    """)
    assert page.evaluate("crolab.handles()") == ["one", "two", "three", "four"]
    assert page.evaluate("crolab.cards()") == {
        "shown": 4,
        "with_picture": 2,
        "with_name": 3,
        "with_price": 3,
    }


def test_links_lead_somewhere_in_the_shop_or_out_of_it(show: Any) -> None:
    page = show("""
        <a href="/pages/contact"> Contact </a><a href="/pages/contact">Contact</a>
        <a href="/cart" aria-label="Cart"><svg width="9" height="9"></svg></a>
        <a href="https://example.org/terms">Terms</a>
        <details><summary>Legal</summary><a href="/policies/privacy">Privacy
          policy</a></details>
    """)
    assert page.evaluate("crolab.links()") == [
        {"says": "Contact", "path": "/pages/contact"},
        {"says": "Cart", "path": "/cart"},
        {"says": "Terms", "path": "https://example.org/terms"},
        {"says": "Privacy policy", "path": "/policies/privacy"},
    ]


def test_what_a_page_says_stands_in_its_pictures_too(show: Any) -> None:
    page = show(f"""<p>Pay with</p><img alt="iDEAL" src="{RED_DOT}"><i aria-label="PayPal">P</i>
        <svg width="9" height="9"><title>Klarna</title></svg>""")
    assert page.evaluate("crolab.words()").split() == [
        *("Pay", "with", "P", "iDEAL", "Klarna", "PayPal")
    ]


def test_a_field_for_a_code_is_found_by_its_name_or_by_what_stands_beside_it(show: Any) -> None:
    asks = "crolab.asksForACode()"
    assert show('<label for="a">Discount code</label><input id="a">').evaluate(asks)
    assert show('<input name="coupon">').evaluate(asks)
    assert not show('<input name="note">').evaluate(asks)
    for fold in (
        "<details><summary>Discount code</summary>",
        '<div style="height:0;overflow:clip">',
    ):
        assert not show(f'{fold}<input name="discount">').evaluate(asks)
