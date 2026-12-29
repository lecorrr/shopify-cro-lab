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


def test_a_change_of_behaviour_has_to_be_larger_than_chance() -> None:
    before = {"search": Rate(300, 10_000), "social": Rate(100, 10_000)}
    a_little = explain(before, {"search": Rate(280, 10_000), "social": Rate(90, 10_000)})
    a_lot = explain(before, {"search": Rate(200, 10_000), "social": Rate(50, 10_000)})
    much_better = explain(before, {"search": Rate(400, 10_000), "social": Rate(190, 10_000)})
    assert a_little is not None
    assert a_lot is not None
    assert much_better is not None
    # Worked by hand: sqrt(.25 * (.029 * .971 + .0095 * .9905) * 2 / 10,000)
    assert a_little.error == pytest.approx(0.0013706, abs=1e-7)
    found = [each.is_other_behaviour for each in (a_little, a_lot, much_better)]
    assert found == [False, True, True]


@pytest.mark.parametrize("orders", [0, 1])
def test_a_channel_that_was_not_there_before_only_changes_the_mix(orders: int) -> None:
    search, tv = Rate(30, 1000), Rate(orders, 1000)
    moved = explain({"search": search}, {"search": search, "tv": tv})
    assert moved is not None
    assert moved.behaviour == pytest.approx(0)
    assert moved.mix == pytest.approx(moved.after - moved.before)


def test_a_campaign_that_had_hardly_begun_is_not_a_change_of_behaviour() -> None:
    """Of its first 20 visits none has bought. That says nothing about what they usually do."""
    moved = explain(
        {"shop": Rate(800, 40_000), "campaign": Rate(0, 20)},
        {"shop": Rate(860, 40_000), "campaign": Rate(250, 25_000)},
    )
    assert moved is not None
    assert not moved.is_other_behaviour
    # The shop alone went from 2 % to 2.15 %, and is 40 of the 65 thousand visits after that.
    assert moved.behaviour == pytest.approx(0.0015 * 40 / 65, abs=1e-5)


@given(shops, shops)
def test_the_way_back_is_the_same_way(before: dict[str, Rate], after: dict[str, Rate]) -> None:
    there, back = explain(before, after), explain(after, before)
    assert (there is None) == (back is None)
    if there and back:
        assert (back.mix, back.behaviour) == pytest.approx((-there.mix, -there.behaviour))
        assert back.error == pytest.approx(there.error)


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
