"""Brings the tables to what this version of the program expects."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config


def migrate(owner_url: str, to: str = "head") -> None:
    """`owner_url` signs in as the owner of the tables, which nothing else in the program does."""
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).with_name("migrations")))
    config.attributes["url"] = owner_url.replace("postgresql://", "postgresql+psycopg://", 1)
    command.upgrade(config, to)
