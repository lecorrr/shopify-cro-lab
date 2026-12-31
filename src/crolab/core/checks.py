"""Whether a shop does what a rule demands.

A check reads the facts and nothing else. It answers with a sentence that has the numbers in it, so
that nobody has to take its word for the verdict.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum

from crolab.contracts import Device
from crolab.core.countries import HABITS, country_name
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
# What the home page has a link to, and the words by which one is found.
_WHO_RUNS_IT = {
    "contact": r"contact|imprint|legal notice",
    "privacy": r"privacy",
    "terms": r"terms|conditions",
    "returns": r"return|refund|withdrawal",
    # Not the page about withdrawal, but the way to do it.
    "withdrawing from a purchase": r"\bwithdraw\b",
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


def is_low_on_phones_only(facts: Facts) -> bool:
    """The button to buy, so that computers can show how it would be otherwise."""
    return facts.button_to_buy.computer <= SCREENS_TO_BUY < facts.button_to_buy.phone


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


def delivery_is_told_early(facts: Facts) -> Seen:
    checkout, goods, total = facts.checkout, facts.checkout.goods, facts.checkout.total
    if total is None or total < goods:
        return Seen(
            Verdict.UNSEEN,
            f"Nobody can say what it costs, because no page has a total for goods of €{goods}.",
        )
    if total == goods:
        return Seen(
            Verdict.UNSEEN,
            f"With goods for €{goods} it costs nothing. What others pay, and where they learn it, "
            "nobody has looked up.",
        )
    cost = total - goods
    # A total tells it too, to those who can subtract.
    first = next((stop.page for stop in checkout.stops if cost in stop.amounts), Page.PAYMENT)
    return _judge(
        f"With goods for €{goods} it costs €{cost}. The first to say so on the way to pay is "
        f"{_PAGES[first]}.",
        holds=first in {Page.PRODUCT, Page.CART},
    )


def asks_for_no_code(facts: Facts) -> Seen:
    if facts.asks_for_a_code:
        return Seen(Verdict.BROKEN, "The cart has an open field for one.")
    return Seen(Verdict.HOLDS, "The cart has no open field for one.")


def needs_no_account(facts: Facts) -> Seen:
    if any(stop.page is Page.SIGN_IN for stop in facts.checkout.stops):
        return Seen(Verdict.BROKEN, "Between the cart and the address stands a page to sign in.")
    return Seen(Verdict.HOLDS, "After the cart nobody is asked to sign in.")


def total_is_told(facts: Facts) -> Seen:
    total = facts.checkout.total
    if total is None:
        return Seen(Verdict.BROKEN, "The page for the payment does not say it.")
    return Seen(
        Verdict.HOLDS,
        f"The page for the payment says €{total}, with goods for €{facts.checkout.goods}.",
    )


def pay_as_usual(facts: Facts, *, can: bool) -> list[str]:
    """The countries that have, or do not have, the way to pay that most of their people use."""
    return [
        country
        for country, ways in facts.checkout.ways_to_pay.items()
        if country in HABITS and (HABITS[country].way in ways) is can
    ]


def everybody_can_pay(facts: Facts) -> Seen:
    missing = [
        f"{HABITS[country].way} ({country_name(country)})"
        for country in pay_as_usual(facts, can=False)
    ]
    said = [f"What is missing is {listed(missing)}." if missing else "Every country has it."]
    ways = facts.checkout.ways_to_pay
    unknown = [country_name(each) for each in ways if each not in HABITS]
    if unknown:
        said.append(f"We know of no figures for {listed(unknown)}.")
    if len(unknown) == len(ways):
        return Seen(Verdict.UNSEEN, said[-1])
    return _judge(" ".join(said), holds=not missing)


def no_is_easy(facts: Facts) -> Seen:
    question = facts.cookie_question
    if question is None:
        return Seen(
            Verdict.UNSEEN,
            "Nobody is asked about cookies. A person has to find out whether the shop sets any.",
        )
    yes, no = question.agree, question.refuse
    if no is None:
        return Seen(Verdict.BROKEN, f"Beside “{yes.says}” there is no way to say no.")
    if yes.look == no.look:
        return Seen(Verdict.HOLDS, f"“{yes.says}” and “{no.says}” look the same.")
    return Seen(Verdict.BROKEN, f"“{no.says}” does not look like “{yes.says}”.")


def nobody_is_kept_out(facts: Facts) -> Seen:
    if facts.barriers is None:
        return Seen(Verdict.UNSEEN, "Nobody has looked for them.")
    if not facts.barriers:
        return Seen(
            Verdict.HOLDS,
            "axe-core has found nothing, on a phone from the home page to the payment, and on a "
            "computer from the home page to the cart.",
        )
    found = dict.fromkeys(f"{each.says}, on {_PAGES[each.page]}" for each in facts.barriers)
    return Seen(Verdict.BROKEN, f"axe-core has found: {'; '.join(found)}.")


def says_who_runs_it(facts: Facts) -> Seen:
    links = [f"{link.says} {link.path}".lower() for link in facts.links]
    missing = [
        what
        for what, words in _WHO_RUNS_IT.items()
        if not any(re.search(words, link) for link in links)
    ]
    if not missing:
        return Seen(Verdict.HOLDS, "The home page has a link to each of them.")
    return Seen(Verdict.BROKEN, f"On the home page there is no link for {listed(missing)}.")
