"""What a won test brings in a month."""

from decimal import Decimal

import pytest

from crolab.core.counts import Sales
from crolab.core.gains import gain_from
from crolab.plans import Measure
from tests.core.builders import group, look

BETTER = look(group(210), group(270))
# The pixel has seen every second order.
SALES = Sales(orders=1000, seen_by_pixel=500, subtotal=Decimal(60_000))


def test_what_half_of_the_counted_did_more_is_expected_of_everybody_for_a_month() -> None:
    gain = gain_from(BETTER, SALES, weeks=4)
    change = BETTER.change(Measure.ORDER)
    assert gain
    assert change
    # 3% of 14,000 would have ordered without the new version, and as many again were not counted.
    a_month = 0.03 * 14_000 * 2 * 30.4375 / 28
    assert gain.orders == pytest.approx(a_month * 60 / 210)
    assert gain.likely == pytest.approx((a_month * change.low, a_month * change.high))
    assert float(gain.revenue) == pytest.approx(gain.orders * 60)


def test_what_they_pay_is_what_they_paid_without_the_new_version() -> None:
    dearer = gain_from(look(group(210), group(270, each=90)), SALES, weeks=4)
    usual = gain_from(BETTER, SALES, weeks=4)
    assert dearer
    assert usual
    assert dearer.revenue == usual.revenue


def test_nobody_can_say_it_without_orders() -> None:
    assert gain_from(look(group(0), group(30)), SALES, weeks=4) is None
    assert gain_from(BETTER, Sales(0, 0, Decimal(0)), weeks=4) is None
    unseen = Sales(orders=1000, seen_by_pixel=0, subtotal=Decimal(60_000))
    assert gain_from(BETTER, unseen, weeks=4) is None
