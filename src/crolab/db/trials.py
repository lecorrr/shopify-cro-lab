"""What the visitors of an A/B test did, by the version that they saw."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from psycopg import Connection
from psycopg.rows import args_row

from crolab.contracts import Device, Version
from crolab.core.counts import VersionCount

# A later visit counts too if it did not come by a page on which the versions differ. Many who come
# back go to the cart at once.
_COUNT = """
    WITH during AS (
        SELECT
            visitor_id, number, device, furthest_step, revenue, versions,
            min(number) FILTER (WHERE versions && ARRAY[%(old)s, %(new)s])
                OVER (PARTITION BY visitor_id) AS met_in
        FROM visits
        WHERE began_at >= %(start)s AND began_at < %(end)s
    ),
    visitors AS (
        SELECT
            (array_agg(device ORDER BY number))[1] AS device,
            CASE
                WHEN bool_or(%(new)s = ANY (versions)) IS NOT TRUE THEN 'control'
                WHEN bool_or(%(old)s = ANY (versions)) IS NOT TRUE THEN 'treatment'
            END AS version,
            max(furthest_step) AS furthest_step,
            sum(revenue) AS revenue
        FROM during
        WHERE number >= met_in
        GROUP BY visitor_id
    )
    SELECT
        device, version, count(*), count(*) FILTER (WHERE furthest_step >= 3),
        count(*) FILTER (WHERE revenue > 0), sum(revenue), sum(revenue * revenue)
    FROM visitors
    GROUP BY device, version
"""


def count_versions(
    connection: Connection, trial: str, start: datetime, end: datetime
) -> list[VersionCount]:
    with connection.cursor(row_factory=args_row(_version_count)) as cursor:
        names = {"old": f"{trial}.{Version.CONTROL}", "new": f"{trial}.{Version.TREATMENT}"}
        return cursor.execute(_COUNT, names | {"start": start, "end": end}).fetchall()


def _version_count(  # noqa: PLR0913, PLR0917 - a row of the query above
    device: str,
    version: str | None,
    visitors: int,
    carts: int,
    buyers: int,
    revenue: Decimal,
    squares: Decimal,
) -> VersionCount:
    only = Version(version) if version else None
    return VersionCount(Device(device), only, visitors, carts, buyers, revenue, squares)
