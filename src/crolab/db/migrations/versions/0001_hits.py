"""What the pixel has sent. Received once, and never changed afterwards."""

from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE hits (
            hit_id         text        NOT NULL,
            name           text        NOT NULL,
            step           smallint    NOT NULL,
            happened_at    timestamptz NOT NULL,
            received_at    timestamptz NOT NULL DEFAULT now(),
            visitor_id     text        NOT NULL,
            device         text        NOT NULL,
            channel        text        NOT NULL,
            path           text        NOT NULL,
            referrer       text,
            utm_source     text,
            utm_medium     text,
            utm_campaign   text,
            product_id     bigint,
            variant_id     bigint,
            quantity       integer,
            amount         numeric(12, 2),
            currency       text,
            checkout_token text,
            country        text,
            CONSTRAINT hits_once PRIMARY KEY (hit_id),
            CONSTRAINT hits_known_name CHECK (name IN (
                'page_viewed', 'collection_viewed', 'product_viewed', 'product_added_to_cart',
                'cart_viewed', 'checkout_started', 'checkout_contact_info_submitted',
                'checkout_address_info_submitted', 'checkout_shipping_info_submitted',
                'payment_info_submitted', 'checkout_completed'
            )),
            CONSTRAINT hits_known_step CHECK (step BETWEEN 1 AND 8),
            CONSTRAINT hits_known_device CHECK (device IN ('phone', 'tablet', 'computer')),
            CONSTRAINT hits_known_channel CHECK (channel IN (
                'Direct', 'Organic search', 'Paid search', 'Organic social', 'Paid social',
                'Email', 'Referral', 'Other'
            )),
            CONSTRAINT hits_checkout_has_a_token CHECK (step < 4 OR checkout_token IS NOT NULL),
            CONSTRAINT hits_amount_not_negative CHECK (amount >= 0)
        )
    """)
    op.execute("CREATE INDEX hits_by_visitor ON hits (visitor_id, happened_at, hit_id)")
    op.execute("CREATE INDEX hits_completed ON hits (checkout_token) WHERE step = 8")
    op.execute("CREATE INDEX hits_by_receipt ON hits (received_at, happened_at, hit_id)")
    # A browser can only add. Nobody who gets in through the collector can rewrite what was there.
    op.execute("GRANT SELECT, INSERT ON hits TO crolab_desk")
    op.execute("GRANT SELECT ON hits TO crolab")
