"""Brings the desk up to date: new and changed orders from Shopify, then the visits."""

from __future__ import annotations

from datetime import datetime

from psycopg import Connection

from crolab.db.hits import rebuild_visits
from crolab.db.orders import newest_update, save_orders
from crolab.shopify.admin import AdminApi


def refresh(api: AdminApi, connection: Connection, first_of_all: datetime) -> int:
    """How many orders were read.

    Every page is saved before the next one is asked for, so a run that was stopped goes on where it
    was. It reads the orders of the last second again, because more of them may have changed in it.
    """
    since = newest_update(connection) or first_of_all
    read = 0
    for orders in api.orders_changed_since(since):
        save_orders(connection, orders)
        read += len(orders)
    rebuild_visits(connection)
    return read
