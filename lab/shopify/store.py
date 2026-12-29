"""What the stand-in remembers, in one SQLite file: carts, checkouts and orders."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import closing, contextmanager
from dataclasses import asdict, astuple, dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

FIRST_ORDER_ID = 6_100_000_001
FIRST_ORDER_NUMBER = 1001

_TABLES = """
CREATE TABLE IF NOT EXISTS carts (token TEXT PRIMARY KEY, lines TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS checkouts (token TEXT PRIMARY KEY, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orders (
    id             INTEGER PRIMARY KEY,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    cancelled_at   TEXT,
    test           INTEGER NOT NULL,
    checkout_token TEXT NOT NULL UNIQUE,
    subtotal       TEXT NOT NULL,
    delivery       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS orders_by_update ON orders (updated_at, id);
"""


def stamp(moment: datetime) -> str:
    """As Shopify writes it: in UTC and in whole seconds."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True, slots=True)
class Line:
    """Some of one variant, in a cart or in a checkout."""

    variant: int
    quantity: int


@dataclass(frozen=True, slots=True)
class NewOrder:
    created_at: str
    updated_at: str
    cancelled_at: str | None
    test: bool
    checkout_token: str
    subtotal: str
    delivery: str


@dataclass(frozen=True, slots=True)
class StoredOrder:
    id: int
    created_at: str
    updated_at: str
    cancelled_at: str | None
    test: bool
    checkout_token: str
    subtotal: Decimal
    delivery: Decimal

    @property
    def name(self) -> str:
        return f"#{self.id - FIRST_ORDER_ID + FIRST_ORDER_NUMBER}"


class Store:
    def __init__(self, path: Path) -> None:
        self._path = path
        with self._open() as database:
            database.execute("PRAGMA journal_mode = wal")
            database.executescript(_TABLES)

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self._path, timeout=10)) as database, database:
            yield database

    def add_orders(self, orders: Iterable[NewOrder]) -> None:
        """A checkout that already has an order keeps it."""
        with self._open() as database:
            newest = database.execute("SELECT max(id) FROM orders").fetchone()[0]
            free = FIRST_ORDER_ID if newest is None else newest + 1
            rows = [(free + n, *astuple(order)) for n, order in enumerate(orders)]
            database.executemany(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT (checkout_token) DO NOTHING",
                rows,
            )

    def orders_changed(self, since: str, after: tuple[str, int], limit: int) -> list[StoredOrder]:
        with self._open() as database:
            rows = database.execute(
                "SELECT * FROM orders WHERE updated_at >= ? AND (updated_at, id) > (?, ?)"
                " ORDER BY updated_at, id LIMIT ?",
                (since, *after, limit),
            ).fetchall()
        return [_stored(row) for row in rows]

    def order_of(self, checkout: str) -> StoredOrder | None:
        with self._open() as database:
            row = database.execute(
                "SELECT * FROM orders WHERE checkout_token = ?", (checkout,)
            ).fetchone()
        return _stored(row) if row else None

    def load_cart(self, token: str) -> list[Line]:
        lines = self._load("SELECT lines FROM carts WHERE token = ?", token)
        return [Line(**line) for line in json.loads(lines or "[]")]

    def save_cart(self, token: str, lines: Iterable[Line]) -> None:
        written = json.dumps([asdict(line) for line in lines])
        self._save("INSERT OR REPLACE INTO carts VALUES (?, ?)", token, written)

    def load_checkout(self, token: str) -> str | None:
        return self._load("SELECT state FROM checkouts WHERE token = ?", token)

    def save_checkout(self, token: str, state: str) -> None:
        self._save("INSERT OR REPLACE INTO checkouts VALUES (?, ?)", token, state)

    def _load(self, query: str, token: str) -> str | None:
        with self._open() as database:
            row = database.execute(query, (token,)).fetchone()
        return row[0] if row else None

    def _save(self, query: str, token: str, value: str) -> None:
        with self._open() as database:
            database.execute(query, (token, value))


def _stored(row: tuple[Any, ...]) -> StoredOrder:
    number, created, updated, cancelled, test, checkout, subtotal, delivery = row
    return StoredOrder(
        number,
        created,
        updated,
        cancelled,
        bool(test),
        checkout,
        Decimal(subtotal),
        Decimal(delivery),
    )
