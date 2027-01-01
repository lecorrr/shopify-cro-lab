"""Which version of an A/B test somebody has seen.

The rules are checked for new rows from here on. The next migration checks the old ones, so that no
browser waits with its hits while all of them are read.
"""

from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE hits
            ADD COLUMN trial text,
            ADD COLUMN version text,
            DROP CONSTRAINT hits_known_name,
            ADD CONSTRAINT hits_known_name CHECK (name IN (
                'page_viewed', 'collection_viewed', 'product_viewed', 'product_added_to_cart',
                'cart_viewed', 'checkout_started', 'checkout_contact_info_submitted',
                'checkout_address_info_submitted', 'checkout_shipping_info_submitted',
                'payment_info_submitted', 'checkout_completed', 'trial_seen'
            )) NOT VALID,
            ADD CONSTRAINT hits_known_version CHECK (version IN ('control', 'treatment')) NOT VALID,
            ADD CONSTRAINT hits_trial_has_a_version CHECK (
                (name = 'trial_seen') = (trial IS NOT NULL)
                AND (trial IS NULL) = (version IS NULL)
            ) NOT VALID
    """)
