import pytest
from hypothesis import given
from hypothesis import strategies as st

from crolab.core.rates import Rate

counts = st.integers(1, 100_000).flatmap(
    lambda whole: st.tuples(st.integers(0, whole), st.just(whole))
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
