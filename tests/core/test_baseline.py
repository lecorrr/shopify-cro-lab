from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from crolab.contracts import Device
from crolab.core.baseline import Lag, find_lags
from crolab.core.channels import Channel
from crolab.core.counts import Sales, funnels_by
from crolab.core.funnel import NOBODY, Funnel, Step
from crolab.core.periods import Period
from crolab.core.rates import Rate
from tests.core.builders import build, orders, visits


def test_visits_and_orders_fall_into_their_weeks_and_halves() -> None:
    baseline = build(
        visits(100, week=1),
        visits(3, Step.ORDER, week=1, revenue=Decimal(150)),
        visits(200, week=2),
        visits(400, week=4),
        days=(orders(4, week=1, seen=3), orders(6, week=4)),
    )
    assert [week.funnel.visits for week in baseline.weeks] == [103, 200, 0, 400]
    assert [week.sales.orders for week in baseline.weeks] == [4, 0, 0, 6]
    assert baseline.first_half.funnel == Funnel((300, 0, 0, 0, 0, 0, 0, 3), Decimal(150))
    assert baseline.second_half.period == Period(date(2026, 9, 21), 2)
    assert baseline.whole.sales == Sales(orders=10, seen_by_pixel=3, subtotal=Decimal(500))
    assert baseline.whole.sales.average_order == Decimal(50)


def test_a_shop_without_a_single_visit_has_a_report_too() -> None:
    baseline = build()
    assert baseline.whole.funnel == NOBODY
    assert baseline.whole.sales.average_order is None
    assert (baseline.movement, baseline.shift) == (None, None)
    assert baseline.opportunities == []


def test_groups_come_with_the_largest_first() -> None:
    counts = [visits(10), visits(30, channel=Channel.EMAIL), visits(5, channel=Channel.DIRECT)]
    by_channel = funnels_by(counts, lambda count: count.channel)
    assert [(name, funnel.visits) for name, funnel in by_channel.items()] == [
        (Channel.EMAIL, 30),
        (Channel.DIRECT, 15),
    ]


def test_a_country_that_nobody_knows_yet_is_not_a_country() -> None:
    baseline = build(visits(90), visits(10, Step.DETAILS, country="NL"))
    assert baseline.countries == {"NL": Funnel((0, 0, 0, 0, 10, 0, 0, 0))}


def test_only_a_difference_beyond_chance_is_a_lag() -> None:
    computer = Funnel((400, 400, 200, 0, 0, 0, 0, 0))
    phone = Funnel((400, 500, 100, 0, 0, 0, 0, 0))
    slightly_worse = Funnel((40, 41, 19, 0, 0, 0, 0, 0))
    steps = [Step.PRODUCT, Step.CART]
    assert find_lags(phone, computer, steps) == [Lag(Step.CART, Rate(100, 600), Rate(200, 600))]
    assert find_lags(slightly_worse, computer, steps) == []
    assert find_lags(computer, phone, steps) == []


def test_phones_are_held_against_computers_and_not_against_tablets() -> None:
    baseline = build(
        visits(900),
        visits(100, Step.ORDER),
        visits(700, device=Device.COMPUTER),
        visits(300, Step.ORDER, device=Device.COMPUTER),
        visits(9000, device=Device.TABLET),
    )
    (found,) = baseline.opportunities
    assert (found.group, found.lag) == (
        Device.PHONE,
        Lag(Step.PRODUCT, Rate(100, 1000), Rate(300, 1000)),
    )
    # Three times the 100 orders from phones are 200 more, to the 400 that there are.
    assert found.more_orders == pytest.approx(0.5)


def test_a_country_is_held_against_all_the_others() -> None:
    baseline = build(
        visits(400, Step.DELIVERY, country="NL"),
        visits(600, Step.ORDER, country="NL"),
        visits(50, Step.DELIVERY, country="DE"),
        visits(450, Step.ORDER, country="DE"),
        visits(60, Step.DELIVERY, country="FR"),
        visits(20, Step.PAYMENT, country="FR"),
        visits(440, Step.ORDER, country="FR"),
    )
    assert [(each.group, each.lag) for each in baseline.opportunities] == [
        ("NL", Lag(Step.PAYMENT, Rate(600, 1000), Rate(910, 1020))),
        ("FR", Lag(Step.ORDER, Rate(440, 460), Rate(1050, 1050))),
    ]
    of_1490_orders = [600 * (910 / 1020 / 0.6 - 1) / 1490, 440 * (460 / 440 - 1) / 1490]
    assert [each.more_orders for each in baseline.opportunities] == pytest.approx(of_1490_orders)


def test_where_nobody_goes_on_is_a_place_to_look_too() -> None:
    """Nobody of them has ordered, so it takes the others to say how many would."""
    baseline = build(
        visits(1000),
        visits(500, device=Device.COMPUTER),
        visits(300, Step.PRODUCT, device=Device.COMPUTER),
        visits(200, Step.ORDER, device=Device.COMPUTER),
    )
    (found,) = baseline.opportunities
    assert (found.group, found.lag) == (
        Device.PHONE,
        Lag(Step.PRODUCT, Rate(0, 1000), Rate(500, 1000)),
    )
    # 500 more who look at a product, and 200 of 500 of them order: as many as there are.
    assert found.more_orders == pytest.approx(1)


def test_without_any_order_nobody_can_say_what_a_place_would_bring() -> None:
    computers = visits(500, Step.PRODUCT, device=Device.COMPUTER)
    assert build(visits(1000), visits(500, device=Device.COMPUTER), computers).opportunities == []


def test_a_handful_of_visits_is_not_a_place_to_look() -> None:
    baseline = build(
        visits(1000, Step.DETAILS, country="NL"),
        visits(9000, Step.ORDER, country="NL"),
        visits(3, Step.DETAILS, country="LU"),
        visits(1, Step.ORDER, country="LU"),
    )
    assert baseline.opportunities == []


def test_the_largest_opportunity_comes_first() -> None:
    baseline = build(
        visits(1000),
        visits(1500, Step.PRODUCT),
        visits(500, Step.ORDER),
        visits(400, device=Device.COMPUTER),
        visits(800, Step.PRODUCT, device=Device.COMPUTER),
        visits(800, Step.ORDER, device=Device.COMPUTER),
    )
    assert [each.lag.step for each in baseline.opportunities] == [Step.CART, Step.PRODUCT]
    of_1300_orders = [500 / 1300, 500 / 1300 * 0.2]
    assert [each.more_orders for each in baseline.opportunities] == pytest.approx(of_1300_orders)


def test_a_campaign_is_named_as_what_moved_the_rate() -> None:
    social: dict[str, Any] = {"channel": Channel.PAID_SOCIAL}
    baseline = build(
        visits(980, week=1),
        visits(20, Step.ORDER, week=1),
        visits(495, week=2, **social),
        visits(5, Step.ORDER, week=2, **social),
        visits(980, week=3),
        visits(20, Step.ORDER, week=3),
        visits(1980, week=4, **social),
        visits(20, Step.ORDER, week=4, **social),
    )
    moved, shift = baseline.movement, baseline.shift
    assert moved is not None
    assert moved.mix == pytest.approx(-1 / 300)
    assert moved.behaviour == pytest.approx(0)
    assert not moved.is_other_behaviour
    assert shift is not None
    assert shift.channel is Channel.PAID_SOCIAL
    assert (shift.before, shift.after) == (Rate(500, 1500), Rate(2000, 3000))
    assert shift.funnel.conversion == Rate(20, 2000)


def test_the_shift_is_what_gained_most_and_not_what_is_largest() -> None:
    baseline = build(
        visits(900, week=1),
        visits(100, week=1, channel=Channel.EMAIL),
        visits(1400, week=3),
        visits(500, week=3, channel=Channel.EMAIL),
        visits(100, week=3, channel=Channel.REFERRAL),
    )
    assert baseline.shift is not None
    assert baseline.shift.channel is Channel.EMAIL
    assert [(channel, funnel.visits) for channel, funnel in baseline.channels.items()] == [
        (Channel.DIRECT, 2300),
        (Channel.EMAIL, 600),
        (Channel.REFERRAL, 100),
    ]


def test_without_visits_in_one_half_there_is_nothing_to_compare() -> None:
    assert build(visits(10, week=1)).shift is None
    assert build(visits(10, week=3)).shift is None
