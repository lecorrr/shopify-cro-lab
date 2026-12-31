from crolab.core.funnel import Funnel, Step
from crolab.core.lags import Lag, find_lags, orders_lost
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
