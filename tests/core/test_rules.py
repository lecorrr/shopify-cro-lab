"""One change to a shop that does everything right breaks one rule and no other."""

from typing import Any

import pytest

from crolab.contracts import Device
from crolab.core.checks import Seen, Verdict
from crolab.core.countries import HABITS
from crolab.core.rules import BY_KEY, RULES
from crolab.facts import Facts, Page
from tests.core.builders import checkout, facts, product


def judged(found: Facts) -> dict[str, Seen]:
    return {rule.key: rule.check(found) for rule in RULES}


def test_a_shop_can_do_everything_right() -> None:
    verdicts = {key: seen.verdict for key, seen in judged(facts()).items()}
    # Several pictures of a product may all show the same.
    assert verdicts.pop("shown-to-scale") is Verdict.UNSEEN
    assert set(verdicts.values()) == {Verdict.HOLDS}


def loading(page: Page = Page.HOME, **changes: Any) -> dict[str, Any]:
    return {"page": page, "largest_after": 0.9, "shift": 0} | changes


def pictures(**changes: Any) -> dict[str, Any]:
    usual = {"page": Page.PRODUCT, "device": Device.PHONE, "megabytes": 0.4}
    return usual | {"sent_width": 600, "shown_width": 600} | changes


def stops(*pages: Page) -> list[dict[str, Any]]:
    """The delivery is first told on the first of these."""
    after = [{"page": page, "amounts": ["29.00", "5.95"]} for page in pages]
    last = {"page": Page.PAYMENT, "amounts": ["29.00", "5.95", "34.95"]}
    return [{"page": Page.CART, "amounts": ["29.00"]}, *after, last]


@pytest.mark.parametrize(
    ("rule", "found", "says"),
    [
        (
            "way-to-products",
            facts(way_to_products={"phone": 1.1, "computer": 0.6}),
            "On a phone it ends after 1.1 screens, on a computer after 0.6.",
        ),
        (
            "price-in-sight",
            facts(price={"phone": 0.6, "computer": 1.1}),
            "On a phone it ends after 0.6 screens, on a computer after 1.1.",
        ),
        (
            "button-in-sight",
            facts(button_to_buy={"phone": 2.3, "computer": 0.6}),
            "On a phone it ends after 2.3 screens, on a computer after 0.6.",
        ),
        (
            "checkout-in-sight",
            facts(button_to_checkout={"phone": 2.1, "computer": 1}),
            "On a phone it ends after 2.1 screens, on a computer after 1.0.",
        ),
        (
            "in-time",
            facts(loading=[loading(), loading(Page.PRODUCT, largest_after=2.6)]),
            "It takes 0.9 seconds on the home page and 2.6 seconds on a product.",
        ),
        (
            "in-time",
            facts(loading=[loading(Page.COLLECTION, largest_after=None), loading()]),
            "It takes more than 20 seconds on the list of products and 0.9 seconds on the home "
            "page.",
        ),
        (
            "fitting-pictures",
            facts(
                pictures=[
                    pictures(sent_width=3000, shown_width=623, megabytes=2),
                    pictures(sent_width=2000, page=Page.HOME, megabytes=24.2),
                ]
            ),
            "One that a phone shows 623 pixels wide is sent 3,000 pixels wide. Those of the home "
            "page weigh 24.2 MB together.",
        ),
        (
            "nothing-moves",
            facts(loading=[loading(shift=0.02), loading(Page.PRODUCT, shift=0.11)]),
            "Most of it moves on a product, by 0.11.",
        ),
        (
            "nothing-opens",
            facts(
                pop_ups=[
                    {"device": Device.PHONE, "after": 11, "covers": 0.2},
                    {"device": Device.PHONE, "after": 8.1, "covers": 0.456},
                ]
            ),
            "After 8.1 seconds a window opens that covers 46% of the screen.",
        ),
        (
            "complete-cards",
            facts(cards={"shown": 12, "with_picture": 11, "with_name": 12, "with_price": 9}),
            "Of 12, 11 have a picture, 12 a name and 9 a price.",
        ),
        (
            "opens-in-stock",
            facts(
                products=[
                    product(),
                    product(title="Ridge Line", opens_in_stock=False),
                    product(title="Eclipse", opens_in_stock=False),
                    product(title="Dune", opens_in_stock=False, variants_in_stock=0),
                ]
            ),
            "Of the 4 on the first page of the list, 2 open on one that is sold out, while others "
            "are in stock: Ridge Line and Eclipse.",
        ),
        (
            "shown-to-scale",
            facts(products=[product(pictures=2), product(pictures=1), product(pictures=0)]),
            "Of the 3 on the first page of the list, 2 have no more than one picture.",
        ),
        (
            "delivery-told-early",
            facts(checkout=checkout(stops=stops(Page.ADDRESS, Page.DELIVERY))),
            "With goods for €29.00 it costs €5.95. The first to say so on the way to pay is the "
            "page for the address.",
        ),
        (
            "delivery-told-early",
            facts(
                checkout=checkout(stops=[{"page": Page.PAYMENT, "amounts": ["34.95", "29.00"]}]),
            ),
            "With goods for €29.00 it costs €5.95. The first to say so on the way to pay is the "
            "page for the payment.",
        ),
        (
            "no-code-asked-for",
            facts(asks_for_a_code=True),
            "The cart has an open field for one.",
        ),
        (
            "no-account-needed",
            facts(checkout=checkout(stops=stops(Page.CART, Page.SIGN_IN, Page.ADDRESS))),
            "Between the cart and the address stands a page to sign in.",
        ),
        (
            "total-told",
            facts(checkout=checkout(total=None)),
            "The page for the payment does not say it.",
        ),
        (
            "usual-ways-to-pay",
            facts(
                checkout=checkout(
                    ways_to_pay={
                        "NL": ["card"],
                        "DE": ["card"],
                        "BE": ["Bancontact"],
                        "IE": ["card"],
                    }
                )
            ),
            "What is missing is iDEAL (Netherlands) and PayPal (Germany). We know of no figures "
            "for Ireland.",
        ),
        (
            "no-as-easy-as-yes",
            facts(cookie_question={"agree": {"says": "Fine", "look": "black"}, "refuse": None}),
            "Beside “Fine” there is no way to say no.",
        ),
        (
            "no-as-easy-as-yes",
            facts(
                cookie_question={
                    "agree": {"says": "Fine", "look": "black"},
                    "refuse": {"says": "No", "look": "grey"},
                }
            ),
            "“No” does not look like “Fine”.",
        ),
        (
            "nobody-kept-out",
            facts(
                barriers=[
                    {
                        "page": page,
                        "device": device,
                        "rule": "image-alt",
                        "says": "Images need text",
                    }
                    for page in (Page.HOME, Page.PRODUCT)
                    for device in Device
                ]
            ),
            "axe-core has found: Images need text, on the home page; Images need text, on a "
            "product.",
        ),
        (
            "says-who-runs-it",
            facts(links=[{"says": "Delivery and Returns", "path": "/pages/delivery"}]),
            "On the home page there is no link for contact, privacy, terms and withdrawing from a "
            "purchase.",
        ),
        (
            "says-who-runs-it",
            facts(
                links=[
                    {"says": "Imprint", "path": "/pages/imprint"},
                    {"says": "Privacy", "path": "/pages/privacy"},
                    {"says": "Conditions", "path": "/pages/conditions"},
                    {"says": "Right of withdrawal", "path": "/pages/right-of-withdrawal"},
                ]
            ),
            "On the home page there is no link for withdrawing from a purchase.",
        ),
    ],
)
def test_one_mistake_breaks_one_rule(rule: str, found: Facts, says: str) -> None:
    broken = [
        (key, seen.what) for key, seen in judged(found).items() if seen.verdict is Verdict.BROKEN
    ]
    assert broken == [(rule, says)]


@pytest.mark.parametrize(
    ("rule", "found", "says"),
    [
        (
            "nothing-moves",
            facts(),
            "Everything stays in its place from the first moment on.",
        ),
        (
            "nothing-moves",
            facts(loading=[loading(shift=0.1)]),
            "Most of it moves on the home page, by 0.1.",
        ),
        (
            "nothing-opens",
            facts(pop_ups=[{"device": Device.COMPUTER, "after": 8, "covers": 0.3}]),
            "Nothing did within 12 seconds.",
        ),
        ("complete-cards", facts(), "All 12 have the three."),
        (
            "opens-in-stock",
            facts(products=[product(), product(opens_in_stock=False, variants_in_stock=0)]),
            "All 2 on the first page of the list do, as long as one is in stock.",
        ),
        (
            "delivery-told-early",
            facts(),
            "With goods for €29.00 it costs €5.95. The first to say so on the way to pay is the "
            "cart.",
        ),
        # The shop has taken something off, so the goods cost less than their price.
        (
            "delivery-told-early",
            facts(checkout=checkout(goods="23.20", total="29.15")),
            "With goods for €23.20 it costs €5.95. The first to say so on the way to pay is the "
            "cart.",
        ),
        ("no-code-asked-for", facts(), "The cart has no open field for one."),
        ("no-account-needed", facts(), "After the cart nobody is asked to sign in."),
        ("total-told", facts(), "The page for the payment says €34.95, with goods for €29.00."),
        ("usual-ways-to-pay", facts(), "Every country has it."),
        ("no-as-easy-as-yes", facts(), "“Yes” and “No” look the same."),
        (
            "nobody-kept-out",
            facts(),
            "axe-core has found nothing, on a phone from the home page to the payment, and on a "
            "computer from the home page to the cart.",
        ),
        ("says-who-runs-it", facts(), "The home page has a link to each of them."),
    ],
)
def test_what_is_right_is_said_with_its_numbers_too(rule: str, found: Facts, says: str) -> None:
    assert BY_KEY[rule].check(found) == Seen(Verdict.HOLDS, says)


@pytest.mark.parametrize(
    ("rule", "found", "says"),
    [
        (
            "shown-to-scale",
            facts(products=[product(), product()]),
            "All 2 on the first page of the list have several pictures. A person has to look at "
            "what they show.",
        ),
        (
            "no-as-easy-as-yes",
            facts(cookie_question=None),
            "Nobody is asked about cookies. A person has to find out whether the shop sets any.",
        ),
        ("nobody-kept-out", facts(barriers=None), "Nobody has looked for them."),
        (
            "usual-ways-to-pay",
            facts(checkout=checkout(ways_to_pay={"IE": ["card"]})),
            "We know of no figures for Ireland.",
        ),
        (
            "delivery-told-early",
            facts(checkout=checkout(goods="34.95")),
            "With goods for €34.95 it costs nothing. What others pay, and where they learn it, "
            "nobody has looked up.",
        ),
        (
            "delivery-told-early",
            facts(checkout=checkout(total=None)),
            "Nobody can say what it costs, because no page has a total for goods of €29.00.",
        ),
        (
            "delivery-told-early",
            facts(checkout=checkout(total="5.95")),
            "Nobody can say what it costs, because no page has a total for goods of €29.00.",
        ),
    ],
)
def test_what_the_walk_cannot_know_is_not_called_right(rule: str, found: Facts, says: str) -> None:
    assert BY_KEY[rule].check(found) == Seen(Verdict.UNSEEN, says)


@pytest.mark.parametrize("lacking", ["with_picture", "with_name", "with_price"])
def test_a_card_can_lack_any_of_the_three(lacking: str) -> None:
    cards = {"shown": 12, "with_picture": 12, "with_name": 12, "with_price": 12, lacking: 11}
    assert judged(facts(cards=cards))["complete-cards"].verdict is Verdict.BROKEN


def test_a_delivery_for_a_few_cents_is_told_too() -> None:
    assert (
        "it costs €0.95"
        in judged(facts(checkout=checkout(total="29.95")))["delivery-told-early"].what
    )


def test_every_rule_names_its_source() -> None:
    assert len(BY_KEY) == len(RULES)
    assert all(source.url.startswith("https://") for rule in RULES for source in rule.sources)
    assert all(rule.sources for rule in RULES)
    # The sentence about the ways to pay is made of these, so nobody has to keep two lists alike.
    assert all(habit.how_many in BY_KEY["usual-ways-to-pay"].because for habit in HABITS.values())
