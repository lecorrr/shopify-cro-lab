"""Whether a shop does what a rule demands.

A check reads the facts and nothing else. It answers with a sentence that has the numbers in it, so
that nobody has to take its word for the verdict.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum

from crolab.contracts import Device
from crolab.facts import PATIENCE, WATCHED_FOR, Ends, Facts, Page, Pictures, Product

FAST_ENOUGH = 2.5
STILL_ENOUGH = 0.1
TIMES_TOO_WIDE = 2
SCREENS_TO_BUY = 2

_PAGES = {
    Page.HOME: "the home page",
    Page.COLLECTION: "the list of products",
    Page.PRODUCT: "a product",
    Page.CART: "the cart",
    Page.SIGN_IN: "the page to sign in",
    Page.ADDRESS: "the page for the address",
    Page.DELIVERY: "the page for the delivery",
    Page.PAYMENT: "the page for the payment",
}


class Verdict(StrEnum):
    HOLDS = "holds"
    BROKEN = "broken"
    # A person has to look, or somebody who is allowed to.
    UNSEEN = "unseen"


@dataclass(frozen=True, slots=True)
class Seen:
    verdict: Verdict
    what: str


type Check = Callable[[Facts], Seen]


def _judge(what: str, *, holds: bool) -> Seen:
    return Seen(Verdict.HOLDS if holds else Verdict.BROKEN, what)


def listed(words: Iterable[str]) -> str:
    *others, last = words
    return f"{', '.join(others)} and {last}" if others else last


def _ends_within(screens: float, ends: Ends) -> Seen:
    return _judge(
        f"On a phone it ends after {ends.phone:.1f} screens, on a computer after "
        f"{ends.computer:.1f}.",
        holds=max(ends.phone, ends.computer) <= screens,
    )


def way_is_in_sight(facts: Facts) -> Seen:
    return _ends_within(1, facts.way_to_products)


def price_is_in_sight(facts: Facts) -> Seen:
    return _ends_within(1, facts.price)


def button_is_in_sight(facts: Facts) -> Seen:
    return _ends_within(SCREENS_TO_BUY, facts.button_to_buy)


def checkout_is_in_sight(facts: Facts) -> Seen:
    return _ends_within(2, facts.button_to_checkout)


def comes_in_time(facts: Facts) -> Seen:
    seconds = [
        f"{f'more than {PATIENCE}' if each.largest_after is None else f'{each.largest_after:.1f}'}"
        f" seconds on {_PAGES[each.page]}"
        for each in facts.loading
    ]
    in_time = [
        each
        for each in facts.loading
        if each.largest_after is not None and each.largest_after <= FAST_ENOUGH
    ]
    return _judge(f"It takes {listed(seconds)}.", holds=len(in_time) == len(facts.loading))


def _times_too_wide(pictures: Pictures) -> float:
    return pictures.sent_width / pictures.shown_width


def pictures_fit(facts: Facts) -> Seen:
    worst = max(facts.pictures, key=_times_too_wide)
    heaviest = max(facts.pictures, key=lambda each: each.megabytes)
    return _judge(
        f"One that a {worst.device} shows {worst.shown_width:,} pixels wide is sent "
        f"{worst.sent_width:,} pixels wide. Those of {_PAGES[heaviest.page]} weigh "
        f"{heaviest.megabytes:g} MB together.",
        holds=_times_too_wide(worst) <= TIMES_TOO_WIDE,
    )


def nothing_moves(facts: Facts) -> Seen:
    worst = max(facts.loading, key=lambda each: each.shift)
    if not worst.shift:
        return Seen(Verdict.HOLDS, "Everything stays in its place from the first moment on.")
    return _judge(
        f"Most of it moves on {_PAGES[worst.page]}, by {worst.shift:g}.",
        holds=worst.shift <= STILL_ENOUGH,
    )


def nothing_opens(facts: Facts) -> Seen:
    on_phones = [each for each in facts.pop_ups if each.device is Device.PHONE]
    if not on_phones:
        return Seen(Verdict.HOLDS, f"Nothing did within {WATCHED_FOR} seconds.")
    first = min(on_phones, key=lambda each: each.after)
    return Seen(
        Verdict.BROKEN,
        f"After {first.after:g} seconds a window opens that covers {first.covers:.0%} of the "
        "screen.",
    )


def cards_are_complete(facts: Facts) -> Seen:
    cards = facts.cards
    if cards.shown == min(cards.with_picture, cards.with_name, cards.with_price):
        return Seen(Verdict.HOLDS, f"All {cards.shown} have the three.")
    return Seen(
        Verdict.BROKEN,
        f"Of {cards.shown}, {cards.with_picture} have a picture, {cards.with_name} a name and "
        f"{cards.with_price} a price.",
    )


def sold_out_at_first(facts: Facts) -> list[Product]:
    """Those that greet a visitor with “Sold out”, although another variant is in stock."""
    return [each for each in facts.products if each.variants_in_stock and not each.opens_in_stock]


def opens_in_stock(facts: Facts) -> Seen:
    closed, all_listed = sold_out_at_first(facts), len(facts.products)
    if not closed:
        return Seen(
            Verdict.HOLDS,
            f"All {all_listed} on the first page of the list do, as long as one is in stock.",
        )
    return Seen(
        Verdict.BROKEN,
        f"Of the {all_listed} on the first page of the list, {len(closed)} open on one that is "
        f"sold out, while others are in stock: {listed(each.title for each in closed)}.",
    )


def shown_to_scale(facts: Facts) -> Seen:
    alone = sum(each.pictures < 2 for each in facts.products)
    if alone:
        return Seen(
            Verdict.BROKEN,
            f"Of the {len(facts.products)} on the first page of the list, {alone} have no more "
            "than one picture.",
        )
    return Seen(
        Verdict.UNSEEN,
        f"All {len(facts.products)} on the first page of the list have several pictures. A person "
        "has to look at what they show.",
    )


def asks_for_no_code(facts: Facts) -> Seen:
    if facts.asks_for_a_code:
        return Seen(Verdict.BROKEN, "The cart has an open field for one.")
    return Seen(Verdict.HOLDS, "The cart has no open field for one.")
