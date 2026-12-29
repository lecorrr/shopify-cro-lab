from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import dataclass

import psycopg
import pytest
from psycopg import Connection
from psycopg.conninfo import make_conninfo

from crolab.db.schema import migrate


@dataclass(frozen=True)
class Database:
    owner: str
    program: str


@pytest.fixture(scope="session")
def server() -> str:
    url = os.environ.get("TEST_DATABASE_URL", "")
    if url:
        return url
    if os.environ.get("CI"):
        pytest.fail("TEST_DATABASE_URL is not set in the pipeline")
    pytest.skip("set TEST_DATABASE_URL, or run the tests with `make test`")


@pytest.fixture(scope="session")
def migrated(server: str) -> Iterator[Database]:
    """A database of its own for every run, with the user that the program signs in as."""
    name = f"crolab_{os.getpid()}"
    with psycopg.connect(server, autocommit=True) as admin:
        admin.execute("DROP ROLE IF EXISTS crolab")
        admin.execute("CREATE ROLE crolab LOGIN PASSWORD 'crolab'")
        admin.execute(f"CREATE DATABASE {name}")
        base = server.rsplit("/", 1)[0]
        migrate(f"{base}/{name}")
        yield Database(
            owner=make_conninfo(server, dbname=name),
            program=make_conninfo(server, dbname=name, user="crolab", password="crolab"),
        )
        admin.execute(f"DROP DATABASE {name} WITH (FORCE)")
        admin.execute("DROP ROLE crolab")


@pytest.fixture
def database(migrated: Database) -> Database:
    with psycopg.connect(migrated.owner) as owner:
        owner.execute("TRUNCATE hits, orders, orders_read")
        owner.execute("REFRESH MATERIALIZED VIEW visits")
    return migrated


@pytest.fixture
def connection(database: Database) -> Iterator[Connection]:
    """Signed in as the program, which may do less than the owner of the tables."""
    with psycopg.connect(database.program, autocommit=True) as connection:
        yield connection
