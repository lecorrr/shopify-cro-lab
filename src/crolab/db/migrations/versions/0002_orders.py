"""Orders as Shopify has them. Every sum of money in a report comes from here."""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE orders (
            order_id       bigint         NOT NULL,
            name           text           NOT NULL,
            created_at     timestamptz    NOT NULL,
            updated_at     timestamptz    NOT NULL,
            cancelled_at   timestamptz,
            is_test        boolean        NOT NULL,
            checkout_token text,
            subtotal       numeric(12, 2) NOT NULL,
            delivery       numeric(12, 2) NOT NULL,
            currency       text           NOT NULL,
            CONSTRAINT orders_once PRIMARY KEY (order_id),
            CONSTRAINT orders_amounts_not_negative CHECK (subtotal >= 0 AND delivery >= 0),
            CONSTRAINT orders_known_currency CHECK (currency ~ '^[A-Z]{3}$')
        )
    """)
    # Not unique: nowhere does Shopify promise that a checkout ends in one order only.
    op.execute("CREATE INDEX orders_by_checkout ON orders (checkout_token)")
    op.execute("CREATE INDEX orders_by_update ON orders (updated_at)")
    op.execute("CREATE INDEX orders_by_creation ON orders (created_at)")
    op.execute("GRANT SELECT, INSERT, UPDATE ON orders TO crolab")
    op.execute("GRANT SELECT ON orders TO crolab_desk")
