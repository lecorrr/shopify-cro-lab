"""Which orders are there. A report on any other time would leave some out."""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE orders_read (
            only_row       boolean     NOT NULL DEFAULT true,
            since          timestamptz NOT NULL,
            newest_change  timestamptz NOT NULL,
            complete_until timestamptz NOT NULL,
            CONSTRAINT orders_read_once PRIMARY KEY (only_row),
            CONSTRAINT orders_read_is_one_row CHECK (only_row),
            CONSTRAINT orders_read_not_backwards CHECK (since <= newest_change),
            CONSTRAINT orders_complete_not_backwards CHECK (since <= complete_until)
        )
    """)
    # Empty, also where there are orders already. The next refresh then reads all of them again.
    op.execute("GRANT SELECT, INSERT, UPDATE ON orders_read TO crolab")
    op.execute("GRANT SELECT ON orders_read TO crolab_desk")
