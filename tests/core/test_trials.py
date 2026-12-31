from math import ceil

import pytest
from hypothesis import given
from hypothesis import strategies as st

from crolab.core.funnel import Funnel, Step
from crolab.core.rates import Rate
from crolab.core.trials import Trial, plan_trial, smallest_seen, visits_needed

# In four weeks: 40,000 visits, 20,000 with a product, 2,000 with a cart, and 600 orders.
SHOP = Funnel((20_000, 18_000, 1_400, 0, 0, 0, 0, 600))


def test_visits_needed_by_hand() -> None:
    # 2.8² × (0.2 × 0.8 + 0.25 × 0.75) / 0.05² is 1,089.76.
    assert visits_needed(0.2, 0.25) == 1090
    assert visits_needed(0.25, 0.2) == 1090


@given(st.floats(0.001, 0.6), st.integers(200, 10**6))
def test_the_smallest_rise_that_is_seen_needs_just_these_visits(now: float, visits: int) -> None:
    then = smallest_seen(now, visits)
    assert then > now
    assert visits_needed(now, then) == pytest.approx(visits, abs=1)


def test_orders_decide_where_there_are_enough_of_them() -> None:
    # 3% of the products that were opened are ordered. We count on half of 400 more orders.
    trial = plan_trial(SHOP, Step.CART, more_orders=400, weeks=4)
    assert trial == Trial(Step.PRODUCT, Step.ORDER, Rate(600, 20_000), 0.04, 3, is_hoped_for=True)
    assert trial.rise == pytest.approx(1 / 3)
    # 5,292 in each half, and 5,000 visits a week.
    assert (visits_needed(0.03, 0.04), ceil(2 * 5292 / 5000)) == (5292, 3)


def test_a_test_has_two_weeks_even_if_a_day_would_do() -> None:
    trial = plan_trial(SHOP, Step.CART, more_orders=6000, weeks=4)
    assert trial
    assert (trial.counts, trial.weeks) == (Step.ORDER, 2)


def test_after_eight_weeks_the_step_itself_has_to_decide() -> None:
    just_in_time = plan_trial(SHOP, Step.CART, more_orders=200, weeks=4)
    too_late = plan_trial(SHOP, Step.CART, more_orders=190, weeks=4)
    assert just_in_time
    assert too_late
    assert (just_in_time.counts, just_in_time.weeks) == (Step.ORDER, 8)
    assert (too_late.counts, too_late.weeks, too_late.is_hoped_for) == (Step.CART, 4, False)


def test_where_nobody_knows_what_to_expect_it_says_what_four_weeks_can_show() -> None:
    trial = plan_trial(SHOP, Step.CART, more_orders=None, weeks=4)
    assert trial
    assert (trial.begins, trial.counts, trial.now) == (Step.PRODUCT, Step.CART, Rate(2000, 20_000))
    assert trial.then == pytest.approx(smallest_seen(0.1, 10_000))
    assert trial.weeks == 4


def test_the_weeks_that_were_counted_do_not_matter() -> None:
    twice = Funnel(tuple(2 * visits for visits in SHOP.ended_at))
    once, again = plan_trial(SHOP, Step.CART, 400, 4), plan_trial(twice, Step.CART, 800, 8)
    assert once
    assert again
    assert (once.then, once.weeks) == (again.then, again.weeks)


def test_nothing_can_be_tested_where_nobody_goes_on() -> None:
    assert plan_trial(Funnel((100, 50, 0, 0, 0, 0, 0, 0)), Step.CART, None, 4) is None
    assert plan_trial(Funnel((0, 0, 0, 0, 0, 0, 0, 0)), Step.CART, None, 4) is None


def test_what_all_visits_meet_is_told_by_their_orders_for_as_long_as_a_test_may_run() -> None:
    trial = plan_trial(SHOP, Step.VISIT, more_orders=None, weeks=4)
    assert trial
    assert (trial.begins, trial.counts, trial.now) == (Step.VISIT, Step.ORDER, Rate(600, 40_000))
    assert trial.then == pytest.approx(smallest_seen(0.015, 40_000))
    assert (trial.weeks, trial.is_hoped_for) == (8, False)
    known = plan_trial(SHOP, Step.VISIT, more_orders=400, weeks=4)
    assert known
    assert (known.then, known.is_hoped_for) == (0.02, True)


def test_nothing_can_be_tested_where_more_than_everybody_would_have_to_go_on() -> None:
    nearly_all = Funnel((0, 100, 1900, 0, 0, 0, 0, 0))
    assert plan_trial(nearly_all, Step.CART, None, 4)
    a_tenth = Funnel((0, 10, 190, 0, 0, 0, 0, 0))
    assert smallest_seen(0.95, 100) > 1
    assert plan_trial(a_tenth, Step.CART, None, 4) is None


def test_without_orders_the_step_decides() -> None:
    trial = plan_trial(Funnel((100, 500, 500, 0, 0, 0, 0, 0)), Step.CART, 100, 4)
    assert trial
    assert trial.counts is Step.CART
