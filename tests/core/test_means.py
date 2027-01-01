from collections.abc import Callable
from decimal import Decimal
from random import Random

import pytest
from hypothesis import given
from hypothesis import strategies as st

from crolab.core.means import FEWEST_PEOPLE, Change, Mean, change_of, wide_of_the_mark
from crolab.core.rates import Rate
from crolab.core.trials import smallest_seen


def paid(*euros: float, nothing: int = 0) -> Mean:
    amounts = [Decimal(str(each)) for each in euros]
    squares = sum((amount**2 for amount in amounts), Decimal(0))
    return Mean(len(amounts) + nothing, sum(amounts, Decimal(0)), squares)


def test_the_interval_of_one_rate_divided_by_another_is_katzs() -> None:
    # By hand: 1/100 - 1/1000 + 1/200 - 1/800 is 0.01275, and e to 1.96 times its root is 1.2477.
    some, others = Mean.of(Rate(100, 1000)), Mean.of(Rate(200, 800))
    assert wide_of_the_mark(some, others) == pytest.approx(1.2477, abs=1e-4)
    # Whoever knows everybody is never wrong.
    assert wide_of_the_mark(Mean.of(Rate(5, 5)), Mean.of(Rate(9, 9))) == 1


def test_the_spread_by_hand() -> None:
    # 20 and 40 are 30 on average. Their variance is 100, that of the mean half of it, and 50 is
    # a share of 900. With two more who pay nothing the mean is 15, and its variance 275 / 4.
    assert paid(20, 40).spread == pytest.approx(50 / 900)
    assert paid(20, 40, nothing=2).spread == pytest.approx(275 / 4 / 225)
    assert paid(0.1, 0.1, 0.1).spread == 0


def test_nobody_has_no_mean() -> None:
    assert paid().value is None
    assert paid(20, 40).value == 30


def test_a_change_by_hand() -> None:
    change = change_of(Mean.of(Rate(200, 2000)), Mean.of(Rate(250, 2000)))
    # Its logarithm is 0.22314, and 1/200 + 1/250 - 2/2000 is 0.008. The root of that is 0.08944, so
    # the interval is e to 0.22314 - 0.17531 and to 0.22314 + 0.17531.
    assert change
    assert change.value == pytest.approx(0.25)
    assert change.low == pytest.approx(0.0490, abs=1e-4)
    assert change.high == pytest.approx(0.4895, abs=1e-4)
    # e to 2.8016 × 0.08944.
    assert change.seen_from == pytest.approx(0.2848, abs=1e-4)


def test_what_it_says_it_could_see_is_what_the_plan_would_have_said() -> None:
    """One is worked out before the test and the other one after it, by another formula."""
    change = change_of(Mean.of(Rate(480, 15_000)), Mean.of(Rate(480, 15_000)))
    assert change
    planned = smallest_seen(0.032, 15_000) / 0.032 - 1
    assert change.seen_from == pytest.approx(planned, abs=0.01)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (Rate(0, 1000), Rate(30, 1000)),
        (Rate(30, 1000), Rate(0, 1000)),
        (Rate(9, FEWEST_PEOPLE - 1), Rate(20, 1000)),
        (Rate(20, 1000), Rate(9, FEWEST_PEOPLE - 1)),
        (Rate(0, 0), Rate(0, 0)),
    ],
)
def test_where_nobody_can_say_there_is_no_change(old: Rate, new: Rate) -> None:
    assert change_of(Mean.of(old), Mean.of(new)) is None


def test_from_thirty_people_on_there_is_one() -> None:
    assert change_of(Mean.of(Rate(9, FEWEST_PEOPLE)), Mean.of(Rate(9, FEWEST_PEOPLE)))


amounts = st.lists(st.integers(0, 500), min_size=FEWEST_PEOPLE, max_size=60).filter(any)


@given(amounts, amounts)
def test_whoever_swaps_the_two_gets_the_way_back(some: list[int], others: list[int]) -> None:
    there, back = change_of(paid(*some), paid(*others)), change_of(paid(*others), paid(*some))
    assert there
    assert back
    assert (1 + there.value) * (1 + back.value) == pytest.approx(1)
    assert (1 + there.low) * (1 + back.high) == pytest.approx(1)
    assert there.low <= there.value <= there.high
    assert there.seen_from == pytest.approx(back.seen_from)


def spent(buyers_of: Callable[[int, float], float], more: float = 1) -> Mean:
    """Of a hundred visitors three buy, for one of three very different prices."""
    total, squares = 0.0, 0.0
    for price, share in ((25, 0.018), (60, 0.009), (250, 0.003)):
        buyers = buyers_of(7000, share)
        total += buyers * price * more
        squares += buyers * (price * more) ** 2
    return Mean(7000, Decimal(total), Decimal(squares))


def repeat(more: float) -> list[Change]:
    chance = Random(7).binomialvariate
    tests = (change_of(spent(chance), spent(chance, more)) for _ in range(4000))
    return [change for change in tests if change]


def test_the_interval_holds_the_true_change_95_times_out_of_100() -> None:
    held = [change.low <= 0.2 <= change.high for change in repeat(1.2)]
    assert len(held) == 4000
    assert sum(held) / len(held) == pytest.approx(0.95, abs=0.01)


def test_what_it_says_it_sees_it_finds_four_times_out_of_five() -> None:
    usual = spent(lambda visitors, share: visitors * share)
    alike = change_of(usual, usual)
    assert alike
    found = [change.low > 0 for change in repeat(1 + alike.seen_from)]
    assert sum(found) / len(found) == pytest.approx(0.8, abs=0.02)
