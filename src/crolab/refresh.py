"""Brings the desk up to date: new and changed orders from Shopify, then the visits."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

from psycopg import Connection

from crolab.db.hits import rebuild_visits
from crolab.db.orders import OrdersRead, find_orders_read, note_orders_read, save_orders
from crolab.shopify.admin import AdminApi

# Shopify finds a changed order by its search, and that hears of the change some minutes later.
LATE = timedelta(hours=1)


def refresh(
    api: AdminApi,
    connection: Connection,
    first_of_all: datetime,
    now: datetime,
    shown_since: datetime,
) -> int:
    """How many orders were read, those of the last hour before the newest one again.

    Every page is saved before the next one is asked for, so a run that was stopped goes on where it
    was. Orders from before `shown_since` are left out by Shopify, and it does not say so.
    """
    known = _begin(find_orders_read(connection), first_of_all, shown_since)
    count = 0
    try:
        for orders in api.orders_changed_since(max(known.since, known.newest_change - LATE)):
            if not orders:
                continue
            newest = max(known.newest_change, orders[-1].updated_at)
            known = replace(known, newest_change=newest)
            with connection.transaction():
                save_orders(connection, orders)
                note_orders_read(connection, known)
            count += len(orders)
    finally:
        # The hits do not need Shopify.
        rebuild_visits(connection)
    # Only now. A report on orders without their visits is not complete either.
    complete_until = max(known.complete_until, now - LATE)
    note_orders_read(connection, replace(known, complete_until=complete_until))
    return count


def _begin(known: OrdersRead | None, first_of_all: datetime, shown_since: datetime) -> OrdersRead:
    """Where the last run stopped, or anew if some of the orders since then are no longer shown."""
    since = max(first_of_all, shown_since)
    if known and known.since <= since and known.known_until >= shown_since:
        return known
    return OrdersRead(since, newest_change=since, complete_until=since)
