"""Brings the desk up to date: new and changed orders from Shopify, then the visits."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from psycopg import Connection

from crolab.db.hits import rebuild_visits
from crolab.db.orders import OrdersRead, find_orders_read, note_orders_read, save_orders
from crolab.shopify.admin import AdminApi


def refresh(api: AdminApi, connection: Connection, first_of_all: datetime, now: datetime) -> int:
    """How many orders were read.

    Every page is saved before the next one is asked for, so a run that was stopped goes on where it
    was. It reads the orders of the last second again, because more of them may have changed in it.
    """
    known = find_orders_read(connection)
    if known is None or known.since > first_of_all:
        known = OrdersRead(first_of_all, first_of_all, first_of_all)
    count = 0
    try:
        for orders in api.orders_changed_since(known.newest_change):
            if not orders:
                continue
            known = replace(known, newest_change=orders[-1].updated_at)
            with connection.transaction():
                save_orders(connection, orders)
                note_orders_read(connection, known)
            count += len(orders)
    finally:
        # The hits do not need Shopify.
        rebuild_visits(connection)
    # Only now. A report on orders without their visits is not complete either.
    note_orders_read(connection, replace(known, complete_until=max(known.complete_until, now)))
    return count
