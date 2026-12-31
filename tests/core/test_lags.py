import pytest

from crolab.core.funnel import Funnel, Step
from crolab.core.lags import Lag, find_lags, likely_lost, orders_lost
from crolab.core.rates import Rate

COMPUTER = Funnel((400, 400, 180, 0, 0, 0, 0, 20))
PHONE = Funnel((400, 500, 90, 0, 0, 0, 0, 10))


def test_only_a_difference_beyond_chance_is_a_lag() -> None:
    slightly_worse = Funnel((40, 41, 19, 0, 0, 0, 0, 0))
    steps = [Step.PRODUCT, Step.CART]
    assert find_lags(PHONE, COMPUTER, steps) == [Lag(Step.CART, Rate(100, 600), Rate(200, 600))]
    assert find_lags(slightly_worse, COMPUTER, steps) == []
    assert find_lags(COMPUTER, PHONE, steps) == []


def test_whoever_is_won_at_a_step_does_afterwards_what_the_others_there_do() -> None:
    (lag,) = find_lags(PHONE, COMPUTER, [Step.CART])
    # 200 of them would have a cart instead of 100, and one of ten carts is ordered.
    assert orders_lost(lag, PHONE, COMPUTER) == 10


def test_as_long_as_nobody_has_ordered_the_others_say_how_many_would() -> None:
    nobody = Funnel((400, 500, 100, 0, 0, 0, 0, 0))
    (lag,) = find_lags(nobody, COMPUTER, [Step.CART])
    assert orders_lost(lag, nobody, COMPUTER) == 20


def test_chance_can_make_the_twenty_orders_a_quarter_more_or_fewer() -> None:
    (lag,) = find_lags(PHONE, COMPUTER, [Step.CART])
    # 1/100 - 1/600 + 1/200 - 1/600 is 0.011667, and e to 1.96 times its root is 1.2358.
    likely = likely_lost(10, lag, PHONE)
    assert likely == pytest.approx((20 / 1.2358 - 10, 20 * 1.2358 - 10), abs=1e-3)


def test_nobody_loses_less_than_nothing() -> None:
    few = Lag(Step.CART, Rate(3, 5), Rate(399, 400))
    ordered = Funnel((0, 2, 0, 0, 0, 0, 0, 3))
    likely = likely_lost(
        orders_lost(few, ordered, Funnel((0, 1, 0, 0, 0, 0, 0, 399))), few, ordered
    )
    assert likely
    assert likely[0] == 0


def test_where_none_went_on_nobody_can_say_how_far_chance_goes() -> None:
    assert likely_lost(5, Lag(Step.CART, Rate(0, 90), Rate(30, 90)), PHONE) is None
