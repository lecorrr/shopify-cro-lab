"""A visit knows which versions of which A/B tests it has seen, such as low-button.treatment.

It can be more than one. Some lose the cookie that keeps their version, and whoever works on the
shop looks at the next draft while a test is running. As before, the new view is built beside the
old one and joins nothing. See 0005 for the reasons.
"""

from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade() -> None:
    op.execute("""
        CREATE MATERIALIZED VIEW new_visits AS
        WITH reached AS (
            SELECT
                hit_id, name, happened_at, visitor_id, device, channel, country, checkout_token,
                product_id, amount, trial, version,
                -- Whoever opens the page of an old order again has not ordered again.
                CASE
                    WHEN step = 8 AND 1 < row_number() OVER (
                        PARTITION BY checkout_token, step ORDER BY happened_at, hit_id
                    ) THEN 1
                    ELSE step
                END AS step
            FROM hits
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
            (array_agg(product_id ORDER BY happened_at, hit_id)
                FILTER (WHERE name = 'product_viewed'))[1] AS first_product,
            -- What the browser says they cost. Good enough to tell a large order from a small one,
            -- and never added up: money comes from Shopify.
            (array_agg(amount ORDER BY happened_at DESC, hit_id)
                FILTER (WHERE checkout_token IS NOT NULL AND amount IS NOT NULL))[1] AS goods,
            array_agg(DISTINCT trial || '.' || version)
                FILTER (WHERE trial IS NOT NULL) AS versions,
            max(step) AS furthest_step,
            coalesce(sum(CASE WHEN step = 8 THEN (
                SELECT sum(subtotal)
                FROM orders
                WHERE orders.checkout_token = numbered.checkout_token
                    AND NOT is_test AND cancelled_at IS NULL
            ) END), 0) AS revenue
        FROM numbered
        GROUP BY visitor_id, number
    """)
    op.execute("CREATE UNIQUE INDEX new_visits_once ON new_visits (visitor_id, number)")
    op.execute("CREATE INDEX new_visits_by_begin ON new_visits (began_at)")
    op.execute("GRANT SELECT, MAINTAIN ON new_visits TO crolab")
    op.execute("GRANT SELECT ON new_visits TO crolab_desk")
    op.execute("DROP MATERIALIZED VIEW visits")
    op.execute("ALTER MATERIALIZED VIEW new_visits RENAME TO visits")
    op.execute("ALTER INDEX new_visits_once RENAME TO visits_once")
    op.execute("ALTER INDEX new_visits_by_begin RENAME TO visits_by_begin")
