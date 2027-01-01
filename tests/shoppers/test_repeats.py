"""What the rules are worth by which a test is judged, when it is played a thousand times."""

from decimal import Decimal
from random import Random

import pytest

from crolab.core.outcomes import Outcome
from crolab.core.trials import visits_needed
from crolab.plans import Measure
from lab.shoppers.repeats import TIMES, false_alarms, repeat
from lab.shoppers.versions import Expected
from tests.core.builders import MONDAY, plan

SHOP = Expected(carts=0.12, orders={Decimal(25): 0.02, Decimal(60): 0.01})
# So many a week are enough to see 25% more orders in four tests of five.
A_WEEK = 2 * visits_needed(0.03, 0.0375) // 4


def test_a_test_finds_what_it_was_planned_for_four_times_out_of_five() -> None:
    better = SHOP.more(carts=1.25, orders=1.25)
    ends = repeat(plan(), SHOP, better, A_WEEK, Random(1))
    assert sum(ends.values()) == TIMES
    assert ends[Outcome.WON] == pytest.approx(0.8 * TIMES, abs=50)
    assert ends[Outcome.LOST] == 0


def test_what_does_harm_is_lost_whatever_was_to_decide() -> None:
    # A third fewer orders of twice the size are more money, and still fewer customers.
    fewer = Expected(SHOP.carts * 0.67, {Decimal(50): 0.0134, Decimal(120): 0.0067})
    stopped = plan(decides=Measure.REVENUE, after={"stopped": MONDAY.replace(day=14)})
    ends = repeat(stopped, SHOP, fewer, A_WEEK, Random(1))
    assert ends[Outcome.LOST] > 0.95 * TIMES


def test_whoever_looks_every_day_finds_what_is_not_there() -> None:
    found = false_alarms(plan(), SHOP, A_WEEK, Random(1))
    # Once in twenty times, and a little more often by harm that is none.
    assert found.judged_once == pytest.approx(0.05 * TIMES, abs=21)
    assert found.judged_once <= found.by_our_rules <= found.judged_once + 10
    assert found.looked_at_every_day > 4 * found.by_our_rules
