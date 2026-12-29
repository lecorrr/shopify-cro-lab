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
    """One address for each of those who sign in."""

    owner: str
    commands: str
    desk: str
    # Both of the last two in one, which only the tests are.
    tests: str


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
    """A database of its own for every run, with the users of deploy/roles.sql."""
    name, roles = f"crolab_{os.getpid()}", "crolab, crolab_desk, crolab_tests"
    with psycopg.connect(server, autocommit=True) as admin:
        admin.execute(f"DROP ROLE IF EXISTS {roles}")
        admin.execute("CREATE ROLE crolab LOGIN PASSWORD 'crolab'")
        admin.execute("CREATE ROLE crolab_desk LOGIN PASSWORD 'crolab'")
        admin.execute(
            "CREATE ROLE crolab_tests LOGIN PASSWORD 'crolab' IN ROLE crolab, crolab_desk"
        )
        admin.execute(f"CREATE DATABASE {name}")
        base = server.rsplit("/", 1)[0]
        migrate(f"{base}/{name}")
        yield Database(
            owner=make_conninfo(server, dbname=name),
            commands=make_conninfo(server, dbname=name, user="crolab", password="crolab"),
            desk=make_conninfo(server, dbname=name, user="crolab_desk", password="crolab"),
            tests=make_conninfo(server, dbname=name, user="crolab_tests", password="crolab"),
        )
        admin.execute(f"DROP DATABASE {name} WITH (FORCE)")
        admin.execute(f"DROP ROLE {roles}")


@pytest.fixture
def database(migrated: Database) -> Database:
    with psycopg.connect(migrated.owner) as owner:
        owner.execute("TRUNCATE hits, orders, orders_read")
        owner.execute("REFRESH MATERIALIZED VIEW visits")
    return migrated


@pytest.fixture
def connection(database: Database) -> Iterator[Connection]:
    """May do what the desk or the commands may do, and so less than the owner of the tables."""
    with psycopg.connect(database.tests, autocommit=True) as connection:
        yield connection
