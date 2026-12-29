import pytest
from hypothesis import given
from hypothesis import strategies as st

from crolab.core.mix import explain
from crolab.core.rates import Rate

rates = st.integers(0, 5000).flatmap(
    lambda whole: st.builds(Rate, st.integers(0, whole), st.just(whole))
)
shops = st.dictionaries(st.sampled_from("abcdef"), rates, min_size=1)


def test_a_campaign_pulls_the_rate_down_while_nobody_buys_less() -> None:
    before = {"search": Rate(30, 1000), "social": Rate(10, 1000)}
    after = {"search": Rate(30, 1000), "social": Rate(40, 4000)}
    moved = explain(before, after)
    assert moved is not None
    assert (moved.before, moved.after) == (0.02, 0.014)
    assert moved.mix == pytest.approx(-0.006)
    assert moved.behaviour == pytest.approx(0)


def test_a_broken_page_is_not_blamed_on_the_mix() -> None:
    before = {"search": Rate(30, 1000), "social": Rate(10, 1000)}
    after = {"search": Rate(15, 1000), "social": Rate(5, 1000)}
    moved = explain(before, after)
    assert moved is not None
    assert moved.mix == pytest.approx(0)
    assert moved.behaviour == pytest.approx(-0.01)


@pytest.mark.parametrize("orders", [0, 1])
def test_a_channel_that_was_not_there_before_only_changes_the_mix(orders: int) -> None:
    search, tv = Rate(30, 1000), Rate(orders, 1000)
    moved = explain({"search": search}, {"search": search, "tv": tv})
    assert moved is not None
    assert moved.behaviour == pytest.approx(0)
    assert moved.mix == pytest.approx(moved.after - moved.before)


@given(shops, shops)
def test_nothing_is_left_unexplained(before: dict[str, Rate], after: dict[str, Rate]) -> None:
    moved = explain(before, after)
    if moved is None:
        assert not sum(r.whole for r in before.values()) or not sum(r.whole for r in after.values())
    else:
        assert moved.mix + moved.behaviour == pytest.approx(moved.after - moved.before, abs=1e-12)


def test_without_visits_there_is_nothing_to_explain() -> None:
    assert explain({}, {"search": Rate(1, 10)}) is None
    assert explain({"search": Rate(1, 10)}, {"search": Rate(0, 0)}) is None
