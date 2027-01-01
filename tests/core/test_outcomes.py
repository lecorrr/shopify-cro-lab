"""When an A/B test is won, lost, undecided or worth nothing."""

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest

from crolab.contracts import Device, Version
from crolab.core.counts import VersionCount
from crolab.core.outcomes import Group, Look, Outcome, Trouble, judge, look_at
from crolab.plans import Measure
from tests.core.builders import MONDAY, group, look, plan

NOTHING = Decimal(0)
OLD, NEW = Version.CONTROL, Version.TREATMENT


SAME = look(group(210), group(212))
BETTER = look(group(210), group(270))
WORSE = look(group(210), group(150))
FEWER_CARTS = look(group(210, carts=900), group(215, carts=700))
FEWER_ORDERS = look(group(210), group(110))
FEWER_OF_BOTH = look(group(210, carts=900), group(110, carts=700))
UNEVEN = look(group(210, of=7200), group(270, of=6700))
NOBODY = look(group(0, of=0, carts=0), group(0, of=0, carts=0))


@pytest.mark.parametrize(
    ("end", "outcome"),
    [(BETTER, Outcome.WON), (WORSE, Outcome.LOST), (SAME, Outcome.UNDECIDED)],
)
def test_after_its_last_day_the_interval_decides(end: Look, outcome: Outcome) -> None:
    result = judge(plan(), [SAME, SAME, SAME, end], end)
    assert (result.outcome, result.trouble) == (outcome, None)


@pytest.mark.parametrize(
    ("decides", "better"),
    [
        ("cart", group(210, carts=1000)),
        ("order", group(270)),
        # As many buy, and each of them buys more.
        ("revenue", group(210, each=90)),
    ],
)
def test_what_decides_was_written_down_before(decides: str, better: Group) -> None:
    end = look(group(210), better)
    result = judge(plan(decides=decides), [end] * 4, end)
    assert (result.outcome, result.measure) == (Outcome.WON, decides)
    other = {"cart": "order", "order": "cart", "revenue": "order"}[decides]
    assert judge(plan(decides=other), [end] * 4, end).outcome is Outcome.UNDECIDED


def test_the_result_keeps_what_it_was_found_in() -> None:
    result = judge(plan(), [SAME, BETTER], WORSE)
    assert (result.mondays, result.so_far) == ((SAME, BETTER), WORSE)


def test_before_its_last_day_nobody_gets_a_result() -> None:
    result = judge(plan(), [BETTER, BETTER, BETTER], BETTER)
    assert (result.outcome, result.trouble) == (Outcome.RUNNING, None)


def test_in_its_first_week_it_is_running_as_soon_as_somebody_comes() -> None:
    assert judge(plan(), [], NOBODY).outcome is Outcome.PLANNED
    assert judge(plan(), [], SAME).outcome is Outcome.RUNNING


@pytest.mark.parametrize(
    ("monday", "measure"),
    [
        (FEWER_CARTS, Measure.CART),
        (FEWER_ORDERS, Measure.ORDER),
        # Fewer orders follow from fewer carts.
        (FEWER_OF_BOTH, Measure.CART),
    ],
)
def test_harm_is_seen_on_a_monday_and_ends_the_test(monday: Look, measure: Measure) -> None:
    assert monday.harm is measure
    running = judge(plan(), [SAME, monday], monday)
    assert (running.outcome, running.trouble) == (Outcome.RUNNING, Trouble.HARM)
    stopped = plan(after={"stopped": MONDAY + timedelta(weeks=2)})
    result = judge(stopped, [SAME, monday], monday)
    assert (result.outcome, result.trouble) == (Outcome.LOST, Trouble.HARM)
    assert result.measure is measure


def test_harm_that_nobody_has_stopped_is_lost_as_well() -> None:
    result = judge(plan(), [FEWER_CARTS, FEWER_ORDERS, SAME, BETTER], BETTER)
    assert (result.outcome, result.trouble) == (Outcome.LOST, Trouble.HARM)
    # What was harmed first.
    assert result.measure is Measure.CART


def test_harm_is_more_than_what_chance_does_now_and_then() -> None:
    assert WORSE.harm is None
    assert SAME.harm is None
    # More of them is no harm.
    assert look(group(110, carts=700), group(210, carts=900)).harm is None


def test_whoever_stops_a_test_without_need_has_learned_nothing() -> None:
    stopped = plan(after={"stopped": MONDAY + timedelta(weeks=2)})
    result = judge(stopped, [SAME, BETTER], BETTER)
    assert (result.outcome, result.trouble) == (Outcome.VOID, Trouble.STOPPED)


def test_halves_that_are_none_make_it_worth_nothing() -> None:
    assert UNEVEN.is_uneven
    assert judge(plan(), [UNEVEN], UNEVEN).outcome is Outcome.RUNNING
    # What harm there may be in them is not believed either.
    result = judge(plan(), [UNEVEN, FEWER_CARTS, SAME, BETTER], BETTER)
    assert (result.outcome, result.trouble) == (Outcome.VOID, Trouble.UNEVEN)
    assert result.measure is Measure.ORDER


@pytest.mark.parametrize(("more", "uneven"), [(388, False), (390, True)])
def test_halves_may_differ_as_much_as_a_coin_does(more: int, uneven: bool) -> None:
    # 3.29 times the root of 14,000 is 389.3.
    half = more // 2
    assert look(group(210, of=7000 - half), group(210, of=7000 + half)).is_uneven is uneven
    assert look(group(210, of=7000 + half), group(210, of=7000 - half)).is_uneven is uneven


def test_a_test_that_nobody_has_seen_is_worth_nothing() -> None:
    result = judge(plan(), [NOBODY] * 4, NOBODY)
    assert (result.outcome, result.trouble) == (Outcome.VOID, Trouble.NOBODY)


def test_where_nobody_bought_before_nobody_can_say_how_many_times_more_it_is() -> None:
    end = look(group(0), group(30))
    assert end.change(Measure.ORDER) is None
    assert judge(plan(), [end] * 4, end).outcome is Outcome.UNDECIDED


def count(version: Version | None, device: Device, visitors: int, **did: Any) -> VersionCount:
    nothing: dict[str, Any] = {"carts": 0, "buyers": 0, "revenue": NOTHING, "squares": NOTHING}
    return VersionCount(device, version, visitors, **(nothing | did))


def test_only_the_devices_count_on_which_the_versions_differ() -> None:
    ten, twenty = (
        {"carts": 9, "buyers": 3, "revenue": Decimal(each), "squares": Decimal(each**2)}
        for each in (10, 20)
    )
    counts = [
        count(OLD, Device.PHONE, 100, **ten),
        count(NEW, Device.PHONE, 110),
        count(None, Device.PHONE, 4),
        count(OLD, Device.COMPUTER, 50, **twenty),
        count(None, Device.COMPUTER, 3),
    ]
    nobody_bought = Group(110, 0, 0, NOTHING, NOTHING)
    assert look_at(counts, Device.PHONE) == Look(
        Group(100, 9, 3, Decimal(10), Decimal(100)), nobody_bought, 4
    )
    assert look_at(counts, None) == Look(
        Group(150, 18, 6, Decimal(30), Decimal(500)), nobody_bought, 7
    )
