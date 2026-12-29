"""Hits into the database, and visits out of it."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from operator import attrgetter

from psycopg import Connection
from psycopg.rows import args_row, class_row

from crolab.contracts import Device, Hit
from crolab.core.channels import Arrival, Channel, channel_of
from crolab.core.funnel import Step, step_reached
from crolab.core.periods import Period

_INSERT = """
    INSERT INTO hits (
        hit_id, name, step, happened_at, visitor_id, device, channel, path,
        referrer, utm_source, utm_medium, utm_campaign,
        product_id, variant_id, quantity, amount, currency, checkout_token, country
    ) VALUES (
        %(id)s, %(name)s, %(step)s, %(at)s, %(visitor)s, %(device)s, %(channel)s, %(path)s,
        %(referrer)s, %(utm_source)s, %(utm_medium)s, %(utm_campaign)s,
        %(product)s, %(variant)s, %(quantity)s, %(amount)s, %(currency)s, %(checkout)s, %(country)s
    )
    ON CONFLICT (hit_id) DO NOTHING
"""


def save_hits(connection: Connection, hits: Sequence[Hit]) -> int:
    """How many of them were new. A browser that got no answer sends the same hits again.

    They are written in the order of their ids. Two requests with the same hits in another order
    would each wait for what the other one has written.
    """
    rows = [
        hit.model_dump()
        | {
            "step": step_reached(hit.name, hit.quantity),
            "channel": channel_of(Arrival(hit.referrer, hit.utm_source, hit.utm_medium)),
        }
        for hit in sorted(hits, key=attrgetter("id"))
    ]
    with connection.cursor() as cursor:
        cursor.executemany(_INSERT, rows)
        return cursor.rowcount


def rebuild_visits(connection: Connection) -> None:
    """All of them, because a late hit can join two visits into one. Readers are not held up."""
    connection.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY visits")


@dataclass(frozen=True, slots=True)
class VisitCount:
    """Visits that have all of this in common."""

    day: date
    device: Device
    channel: Channel
    country: str | None
    furthest_step: Step
    visits: int
    revenue: Decimal


def count_visits(connection: Connection, period: Period) -> list[VisitCount]:
    with connection.cursor(row_factory=args_row(_visit_count)) as cursor:
        return cursor.execute(
            """
            SELECT (began_at AT TIME ZONE 'UTC')::date, device, channel, country, furthest_step,
                   count(*), sum(revenue)
            FROM visits
            WHERE began_at >= %s AND began_at < %s
            GROUP BY 1, 2, 3, 4, 5
            """,
            (period.start, period.end),
        ).fetchall()


def _visit_count(  # noqa: PLR0913, PLR0917 - a row of the query above
    day: date,
    device: str,
    channel: str,
    country: str | None,
    step: int,
    visits: int,
    revenue: Decimal,
) -> VisitCount:
    return VisitCount(day, Device(device), Channel(channel), country, Step(step), visits, revenue)


@dataclass(frozen=True, slots=True)
class SeenHit:
    happened_at: datetime
    received_at: datetime
    visitor_id: str
    name: str
    path: str
    device: str
    channel: str
    amount: Decimal | None
    checkout_token: str | None


def latest_hits(connection: Connection, limit: int) -> list[SeenHit]:
    with connection.cursor(row_factory=class_row(SeenHit)) as cursor:
        return cursor.execute(
            """
            SELECT happened_at, received_at, visitor_id, name, path, device, channel, amount,
                   checkout_token
            FROM hits
            ORDER BY received_at DESC, happened_at DESC, hit_id
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
