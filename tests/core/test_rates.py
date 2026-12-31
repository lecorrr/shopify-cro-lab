from math import comb

import pytest
from hypothesis import given
from hypothesis import strategies as st

from crolab.core.rates import Rate, chance_of_so_few, is_lower, wide_of_the_mark

counts = st.integers(1, 100_000).flatmap(
    lambda whole: st.tuples(st.integers(0, whole), st.just(whole))
)
rates = st.integers(0, 400).flatmap(
    lambda whole: st.builds(Rate, st.integers(0, whole), st.just(whole))
)


def test_nobody_to_ask_is_no_answer_and_not_zero() -> None:
    assert Rate(0, 0).value is None
    assert Rate(0, 0).interval is None


@pytest.mark.parametrize(("part", "whole"), [(3, 2), (-1, 5)])
def test_more_than_all_and_less_than_none_are_refused(part: int, whole: int) -> None:
    with pytest.raises(ValueError, match="is not a share"):
        Rate(part, whole)


def test_the_interval_is_wilsons() -> None:
    # Worked by hand from the formula, for 16 orders of 1,000 visits.
    low, high = Rate(16, 1000).interval or (0.0, 0.0)
    assert low == pytest.approx(0.009872, abs=1e-6)
    assert high == pytest.approx(0.025832, abs=1e-6)


def test_the_interval_of_one_rate_divided_by_another_is_katzs() -> None:
    # By hand: 1/100 - 1/1000 + 1/200 - 1/800 is 0.01275, and e to 1.96 times its root is 1.2477.
    assert wide_of_the_mark(Rate(100, 1000), Rate(200, 800)) == pytest.approx(1.2477, abs=1e-4)
    # Whoever knows everybody is never wrong.
    assert wide_of_the_mark(Rate(5, 5), Rate(9, 9)) == 1


def test_none_of_thirty_does_not_mean_never() -> None:
    low, high = Rate(0, 30).interval or (1.0, 0.0)
    assert low == 0.0
    assert high == pytest.approx(0.1135, abs=1e-4)


@given(counts)
def test_the_interval_holds_the_rate_and_stays_between_none_and_all(count: tuple[int, int]) -> None:
    rate = Rate(*count)
    assert rate.value is not None
    assert rate.interval is not None
    low, high = rate.interval
    assert 0 <= low <= rate.value <= high <= 1


@given(counts)
def test_a_rate_and_the_others_are_everybody(count: tuple[int, int]) -> None:
    rate = Rate(*count)
    assert rate.part + rate.others.part == rate.whole == rate.others.whole


def test_ten_times_the_visits_make_the_interval_narrower() -> None:
    few, many = Rate(16, 1000).interval, Rate(160, 10_000).interval
    assert few is not None
    assert many is not None
    assert many[1] - many[0] < (few[1] - few[0]) / 3


@given(rates, rates)
def test_the_chance_of_so_few_is_fishers(some: Rate, others: Rate) -> None:
    both = some.part + others.part
    ways = sum(
        comb(some.whole, few) * comb(others.whole, both - few) for few in range(some.part + 1)
    )
    exact = ways / comb(some.whole + others.whole, both)
    assert chance_of_so_few(some, others) == pytest.approx(exact, rel=1e-6)


@pytest.mark.parametrize(
    ("some", "others", "expected"),
    [
        # Of many visits, from 3.29 standard errors on. Worked by hand: these are 3.25 and 3.37.
        (Rate(490, 10_000), Rate(594, 10_000), False),
        (Rate(488, 10_000), Rate(596, 10_000), True),
        (Rate(596, 10_000), Rate(488, 10_000), False),
        # By that rule one of four would be too few here as well. It happens once in 270 times.
        (Rate(1, 4), Rate(9_000, 10_000), False),
        (Rate(0, 3), Rate(9_000, 10_000), False),
        (Rate(0, 4), Rate(9_000, 10_000), True),
        (Rate(0, 60), Rate(54, 60), True),
        # So far apart that a computer takes the chance of exactly so many for zero.
        (Rate(9_000, 10_000), Rate(1_000, 10_000), False),
        (Rate(1_000, 10_000), Rate(9_000, 10_000), True),
        (Rate(0, 0), Rate(3, 4), False),
        (Rate(0, 4), Rate(0, 0), False),
    ],
)
def test_lower_means_by_more_than_chance(some: Rate, others: Rate, expected: bool) -> None:
    assert is_lower(some, others) is expected
