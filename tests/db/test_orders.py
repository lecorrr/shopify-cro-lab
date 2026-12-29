from datetime import date, timedelta
from decimal import Decimal

import pytest
from psycopg import Connection

from crolab.contracts import HitName
from crolab.core.counts import DayOfOrders
from crolab.core.periods import Period
from crolab.db.hits import save_hits
from crolab.db.orders import count_orders, newest_update, save_orders
from tests.builders import CHECKOUT, NOON, hit, order

pytestmark = pytest.mark.integration

WEEK = Period(date(2026, 9, 7), 1)
LATER = NOON + timedelta(hours=1)


def test_a_newer_state_replaces_an_older_one_and_never_the_other_way(
    connection: Connection,
) -> None:
    newer = order(updated_at=LATER, subtotal=Decimal("40.00"))
    save_orders(connection, [order(), newer])
    save_orders(connection, [order()])
    (day,) = count_orders(connection, WEEK)
    assert (day.orders, day.subtotal) == (1, Decimal("40.00"))
    assert newest_update(connection) == LATER


def test_before_the_first_order_there_is_no_newest(connection: Connection) -> None:
    assert newest_update(connection) is None


def test_money_is_counted_for_every_real_order(connection: Connection) -> None:
    save_orders(
        connection,
        [
            order(),
            order(order_id=5002, checkout="checkout-0002"),
            order(order_id=5003, checkout=None),
            order(order_id=5004, checkout="checkout-0004", is_test=True),
            order(order_id=5005, checkout="checkout-0005", cancelled_at=NOON),
            order(order_id=5006, checkout="checkout-0006", created_at=WEEK.end),
        ],
    )
    # The pixel has seen the first order, twice. The visitor of the second one refused tracking.
    completed = HitName.CHECKOUT_COMPLETED
    save_hits(connection, [hit(completed, checkout=CHECKOUT), hit(completed, checkout=CHECKOUT)])
    assert count_orders(connection, WEEK) == [
        DayOfOrders(
            day=NOON.date(),
            orders=3,
            seen_by_pixel=1,
            subtotal=Decimal("179.70"),
            delivery=Decimal("17.85"),
        )
    ]
