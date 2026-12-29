"""Orders from the stand-in into the database, also by runs that stop half-way."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta
from decimal import Decimal

import httpx2
import pytest
from psycopg import Connection

from crolab.contracts import Order
from crolab.db.orders import OrdersRead, find_orders_read
from crolab.refresh import refresh
from crolab.shopify.admin import AdminApi
from lab.shopify.store import Store
from tests.killed import Killed, killed_after
from tests.shopify.orders import MONDAY, client, new_order

pytestmark = pytest.mark.integration


class Dying(AdminApi):
    """Reads some pages, and then the power goes."""

    def __init__(self, shop: httpx2.Client, pages: int) -> None:
        super().__init__(shop)
        self._pages = pages

    def orders_changed_since(self, moment: datetime) -> Iterator[list[Order]]:
        return killed_after(super().orders_changed_since(moment), self._pages)


@pytest.mark.parametrize("pages", [1, 2, 3])
def test_a_run_that_was_killed_goes_on_where_it_stopped(
    store: Store, connection: Connection, pages: int
) -> None:
    store.add_orders([new_order(n) for n in range(250)])
    with pytest.raises(Killed):
        refresh(Dying(client(store), pages), connection, MONDAY)
    refresh(AdminApi(client(store)), connection, MONDAY)
    count, total = connection.execute("SELECT count(*), sum(subtotal) FROM orders").fetchone() or ()
    assert (count, total) == (250, Decimal("14975.00"))
    assert find_orders_read(connection) == OrdersRead(MONDAY, MONDAY + timedelta(minutes=249))


def test_a_baseline_that_begins_earlier_reads_the_earlier_orders_too(
    store: Store, connection: Connection
) -> None:
    store.add_orders([new_order(n) for n in range(250)])
    refresh(AdminApi(client(store)), connection, MONDAY + timedelta(minutes=200))
    with pytest.raises(Killed):
        refresh(Dying(client(store), pages=1), connection, MONDAY)
    refresh(AdminApi(client(store)), connection, MONDAY)
    assert connection.execute("SELECT count(*) FROM orders").fetchone() == (250,)
