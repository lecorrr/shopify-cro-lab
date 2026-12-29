"""Orders from the stand-in into the database, also by runs that stop half-way."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime, timedelta
from decimal import Decimal

import httpx2
import pytest
from psycopg import Connection

from crolab.contracts import Order
from crolab.core.periods import Period
from crolab.db.hits import count_visits, save_hits
from crolab.db.orders import OrdersRead, find_orders_read
from crolab.refresh import refresh
from crolab.shopify.admin import AdminApi, ShopifyError
from lab.shopify.store import Store, stamp
from tests.builders import hit
from tests.killed import Killed, killed_after
from tests.shopify.orders import MONDAY, client, new_order

pytestmark = pytest.mark.integration

FRIDAY = MONDAY + timedelta(days=4)
# What was read on Friday is sure to be complete until then.
HOUR = timedelta(hours=1)
LONG_AGO = MONDAY - timedelta(days=60)


class Dying(AdminApi):
    """Reads some pages, and then the power goes."""

    def __init__(self, shop: httpx2.Client, pages: int) -> None:
        super().__init__(shop)
        self._pages = pages

    def orders_changed_since(self, moment: datetime) -> Iterator[list[Order]]:
        return killed_after(super().orders_changed_since(moment), self._pages)


class Failing(AdminApi):
    """Answers once, and then Shopify is down."""

    def orders_changed_since(self, moment: datetime) -> Iterator[list[Order]]:
        yield next(super().orders_changed_since(moment))
        raise ShopifyError("no answer")


def test_whoever_reads_to_the_end_knows_all_orders_until_then(
    store: Store, connection: Connection
) -> None:
    """Also those of the days on which nobody has ordered anything."""
    store.add_orders([new_order(1)])
    assert refresh(AdminApi(client(store)), connection, MONDAY, FRIDAY, LONG_AGO) == 1
    first = MONDAY + timedelta(minutes=1)
    assert find_orders_read(connection) == OrdersRead(MONDAY, first, complete_until=FRIDAY - HOUR)


def test_an_order_that_shopify_finds_later_than_a_newer_one_is_read_all_the_same(
    store: Store, connection: Connection
) -> None:
    store.add_orders([new_order(100)])
    refresh(AdminApi(client(store)), connection, MONDAY, FRIDAY, LONG_AGO)
    store.add_orders([new_order(41)])
    assert refresh(AdminApi(client(store)), connection, MONDAY, FRIDAY, LONG_AGO) == 2
    last = MONDAY + timedelta(minutes=100)
    assert find_orders_read(connection) == OrdersRead(MONDAY, last, complete_until=FRIDAY - HOUR)


def test_whoever_stops_while_reading_the_last_hour_again_forgets_nothing(
    store: Store, connection: Connection
) -> None:
    changes = [MONDAY + timedelta(seconds=10 * n) for n in range(250)]
    store.add_orders([new_order(n, updated_at=stamp(at)) for n, at in enumerate(changes)])
    refresh(AdminApi(client(store)), connection, MONDAY, FRIDAY, LONG_AGO)
    everything = find_orders_read(connection)
    with pytest.raises(Killed):
        refresh(Dying(client(store), pages=1), connection, MONDAY, FRIDAY, LONG_AGO)
    assert find_orders_read(connection) == everything


@pytest.mark.parametrize("pages", [1, 2, 3])
def test_a_run_that_was_killed_goes_on_where_it_stopped(
    store: Store, connection: Connection, pages: int
) -> None:
    store.add_orders([new_order(n) for n in range(250)])
    with pytest.raises(Killed):
        refresh(Dying(client(store), pages), connection, MONDAY, FRIDAY, LONG_AGO)
    known = find_orders_read(connection)
    assert known is not None
    assert known.complete_until == MONDAY
    refresh(AdminApi(client(store)), connection, MONDAY, FRIDAY, LONG_AGO)
    count, total = connection.execute("SELECT count(*), sum(subtotal) FROM orders").fetchone() or ()
    assert (count, total) == (250, Decimal("14975.00"))
    last = MONDAY + timedelta(minutes=249)
    assert find_orders_read(connection) == OrdersRead(MONDAY, last, complete_until=FRIDAY - HOUR)


def test_without_shopify_the_visits_are_counted_all_the_same(
    store: Store, connection: Connection
) -> None:
    store.add_orders([new_order(n) for n in range(250)])
    save_hits(connection, [hit()])
    with pytest.raises(ShopifyError, match="no answer"):
        refresh(Failing(client(store)), connection, MONDAY, FRIDAY, LONG_AGO)
    assert len(count_visits(connection, Period(date(2026, 9, 7), 1))) == 1
    known = find_orders_read(connection)
    assert known == OrdersRead(MONDAY, MONDAY + timedelta(minutes=99), complete_until=MONDAY)


def test_a_baseline_that_begins_earlier_reads_the_earlier_orders_too(
    store: Store, connection: Connection
) -> None:
    store.add_orders([new_order(n) for n in range(250)])
    refresh(AdminApi(client(store)), connection, MONDAY + timedelta(minutes=200), FRIDAY, LONG_AGO)
    with pytest.raises(Killed):
        refresh(Dying(client(store), pages=1), connection, MONDAY, FRIDAY, LONG_AGO)
    refresh(AdminApi(client(store)), connection, MONDAY, FRIDAY, LONG_AGO)
    assert connection.execute("SELECT count(*) FROM orders").fetchone() == (250,)


def test_an_app_that_comes_too_late_does_not_claim_the_orders_it_is_not_shown(
    store: Store, connection: Connection
) -> None:
    """Shopify leaves them out without a word."""
    wednesday = MONDAY + timedelta(days=2)
    store.add_orders([new_order(n) for n in (1, 5000)])
    refresh(AdminApi(client(store)), connection, MONDAY, FRIDAY, shown_since=wednesday)
    known = find_orders_read(connection)
    assert known is not None
    assert (known.since, known.complete_until) == (wednesday, FRIDAY - HOUR)

    # The next day it is shown a day less, and still knows what it has read.
    refresh(AdminApi(client(store)), connection, MONDAY, FRIDAY, wednesday + timedelta(days=1))
    assert find_orders_read(connection) == known


@pytest.mark.parametrize("days", [59, 61])
def test_a_desk_that_slept_for_too_long_begins_anew(
    store: Store, connection: Connection, days: int
) -> None:
    """After 61 days there is one of which nobody can tell it the orders any more."""
    store.add_orders([new_order(1)])
    refresh(AdminApi(client(store)), connection, MONDAY, FRIDAY, LONG_AGO)
    now = FRIDAY - HOUR + timedelta(days=days)
    shown_since = now - timedelta(days=60)
    refresh(AdminApi(client(store)), connection, MONDAY, now, shown_since)
    known = find_orders_read(connection)
    assert known is not None
    assert known.since == (MONDAY if days < 60 else shown_since)
