"""The rules of 0006 for the hits that were there before. No browser waits while they are read."""

from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    for rule in ("hits_known_name", "hits_known_version", "hits_trial_has_a_version"):
        op.execute(f"ALTER TABLE hits VALIDATE CONSTRAINT {rule}")
