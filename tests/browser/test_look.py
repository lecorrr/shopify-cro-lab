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


BANNER = """
    <button>Yes, show me prints</button>
    <div aria-label="Cookies" style="position:fixed;bottom:0;width:100%;height:120px">
      <p>May we?</p>{}
    </div>
"""


def said_in(page: Page) -> tuple[str, str | None] | None:
    question = page.evaluate("crolab.cookieQuestion()")
    return question and (question["agree"]["says"], (question["refuse"] or {}).get("says"))


@pytest.mark.parametrize(
    ("yes", "no"),
    [
        ("Accept all", "Only necessary"),
        ("Accept", "Decline"),
        ("Agree and close", "Disagree and close"),
        ("Accept all", "Accept only functional"),
        ("Accept all", "Continue without accepting"),
        ("Got it", "Opt out"),
        ("Allow all", "Strictly required"),
    ],
)
def test_a_question_about_cookies_has_two_answers(show: Any, yes: str, no: str) -> None:
    more = '<a href="/pages/cookies">About necessary cookies</a><button>Allow selection</button>'
    page = show(BANNER.format(f"{more}<button>{no}</button><button>{yes}</button>"))
    assert said_in(page) == (yes, no)
    look = "Object.values(crolab.cookieQuestion()).map(each => each.look)"
    assert len(set(page.evaluate(look))) == 1


def test_the_question_may_float_over_the_page_and_belong_to_its_footer(show: Any) -> None:
    question = BANNER.format("<button>Accept</button><button>Decline</button>")
    assert said_in(show(f"<footer>{question}</footer>")) == ("Accept", "Decline")


def test_the_question_may_stand_in_the_shadow_of_an_element(show: Any) -> None:
    page = show("""<div id="outer"></div><script>
        const inside = (host, html) => {
          host.attachShadow({ mode: 'open' }).innerHTML = html;
          return host.shadowRoot;
        };
        const outer = inside(document.getElementById('outer'), '<div></div>');
        inside(outer.querySelector('div'),
          '<div>Cookies?<button>Accept</button><button>Deny</button></div>');
    </script>""")
    assert said_in(page) == ("Accept", "Deny")


def test_not_everybody_who_says_ok_is_asked_about_cookies(show: Any) -> None:
    page = show("""
        <div>
          <p>Free delivery from €99 <button>OK</button></p>
          <header><button>Yes, show me prints</button></header>
          <main><a href="/blogs/news/bath">Is a print OK in the bathroom?</a></main>
          <footer><button>OK</button> for our letter <a href="/pages/cookies">Cookies</a></footer>
        </div>
    """)
    assert said_in(page) is None


def test_an_answer_may_look_like_less_than_the_other_one(show: Any) -> None:
    grey = '<button>Accept</button><button style="color:grey">Decline</button>'
    question = show(BANNER.format(grey)).evaluate("crolab.cookieQuestion()")
    assert question["agree"]["look"] != question["refuse"]["look"]
    assert said_in(show(BANNER.format("<button>Accept</button>"))) == ("Accept", None)


def test_saying_no_presses_the_button_that_says_it(show: Any) -> None:
    page = show(BANNER.format('<button>OK</button><button onclick="document.title=1">No</button>'))
    page.evaluate("crolab.sayNo()")
    assert page.title() == "1"


OPENS = """
    <div style="position:fixed;top:0;width:100%;height:100px">Free delivery from €99</div>
    <dialog style="width:300px;height:400px;padding:0;border:0">News</dialog>
    <script>setTimeout(() => {}, 300)</script>
"""


def test_a_window_that_opens_by_itself_is_noticed(show: Any) -> None:
    page = show(OPENS.replace("{}", "document.querySelector('dialog').showModal()"))
    opened = page.evaluate("crolab.whatOpens(2)")
    assert 0.3 <= opened["after"] < 1
    assert opened["covers"] == pytest.approx(300 * 400 / (400 * 800))


def test_what_was_there_from_the_start_or_is_small_did_not_open(show: Any) -> None:
    page = show(OPENS)
    assert page.evaluate("crolab.whatOpens(0.6)") is None
    button = "document.body.insertAdjacentHTML('beforeend', '<b style=position:fixed>Help</b>')"
    assert show(OPENS.replace("{}", button)).evaluate("crolab.whatOpens(0.6)") is None


def later(html: str, ms: int) -> str:
    add = f"document.body.insertAdjacentHTML('beforeend', `{html}`)"
    return f"<script>setTimeout(() => {add}, {ms})</script>"


def test_the_question_about_cookies_may_come_late_and_is_no_window(show: Any) -> None:
    dark = '<div style="position:fixed;inset:0;background:#0008"></div>'
    question = BANNER.format("<button>Accept</button><button>Decline</button>")
    page = show(later(dark + question, 200))
    assert page.evaluate("crolab.whatOpens(0.6)") is None
    assert said_in(page) == ("Accept", "Decline")


def test_a_window_may_come_before_the_question_and_from_the_side(show: Any) -> None:
    window = """<style>@keyframes in { from { left: 360px } to { left: 0 } }</style>
        <div style="height:0;overflow:hidden">
          <div style="position:fixed;width:400px;height:400px;animation:in .3s both">News</div>
        </div>"""
    question = BANNER.format("<button>Accept</button><button>Decline</button>")
    page = show(later(window, 200) + later(question, 1500))
    opened = page.evaluate("crolab.whatOpens(4)")
    assert opened["after"] < 1
    assert opened["covers"] == 0.5
    assert said_in(page) == ("Accept", "Decline")


def test_what_a_page_says_stands_in_its_pictures_too(show: Any) -> None:
    page = show(f"""<p>Pay with</p><img alt="iDEAL" src="{RED_DOT}"><i aria-label="PayPal">P</i>
        <svg width="9" height="9"><title>Klarna</title></svg>""")
    assert page.evaluate("crolab.words()").split() == [
        *("Pay", "with", "P", "iDEAL", "Klarna", "PayPal")
    ]


@pytest.mark.parametrize(
    ("size", "shown_width"),
    [
        ("width:2px;height:2px", 4),
        # What its place cuts off was sent as well.
        ("width:10px;height:30px;object-fit:cover", 60),
        ("width:30px;height:10px;object-fit:contain", 20),
        ("width:10px;height:30px", 20),
    ],
)
def test_a_picture_is_measured_as_it_was_sent_and_as_it_is_shown(
    show: Any, size: str, shown_width: int
) -> None:
    page = show(f'<img src="{RED_DOT}" srcset="{RED_DOT} 5w" sizes="2px" style="{size}">')
    assert page.evaluate("crolab.widths([])") == [{"sent_width": 5, "shown_width": shown_width}]


def test_a_drawing_has_no_width_in_pixels(show: Any) -> None:
    drawing = "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='9' height='9'/>"
    page = show(f'<img src="{drawing}"><img src="{RED_DOT}">')
    assert page.evaluate(f"crolab.widths(['{RED_DOT}'])") == []


def test_a_list_that_grows_for_ever_is_not_walked_for_ever(show: Any) -> None:
    page = show("""<p style="height:2000px">Prints</p><script>addEventListener('scroll', () =>
        document.body.insertAdjacentHTML('beforeend', '<p style="height:800px">More</p>'))
        </script>""")
    page.evaluate("crolab.loadAll()")
    assert page.evaluate("scrollY") == 0


def test_the_largest_thing_is_late_as_long_as_its_picture_is_on_its_way(show: Any) -> None:
    page = show("<h1>Prints for quiet walls</h1>")
    page.wait_for_function("crolab.arrival().largest_after")
    arrival = page.evaluate("crolab.arrival()")
    assert 0 < arrival["largest_after"] < 2
    assert arrival["shift"] == 0
    page.route("**/hero.png", lambda _: None)
    hero = '<img src="/hero.png" width="400" height="600">'
    page.evaluate("html => document.body.insertAdjacentHTML('beforeend', html)", hero)
    assert page.evaluate("crolab.arrival()")["largest_after"] is None


def test_what_moves_is_counted_as_browsers_do(show: Any) -> None:
    page = show(
        """
        <p style="height:0" id="top"></p><p style="height:400px;background:gold">Prints</p>
        <script>setTimeout(() => { top.style.height = '200px' }, 200)</script>
    """.replace("top.style", "document.getElementById('top').style")
    )
    page.wait_for_timeout(500)
    # Three quarters of the screen are touched, and it moves by a quarter of it.
    assert page.evaluate("crolab.arrival()")["shift"] == pytest.approx(0.75 * 0.25, abs=0.03)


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
