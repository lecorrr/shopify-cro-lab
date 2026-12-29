"""Two windows of a browser may send the same hits at once, and two refreshes the same orders."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any

import psycopg
import pytest
from psycopg import Connection

from crolab.db.hits import save_hits
from crolab.db.orders import save_orders
from tests.builders import hit, order
from tests.conftest import Database

pytestmark = pytest.mark.integration

ROUNDS = 5
ROWS = 400


def save_in_both_orders(
    database: Database, save: Callable[[Connection, Any], object], rows: list[Any]
) -> list[object]:
    both = Barrier(2)

    def write(some: list[Any]) -> object:
        with psycopg.connect(database.program, autocommit=True) as connection:
            both.wait()
            return save(connection, some)

    with ThreadPoolExecutor(2) as threads:
        return list(threads.map(write, [rows, rows[::-1]]))


def rows_in(database: Database, table: str) -> int:
    with psycopg.connect(database.owner) as owner:
        found = owner.execute(f"SELECT count(*) FROM {table}").fetchone()
    assert found is not None
    return int(found[0])


def test_the_same_hits_sent_twice_at_once_are_saved_once(database: Database) -> None:
    for _ in range(ROUNDS):
        first, second = save_in_both_orders(database, save_hits, [hit() for _ in range(ROWS)])
        assert (first, second) in {(ROWS, 0), (0, ROWS)}
    assert rows_in(database, "hits") == ROUNDS * ROWS


def test_two_refreshes_at_once_do_not_stop_each_other(database: Database) -> None:
    orders = [order(order_id=5000 + n, name=f"#{1000 + n}") for n in range(ROWS)]
    for _ in range(ROUNDS):
        save_in_both_orders(database, save_orders, orders)
    assert rows_in(database, "orders") == ROWS
