"""What the tests say is held against what the new versions do."""

from collections import Counter
from collections.abc import Sequence
from decimal import Decimal

import pytest

from crolab.contracts import Device, Version
from crolab.core.counts import Sales
from crolab.core.outcomes import Look, Outcome, judge
from crolab.plans import Measure, Plan
from crolab.trials_folder import PlannedTrial
from crolab.web.trials import Tried
from lab.shopify.catalogue import BY_HANDLE
from lab.shopify.store import Line
from lab.shoppers import repeats
from lab.shoppers.baskets import Basket
from lab.shoppers.mistakes import Customer, Wish
from lab.shoppers.storefront import Timetable
from lab.shoppers.tested import Comparison, hold_against_truth
from lab.shoppers.truth import Taker
from lab.shoppers.versions import Looker
from tests.core.builders import group, look, plan

pytestmark = pytest.mark.usefixtures("fewer_repeats")
TRIAL = "button-below-price"
SAME = look(group(210), group(212))
BETTER = look(group(210), group(270, carts=980))


@pytest.fixture
def fewer_repeats(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(repeats, "TIMES", 50)


def somebody(device: str, version: Version | None, *, trial: str = TRIAL) -> Taker:
    basket = Basket((Line(BY_HANDLE["eclipse"].variants[0].id, 1),))
    customer = Customer(device, "NL", has_account=False, wish=Wish.for_(basket))
    return Taker(trial, Looker("Direct", customer, basket), version, False, Decimal(0))


CROWD = Counter({somebody("phone", version): 7000 for version in Version})


def hold(
    mondays: Sequence[Look], so_far: Look, takers: Counter[Taker] = CROWD, **changes: object
) -> list[Comparison]:
    trial = PlannedTrial(TRIAL, plan(**changes), pictures={})
    tried = Tried(trial, judge(trial.plan, mondays, so_far), Sales(1000, 500, Decimal(60_000)))
    plans: dict[str, Plan] = {TRIAL: trial.plan}
    return hold_against_truth([tried], takers, Timetable(plans))


def test_a_test_that_is_over_is_held_against_what_is_so() -> None:
    (held,) = hold([SAME, SAME, SAME, BETTER], BETTER)
    assert held.plan == plan()
    assert held.said == {
        Measure.CART: pytest.approx(980 / 800 - 1),
        Measure.ORDER: pytest.approx(270 / 210 - 1),
        Measure.REVENUE: pytest.approx(270 / 210 - 1),
    }
    assert held.really == dict.fromkeys(Measure, pytest.approx(0.25))
    # It is repeated with as many visitors, carts and orders as both halves had together.
    assert held.a_week == 3_500
    assert held.shop[Measure.CART] * 7000 * (1 + 1.25) == pytest.approx(800 + 980)
    assert held.shop[Measure.ORDER] * 7000 * (1 + 1.25) == pytest.approx(210 + 270)
    assert held.ends[Outcome.WON] > 25


def test_as_long_as_it_runs_nobody_says_what_it_has_changed() -> None:
    (held,) = hold([SAME], BETTER)
    assert held.said == {}
    assert held.really[Measure.ORDER] == pytest.approx(0.25)


def test_only_those_are_asked_for_whom_the_versions_differ() -> None:
    at_computers = Counter({somebody("computer", version): 7000 for version in Version})
    (held,) = hold([BETTER] * 4, BETTER, at_computers + CROWD, device=Device.PHONE)
    assert held.really[Measure.CART] == pytest.approx(0.25)
    (held,) = hold([BETTER] * 4, BETTER, at_computers + CROWD)
    assert 0 < held.really[Measure.CART] < 0.15
    assert hold([BETTER] * 4, BETTER, at_computers, device=Device.PHONE) == []


def test_where_nobody_has_bought_anything_there_is_nothing_to_hold() -> None:
    nobody = look(group(0, of=0, carts=0), group(0, of=0, carts=0))
    assert hold([], nobody, Counter()) == []
    only_looked = look(group(0, of=90, carts=2), group(0, of=88, carts=3))
    assert hold([], only_looked) == []
    assert hold([BETTER] * 4, BETTER, Counter({somebody("phone", None): 9})) == []
    another = Counter({somebody("phone", Version.CONTROL, trial="picture-to-scale"): 9})
    assert hold([BETTER] * 4, BETTER, another) == []
