"""Orders into the database, and sums of money out of it."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from operator import attrgetter

from psycopg import Connection
from psycopg.rows import class_row

from crolab.contracts import Order
from crolab.core.counts import DayOfOrders
from crolab.core.periods import Period

_UPSERT = """
    INSERT INTO orders (
        order_id, name, created_at, updated_at, cancelled_at, is_test, checkout_token,
        subtotal, delivery, currency
    ) VALUES (
        %(order_id)s, %(name)s, %(created_at)s, %(updated_at)s, %(cancelled_at)s, %(is_test)s,
        %(checkout)s, %(subtotal)s, %(delivery)s, %(currency)s
    )
    ON CONFLICT (order_id) DO UPDATE SET
        name = excluded.name,
        updated_at = excluded.updated_at,
        cancelled_at = excluded.cancelled_at,
        is_test = excluded.is_test,
        checkout_token = excluded.checkout_token,
        subtotal = excluded.subtotal,
        delivery = excluded.delivery,
        currency = excluded.currency
    WHERE orders.updated_at <= excluded.updated_at
"""
_NOTE = """
    INSERT INTO orders_read (since, newest_change, complete_until)
    VALUES (%(since)s, %(newest_change)s, %(complete_until)s)
    ON CONFLICT (only_row) DO UPDATE SET
        since = excluded.since,
        newest_change = excluded.newest_change,
        complete_until = excluded.complete_until
"""


@dataclass(frozen=True, slots=True)
class OrdersRead:
    """Every order that changed after `since` and before `complete_until` is in the database.

    `newest_change` is that of the last order that was read, where the next run goes on. After a run
    that was stopped it can be later than `complete_until`.
    """

    since: datetime
    newest_change: datetime
    complete_until: datetime

    @property
    def known_until(self) -> datetime:
        """In the order of their last change, every order up to here was read."""
        return max(self.newest_change, self.complete_until)

    def covers(self, period: Period) -> bool:
        """Is there no order of this period that the desk may not know?"""
        return self.since <= period.start and self.complete_until >= period.end


def save_orders(connection: Connection, orders: Sequence[Order]) -> None:
    """An older state of an order never replaces a newer one.

    They are written in the order of their ids, so that two runs do not wait for each other.
    """
    rows = [asdict(order) for order in sorted(orders, key=attrgetter("order_id"))]
    with connection.cursor() as cursor:
        cursor.executemany(_UPSERT, rows)


def note_orders_read(connection: Connection, read: OrdersRead) -> None:
    connection.execute(_NOTE, asdict(read))


def find_orders_read(connection: Connection) -> OrdersRead | None:
    with connection.cursor(row_factory=class_row(OrdersRead)) as cursor:
        return cursor.execute(
            "SELECT since, newest_change, complete_until FROM orders_read"
        ).fetchone()


def count_orders(connection: Connection, period: Period) -> list[DayOfOrders]:
    with connection.cursor(row_factory=class_row(DayOfOrders)) as cursor:
        return cursor.execute(
            """
            SELECT (created_at AT TIME ZONE 'UTC')::date AS day,
                   count(*) AS orders,
                   count(*) FILTER (WHERE EXISTS (
                       SELECT FROM hits
                       WHERE hits.checkout_token = orders.checkout_token AND hits.step = 8
                   )) AS seen_by_pixel,
                   sum(subtotal) AS subtotal,
                   sum(delivery) AS delivery
            FROM orders
            WHERE NOT is_test AND cancelled_at IS NULL AND created_at >= %s AND created_at < %s
            GROUP BY 1
            ORDER BY 1
            """,
            (period.start, period.end),
        ).fetchall()
