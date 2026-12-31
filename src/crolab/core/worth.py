"""What it could bring to mend a mistake.

The shop's own numbers know it where some visits meet the mistake and others do not. What is
compared follows from the rule that is broken, and not from whoever writes the audit. None of it is
a promise: the two kinds of visits may differ in more than what they have met.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal

from crolab.contracts import Device
from crolab.core.checks import is_low_on_phones_only, listed, pay_as_usual, sold_out_at_first
from crolab.core.countries import country_name
from crolab.core.counts import PathCount, funnel_of
from crolab.core.funnel import Funnel, Step
from crolab.core.lags import Lag, find_lags, likely_lost, orders_lost
from crolab.core.rules import BY_KEY, LEFT_FOR_AN_ACCOUNT, ONLY_LOOKED_AROUND, Source
from crolab.facts import Facts

# How sure we are of it, in the steps of RICE. All of it, which is 1, takes a test.
MEDIUM, LOW = 0.8, 0.5


@dataclass(frozen=True, slots=True)
class Evidence:
    facts: Facts
    paths: Sequence[PathCount]
    # Whoever orders for so much pays nothing for the delivery.
    free_delivery_from: Decimal | None = None


@dataclass(frozen=True, slots=True)
class Doubt:
    """Why the truth may be another one, and how sure we are in spite of it."""

    says: str
    confidence: float = MEDIUM
    source: Source | None = None


@dataclass(frozen=True, slots=True)
class Sides:
    """Two kinds of visits. A visit that meets neither yes nor no belongs to none of them."""

    who: str
    others: str
    meets: Callable[[PathCount], bool | None]
    doubt: Doubt


@dataclass(frozen=True, slots=True)
class Gap:
    """Between those who meet a mistake and those who do not, by more than chance."""

    who: str
    others: str
    lag: Lag
    # Those who meet it, and how many more of them would order if there were no gap.
    met: Funnel
    more_orders: float


@dataclass(frozen=True, slots=True)
class Worth:
    # As a share of all orders.
    more_orders: float
    doubt: Doubt
    # Where fewer get to because of the mistake.
    step: Step
    # None if a survey has to say it, because everybody in the shop meets the mistake.
    gap: Gap | None = None
    # The truth lies between these two, 95 times out of 100, if nothing but chance has moved it.
    likely: tuple[float, float] | None = None


_PHONES_ORDER_LESS = Doubt(
    "In other shops, too, visits from computers end with an order more often than those from "
    "phones, about 1.7 times as often. So a part of the gap would stay.",
    LOW,
    Source(
        "Contentsquare, 2026",
        "https://contentsquare.com/guides/digital-experience-benchmark/conversions/",
    ),
)
_NOBODY_TIMED_A_COMPUTER = replace(
    _PHONES_ORDER_LESS,
    says=f"{_PHONES_ORDER_LESS.says} And how long a computer waits, nobody has measured.",
)
_PRODUCTS_DIFFER = Doubt(
    "What these products are like may be a reason as well. And what was in stock we know of the "
    "day of the walk only."
)
_LARGE_BASKETS_ARE_SURER = Doubt("Whoever buys for more may also be surer of buying.")
_COUNTRIES_DIFFER = Doubt(
    "These countries may differ in more than that. And in the others, too, some people miss their "
    "way to pay, which no comparison between countries can show."
)
_ONLY_SAID = Doubt(
    "That is what people said of other shops. In this one everybody meets it, so its own numbers "
    "cannot tell.",
    LOW,
)


def find_worth(rules: Iterable[str], evidence: Evidence) -> Worth | None:
    """By the first of the rules that anybody knows something about."""
    whole = funnel_of(evidence.paths)
    if not whole.reached(Step.ORDER):
        return None
    known = (_find_worth(rule, evidence, whole) for rule in rules)
    return next((worth for worth in known if worth), None)


def _find_worth(rule: str, evidence: Evidence, whole: Funnel) -> Worth | None:
    step = BY_KEY[rule].step
    if rule in _SURVEYED:
        more = _by_survey(whole, _SURVEYED[rule])
        return Worth(more, _ONLY_SAID, step) if more else None
    sides = _SIDES[rule](evidence) if rule in _SIDES else None
    if sides is None:
        return None
    some, others = (
        funnel_of(path for path in evidence.paths if sides.meets(path) is side)
        for side in (True, False)
    )
    for lag in find_lags(some, others, [step]):
        # Where neither of them has ordered yet, nobody can say what it would bring.
        if more := orders_lost(lag, some, others):
            return _as_a_share(more, Gap(sides.who, sides.others, lag, some, more), sides, whole)
    return None


def _as_a_share(more: float, gap: Gap, sides: Sides, whole: Funnel) -> Worth:
    orders = whole.reached(Step.ORDER)
    likely = likely_lost(more, gap.lag, gap.met)
    return Worth(
        more_orders=more / orders,
        doubt=sides.doubt,
        step=gap.lag.step,
        gap=gap,
        likely=(likely[0] / orders, likely[1] / orders) if likely else None,
    )


def _by_survey(whole: Funnel, share: float) -> float:
    """If so many of those who left a cart, and did not only look around, left for this reason.

    They would get into the checkout, and from there on do as the others do.
    """
    in_cart, in_checkout = whole.reached(Step.CART), whole.reached(Step.CHECKOUT)
    left_for_this = (in_cart - whole.reached(Step.ORDER)) * (1 - ONLY_LOOKED_AROUND) * share
    # No more can be won at this step than are lost there.
    return min(left_for_this, in_cart - in_checkout) / in_checkout


def _by_device(_: Evidence, doubt: Doubt = _NOBODY_TIMED_A_COMPUTER) -> Sides:
    side = {Device.PHONE: True, Device.COMPUTER: False}
    return Sides("Phones", "Computers", lambda path: side.get(path.device), doubt)


def _by_button(evidence: Evidence) -> Sides | None:
    if not is_low_on_phones_only(evidence.facts):
        return None
    return _by_device(evidence, _PHONES_ORDER_LESS)


def _by_first_product(evidence: Evidence) -> Sides:
    # What is sold out altogether, or gone since, is an example of neither.
    opens = {
        int(each.id): each.opens_in_stock
        for each in evidence.facts.products
        if each.variants_in_stock
    }

    def meets(path: PathCount) -> bool | None:
        return None if path.first_product not in opens else not opens[path.first_product]

    who = listed(each.title for each in sold_out_at_first(evidence.facts))
    return Sides(who, "All others in stock", meets, _PRODUCTS_DIFFER)


def _by_delivery_cost(evidence: Evidence) -> Sides | None:
    limit = evidence.free_delivery_from
    if limit is None:
        return None

    def meets(path: PathCount) -> bool | None:
        return None if path.goods is None else path.goods < limit

    who, others = f"Goods for less than €{limit:g}", f"€{limit:g} and more, sent free"
    return Sides(who, others, meets, _LARGE_BASKETS_ARE_SURER)


def _by_way_to_pay(evidence: Evidence) -> Sides | None:
    without, having = (pay_as_usual(evidence.facts, can=can) for can in (False, True))
    if not having:
        return None
    side = dict.fromkeys(without, True) | dict.fromkeys(having, False)
    who, others = (listed(map(country_name, each)) for each in (without, having))
    return Sides(who, others, lambda path: side.get(path.country or ""), _COUNTRIES_DIFFER)


_SIDES: Mapping[str, Callable[[Evidence], Sides | None]] = {
    "in-time": _by_device,
    "button-in-sight": _by_button,
    "opens-in-stock": _by_first_product,
    "delivery-told-early": _by_delivery_cost,
    "usual-ways-to-pay": _by_way_to_pay,
}
_SURVEYED = {"no-account-needed": LEFT_FOR_AN_ACCOUNT}
