"""Hits put together to visits, by Shopify's rule for a session.

It ends after 30 minutes without a hit, and at midnight UTC. A visit has the channel and the device
of its first hit, and the money of the orders it ended with, if Shopify knows them.
"""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.execute("""
        CREATE MATERIALIZED VIEW visits AS
        WITH in_order AS (
            SELECT
                *,
                lag(happened_at) OVER (
                    PARTITION BY visitor_id ORDER BY happened_at, hit_id
                ) AS previous_at
            FROM hits
        ),
        numbered AS (
            SELECT
                *,
                count(*) FILTER (
                    WHERE previous_at IS NULL
                       OR happened_at >= previous_at + interval '30 minutes'
                       OR date_trunc('day', happened_at, 'UTC') > previous_at
                ) OVER (PARTITION BY visitor_id ORDER BY happened_at, hit_id) AS number
            FROM in_order
        ),
        paid AS (
            SELECT visitor_id, number, sum(subtotal) AS revenue
            FROM (
                SELECT DISTINCT n.visitor_id, n.number, o.order_id, o.subtotal
                FROM numbered n
                JOIN orders o USING (checkout_token)
                WHERE n.step = 8 AND NOT o.is_test AND o.cancelled_at IS NULL
            ) each_order_once
            GROUP BY visitor_id, number
        )
        SELECT
            visitor_id,
            number,
            min(happened_at) AS began_at,
            (array_agg(channel ORDER BY happened_at, hit_id))[1] AS channel,
            (array_agg(device ORDER BY happened_at, hit_id))[1] AS device,
            -- Known from the moment somebody has given an address.
            (array_agg(country ORDER BY happened_at DESC, hit_id)
                FILTER (WHERE country IS NOT NULL))[1] AS country,
            max(step) AS furthest_step,
            coalesce(max(paid.revenue), 0) AS revenue
        FROM numbered
        LEFT JOIN paid USING (visitor_id, number)
        GROUP BY visitor_id, number
    """)
    op.execute("CREATE UNIQUE INDEX visits_once ON visits (visitor_id, number)")
    op.execute("CREATE INDEX visits_by_begin ON visits (began_at)")
    op.execute("GRANT SELECT, MAINTAIN ON visits TO crolab")
