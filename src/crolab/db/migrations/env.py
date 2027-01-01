"""Alembic's entry point. `crolab.db.schema` calls it with the address of the database."""

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

url = context.config.attributes["url"]
engine = create_engine(url, poolclass=NullPool, connect_args={"options": "-c lock_timeout=5s"})
with engine.connect() as connection:
    # Each by itself, so that what one of them has locked does not stay locked for the next.
    context.configure(connection=connection, transaction_per_migration=True)
    with context.begin_transaction():
        context.run_migrations()
