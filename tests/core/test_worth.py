"""What is held against what, and what follows from it. The visits are few and round, to be counted
by hand."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from crolab.contracts import Device
from crolab.core.counts import PathCount
from crolab.core.funnel import Step
from crolab.core.rates import Rate
from crolab.core.worth import LOW, MEDIUM, Evidence, Gap, Worth, find_worth
from tests.core.builders import checkout, facts, paths, product


def worth_of(rule: str, *counts: PathCount, limit: int | None = None, **found: Any) -> Worth | None:
    return find_worth(
        [rule], Evidence(facts(**found), counts, None if limit is None else Decimal(limit))
    )


def gap_of(rule: str, *counts: PathCount, limit: int | None = None, **found: Any) -> Gap:
    worth = worth_of(rule, *counts, limit=limit, **found)
    assert worth
    assert worth.gap
    return worth.gap


def test_what_comes_late_on_a_phone_is_held_against_computers() -> None:
    counts = [
        paths(600),
        paths(300, Step.PRODUCT),
        paths(100, Step.ORDER),
        paths(200, device=Device.COMPUTER),
        paths(700, Step.PRODUCT, device=Device.COMPUTER),
        paths(100, Step.ORDER, device=Device.COMPUTER),
        paths(9000, Step.ORDER, device=Device.TABLET),
    ]
    worth = worth_of("in-time", *counts)
    assert worth
    assert worth.gap
    assert (worth.gap.who, worth.gap.others) == ("Phones", "Computers")
    assert (worth.gap.lag.rate, worth.gap.lag.others) == (Rate(400, 1000), Rate(800, 1000))
    # Twice as many of them see a product, so a hundred more order.
    assert worth.gap.more_orders == pytest.approx(100)
    assert worth.more_orders == pytest.approx(100 / 9200)
    assert worth.gap.met.visits == 1000
    assert worth.step is Step.PRODUCT
    # 1/400 - 1/1000 + 1/800 - 1/1000 is 0.00175, and e to 1.96 times its root is 1.0854.
    assert worth.likely == pytest.approx(
        ((200 / 1.0854 - 100) / 9200, (200 * 1.0854 - 100) / 9200), abs=1e-5
    )
    assert "how long a computer waits, nobody has measured" in worth.doubt.says


def test_a_button_is_only_compared_if_a_computer_has_it_in_sight() -> None:
    counts = [
        paths(900, Step.PRODUCT),
        paths(100, Step.ORDER),
        paths(700, Step.PRODUCT, device=Device.COMPUTER),
        paths(300, Step.ORDER, device=Device.COMPUTER),
    ]
    low_on_phones = {"phone": 2.1, "computer": 2}
    low_on_both = {"phone": 2.3, "computer": 2.1}
    in_sight = {"phone": 2, "computer": 2}
    worth = worth_of("button-in-sight", *counts, button_to_buy=low_on_phones)
    assert worth
    assert worth.step is Step.CART
    assert "nobody has measured" not in worth.doubt.says
    assert worth_of("button-in-sight", *counts, button_to_buy=low_on_both) is None
    assert worth_of("button-in-sight", *counts, button_to_buy=in_sight) is None


def test_products_that_open_sold_out_are_held_against_the_others() -> None:
    gap = gap_of(
        "opens-in-stock",
        paths(900, Step.PRODUCT, first_product=8101),
        paths(100, Step.CART, first_product=8101),
        paths(700, Step.PRODUCT, first_product=8103),
        paths(250, Step.CART, first_product=8103),
        paths(50, Step.ORDER, first_product=8103),
        # Nobody can buy the first of these, the second is gone, and some opened none.
        paths(5000, Step.PRODUCT, first_product=8104),
        paths(5000, Step.PRODUCT, first_product=8105),
        paths(5000, Step.CART),
        products=[
            product(opens_in_stock=False),
            product(id="8103", title="Ridge Line"),
            product(id="8104", title="Eclipse", opens_in_stock=False, variants_in_stock=0),
        ],
    )
    assert (gap.who, gap.others) == ("Low Tide", "All others in stock")
    assert (gap.lag.rate, gap.lag.others) == (Rate(100, 1000), Rate(300, 1000))


def test_goods_with_a_paid_delivery_are_held_against_those_sent_free() -> None:
    counts = [
        paths(500, Step.DETAILS, goods=Decimal("98.99")),
        paths(500, Step.ORDER, goods=Decimal("29.95")),
        paths(100, Step.DETAILS, goods=Decimal(99)),
        paths(900, Step.ORDER, goods=Decimal(150)),
        paths(5000, Step.DETAILS),
    ]
    gap = gap_of("delivery-told-early", *counts, limit=99)
    assert (gap.who, gap.others) == ("Goods for less than €99", "€99 and more, sent free")
    assert (gap.lag.rate, gap.lag.others) == (Rate(500, 1000), Rate(900, 1000))
    assert worth_of("delivery-told-early", *counts) is None


def test_countries_without_their_way_to_pay_are_held_against_those_that_have_it() -> None:
    counts = [
        paths(300, Step.DELIVERY, country="NL"),
        paths(200, Step.ORDER, country="NL"),
        paths(300, Step.DELIVERY, country="BE"),
        paths(200, Step.ORDER, country="BE"),
        paths(100, Step.DELIVERY, country="FR"),
        paths(900, Step.ORDER, country="FR"),
        paths(5000, Step.DELIVERY, country="IE"),
        paths(5000, Step.CART),
    ]
    ways = {"NL": ["card"], "BE": ["card", "iDEAL"], "FR": ["card"], "IE": ["card"]}
    worth = worth_of("usual-ways-to-pay", *counts, checkout=checkout_with(ways))
    assert worth
    assert worth.gap
    assert (worth.gap.who, worth.gap.others) == ("Netherlands and Belgium", "France")
    assert (worth.gap.lag.rate, worth.gap.lag.others) == (Rate(400, 1000), Rate(900, 1000))
    assert "miss their way to pay" in worth.doubt.says
    nobody_has_it = {"NL": ["card"], "FR": ["iDEAL"], "IE": ["card"]}
    assert worth_of("usual-ways-to-pay", *counts, checkout=checkout_with(nobody_has_it)) is None


def checkout_with(ways: dict[str, list[str]]) -> dict[str, Any]:
    return checkout(total="29.00", ways_to_pay=ways)


def test_where_everybody_meets_it_a_survey_has_to_say_it() -> None:
    worth = worth_of(
        "no-account-needed",
        paths(1000, Step.CART),
        paths(400, Step.CHECKOUT),
        paths(100, Step.ORDER),
    )
    assert worth
    assert (worth.gap, worth.likely, worth.step) == (None, None, Step.CHECKOUT)
    # 1,400 carts were left, 58% of them not only to look around, and 18% of those for this.
    # 146 more in the checkout, of which one in five orders, are 29 more than the 100 orders.
    assert worth.more_orders == pytest.approx(1400 * 0.58 * 0.18 / 500)


def test_no_more_can_be_won_at_a_step_than_are_lost_there() -> None:
    left_later = (paths(680, Step.CHECKOUT), paths(300, Step.ORDER))
    worth = worth_of("no-account-needed", paths(20, Step.CART), *left_later)
    assert worth
    assert worth.more_orders == pytest.approx(20 / 980)
    assert worth_of("no-account-needed", *left_later) is None


def test_a_difference_within_chance_is_worth_nothing_that_we_know_of() -> None:
    counts = [
        paths(50),
        paths(50, Step.ORDER),
        paths(45, device=Device.COMPUTER),
        paths(55, Step.ORDER, device=Device.COMPUTER),
    ]
    assert worth_of("in-time", *counts) is None


def test_without_an_order_nobody_can_say_anything() -> None:
    assert worth_of("no-account-needed", paths(1000, Step.PAYMENT)) is None
    assert worth_of("no-account-needed") is None


def test_a_gap_between_two_that_never_order_brings_no_orders() -> None:
    counts = [
        paths(900),
        paths(100, Step.PRODUCT),
        paths(100, device=Device.COMPUTER),
        paths(900, Step.PRODUCT, device=Device.COMPUTER),
        paths(50, Step.ORDER, device=Device.TABLET),
    ]
    assert worth_of("in-time", *counts) is None


def test_the_first_rule_that_anybody_knows_something_about_says_it() -> None:
    evidence = Evidence(facts(), [paths(1000, Step.CART), paths(100, Step.ORDER)])
    by_the_third = find_worth(["shown-to-scale", "in-time", "no-account-needed"], evidence)
    assert by_the_third
    assert by_the_third == find_worth(["no-account-needed"], evidence)
    assert find_worth(["shown-to-scale", "in-time"], evidence) is None


def test_we_are_less_sure_of_what_differs_in_every_shop_and_of_what_others_said() -> None:
    phones = [
        paths(900),
        paths(100, Step.ORDER),
        paths(100, device=Device.COMPUTER),
        paths(900, Step.ORDER, device=Device.COMPUTER),
    ]
    prints = [
        paths(900, Step.PRODUCT, first_product=8101),
        paths(900, Step.ORDER, first_product=8102),
    ]
    sure = {
        "in-time": worth_of("in-time", *phones),
        "no-account-needed": worth_of("no-account-needed", *phones, paths(90, Step.CART)),
        "opens-in-stock": worth_of(
            "opens-in-stock", *prints, products=[product(opens_in_stock=False), product(id="8102")]
        ),
    }
    assert {rule: worth and worth.doubt.confidence for rule, worth in sure.items()} == {
        "in-time": LOW,
        "no-account-needed": LOW,
        "opens-in-stock": MEDIUM,
    }
