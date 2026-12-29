"""Hits put together to visits, by Shopify's rule for a session.

It ends after 30 minutes without a hit, and at midnight UTC. A visit has the channel and the device
of its first hit, and the money of the orders it ended with, if Shopify knows them. A checkout ends
in an order only once, however often the page that says so is opened.
"""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.execute("""
        CREATE MATERIALIZED VIEW visits AS
        WITH completed AS (
            SELECT DISTINCT ON (checkout_token) hit_id
            FROM hits
            WHERE step = 8
            ORDER BY checkout_token, happened_at, hit_id
        ),
        reached AS (
            SELECT
                hit_id, happened_at, visitor_id, device, channel, country, checkout_token,
                -- Whoever opens the page of an old order again has not ordered again.
                CASE WHEN step = 8 AND completed.hit_id IS NULL THEN 1 ELSE step END AS step
            FROM hits
            LEFT JOIN completed USING (hit_id)
        ),
        in_order AS (
            SELECT
                *,
                lag(happened_at) OVER (
                    PARTITION BY visitor_id ORDER BY happened_at, hit_id
                ) AS previous_at
            FROM reached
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
            FROM numbered
            JOIN orders USING (checkout_token)
            WHERE step = 8 AND NOT is_test AND cancelled_at IS NULL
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
    op.execute("GRANT SELECT ON visits TO crolab_desk")
