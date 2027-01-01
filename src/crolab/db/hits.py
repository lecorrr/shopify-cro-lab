"""Hits into the database, and visits out of it."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from psycopg import Connection
from psycopg.rows import args_row, class_row
from psycopg.types.json import Jsonb

from crolab.contracts import Device, Hit
from crolab.core.channels import Arrival, Channel, channel_of
from crolab.core.counts import PathCount, VisitCount
from crolab.core.funnel import Step, step_reached
from crolab.core.periods import Period

_COLUMNS = """
    hit_id, name, step, happened_at, visitor_id, device, channel, path,
    referrer, utm_source, utm_medium, utm_campaign,
    product_id, variant_id, quantity, amount, currency, checkout_token, country, trial, version
"""
# In the order of their ids, because two windows of one browser may send the same hits at once. In
# another order each request would wait for what the other one has written.
_INSERT = f"""
    INSERT INTO hits ({_COLUMNS})
    SELECT {_COLUMNS} FROM jsonb_populate_recordset(NULL::hits, %s) ORDER BY hit_id
    ON CONFLICT (hit_id) DO NOTHING
"""  # noqa: S608 - made of nothing but the names above


def save_hits(connection: Connection, hits: Sequence[Hit]) -> int:
    """How many of them were new. A browser that got no answer sends the same hits again."""
    return connection.execute(_INSERT, (Jsonb([_row(hit) for hit in hits]),)).rowcount


def _row(hit: Hit) -> dict[str, object]:
    return {
        "hit_id": hit.id,
        "name": hit.name,
        "step": step_reached(hit.name, hit.quantity),
        # PostgreSQL does not know every time zone that Python does.
        "happened_at": hit.at.astimezone(UTC).isoformat(),
        "visitor_id": hit.visitor,
        "device": hit.device,
        "channel": channel_of(Arrival(hit.referrer, hit.utm_source, hit.utm_medium)),
        "path": hit.path,
        "referrer": hit.referrer,
        "utm_source": hit.utm_source,
        "utm_medium": hit.utm_medium,
        "utm_campaign": hit.utm_campaign,
        "product_id": hit.product,
        "variant_id": hit.variant,
        "quantity": hit.quantity,
        "amount": None if hit.amount is None else str(hit.amount),
        "currency": hit.currency,
        "checkout_token": hit.checkout,
        "country": hit.country,
        "trial": hit.trial,
        "version": hit.version,
    }


def rebuild_visits(connection: Connection) -> None:
    """All of them, because a late hit can join two visits into one. Readers are not held up."""
    connection.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY visits")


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


def count_paths(connection: Connection, period: Period) -> list[PathCount]:
    with connection.cursor(row_factory=args_row(_path_count)) as cursor:
        return cursor.execute(
            """
            SELECT device, first_product, goods, country, furthest_step, count(*), sum(revenue)
            FROM visits
            WHERE began_at >= %s AND began_at < %s
            GROUP BY 1, 2, 3, 4, 5
            """,
            (period.start, period.end),
        ).fetchall()


def _path_count(  # noqa: PLR0913, PLR0917 - a row of the query above
    device: str,
    first_product: int | None,
    goods: Decimal | None,
    country: str | None,
    step: int,
    visits: int,
    revenue: Decimal,
) -> PathCount:
    return PathCount(Device(device), first_product, goods, country, Step(step), visits, revenue)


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
    trial: str | None
    version: str | None


def latest_hits(connection: Connection, limit: int) -> list[SeenHit]:
    with connection.cursor(row_factory=class_row(SeenHit)) as cursor:
        return cursor.execute(
            """
            SELECT happened_at, received_at, visitor_id, name, path, device, channel, amount,
                   checkout_token, trial, version
            FROM hits
            ORDER BY received_at DESC, happened_at DESC, hit_id
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
