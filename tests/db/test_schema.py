"""What the database itself refuses, whoever asks."""

import os
from collections.abc import Iterator

import psycopg
import pytest
from psycopg import Connection, errors

from crolab.contracts import Device, HitName, Version
from crolab.core.channels import Channel
from crolab.db.schema import migrate
from tests.conftest import Database

pytestmark = pytest.mark.integration

HIT = {
    "hit_id": "'event-000001'",
    "name": "'page_viewed'",
    "step": "1",
    "happened_at": "now()",
    "visitor_id": "'visitor-0001'",
    "device": "'phone'",
    "channel": "'Direct'",
    "path": "'/'",
}
SEEN = {"name": "'trial_seen'", "trial": "'low-button'", "version": "'control'"}
ORDER = {
    "order_id": "5001",
    "name": "'#1001'",
    "created_at": "now()",
    "updated_at": "now()",
    "is_test": "false",
    "subtotal": "59.90",
    "delivery": "5.95",
    "currency": "'EUR'",
}
READ = {"since": "now()", "newest_change": "now()", "complete_until": "now()"}
BROKEN = {
    "hits_known_name": ("hits", {"name": "'clicked'"}),
    "hits_known_step": ("hits", {"step": "0"}),
    "hits_known_device": ("hits", {"device": "'watch'"}),
    "hits_known_channel": ("hits", {"channel": "'Fax'"}),
    "hits_checkout_has_a_token": ("hits", {"name": "'checkout_started'", "step": "4"}),
    "hits_amount_not_negative": ("hits", {"amount": "-0.01"}),
    "hits_known_version": ("hits", SEEN | {"version": "'both'"}),
    "hits_trial_has_a_version": ("hits", {"trial": "'low-button'", "version": "'control'"}),
    "orders_amounts_not_negative": ("orders", {"delivery": "-0.01"}),
    "orders_known_currency": ("orders", {"currency": "'euro'"}),
    "orders_read_is_one_row": ("orders_read", {"only_row": "false"}),
    "orders_read_not_backwards": (
        "orders_read",
        {"newest_change": "now() - interval '1 second'"},
    ),
    "orders_complete_not_backwards": (
        "orders_read",
        {"complete_until": "now() - interval '1 second'"},
    ),
}


def insert(connection: Connection, table: str, change: dict[str, str]) -> None:
    row = {"hits": HIT, "orders": ORDER, "orders_read": READ}[table] | change
    connection.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join(row.values())})")


@pytest.mark.parametrize("name", BROKEN)
def test_a_row_that_breaks_a_rule_is_refused(connection: Connection, name: str) -> None:
    table, change = BROKEN[name]
    with pytest.raises(errors.CheckViolation) as refused:
        insert(connection, table, change)
    assert refused.value.diag.constraint_name == name


def test_no_rule_waits_to_be_checked_for_the_rows_of_before(connection: Connection) -> None:
    waiting = connection.execute("SELECT conname FROM pg_constraint WHERE NOT convalidated")
    assert waiting.fetchall() == []


def test_every_rule_has_a_row_that_breaks_it(connection: Connection) -> None:
    checks = connection.execute(
        "SELECT conname FROM pg_constraint"
        " WHERE contype = 'c' AND connamespace = 'public'::regnamespace"
    ).fetchall()
    assert {name for (name,) in checks} == set(BROKEN)


def test_the_database_knows_the_same_words_as_the_program(connection: Connection) -> None:
    words = {"name": HitName, "device": Device, "channel": Channel, "version": Version}
    for column, known in words.items():
        for number, word in enumerate(known):
            change = {"hit_id": f"'{column}-{number:06}'", column: f"'{word}'"}
            in_a_trial = word is HitName.TRIAL_SEEN or column == "version"
            insert(connection, "hits", (SEEN if in_a_trial else {}) | change)


@pytest.mark.parametrize("gap", ["trial", "version"])
def test_a_trial_without_its_version_is_refused_and_so_is_the_reverse(
    connection: Connection, gap: str
) -> None:
    with pytest.raises(errors.CheckViolation, match="hits_trial_has_a_version"):
        insert(connection, "hits", SEEN | {gap: "NULL"})


def test_nobody_may_do_more_than_they_need(connection: Connection) -> None:
    rights = connection.execute("""
        SELECT grantee::regrole::text, relname,
               string_agg(privilege_type, ', ' ORDER BY privilege_type)
        FROM pg_class, aclexplode(relacl)
        WHERE relnamespace = 'public'::regnamespace AND grantee <> relowner
        GROUP BY grantee, relname
    """).fetchall()
    assert {(who, table): what for who, table, what in rights} == {
        ("crolab_desk", "hits"): "INSERT, SELECT",
        ("crolab_desk", "orders"): "SELECT",
        ("crolab_desk", "orders_read"): "SELECT",
        ("crolab_desk", "visits"): "SELECT",
        ("crolab", "hits"): "SELECT",
        ("crolab", "orders"): "INSERT, SELECT, UPDATE",
        ("crolab", "orders_read"): "INSERT, SELECT, UPDATE",
        ("crolab", "visits"): "MAINTAIN, SELECT",
    }


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE orders SET subtotal = 0",
        "UPDATE orders_read SET complete_until = now()",
        "REFRESH MATERIALIZED VIEW visits",
    ],
)
def test_whoever_gets_in_through_the_desk_changes_no_order(
    database: Database, statement: str
) -> None:
    with (
        psycopg.connect(database.desk) as desk,
        pytest.raises(errors.InsufficientPrivilege),
    ):
        desk.execute(statement)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE hits SET amount = 1",
        "DELETE FROM hits",
        "TRUNCATE hits",
        "DELETE FROM orders",
        "DROP TABLE orders",
        "CREATE TABLE mine (id bigint)",
    ],
)
def test_the_program_can_add_but_not_take_away(connection: Connection, statement: str) -> None:
    with pytest.raises(errors.InsufficientPrivilege):
        connection.execute(statement)


def test_migrating_again_changes_nothing(database: Database, server: str) -> None:
    with psycopg.connect(database.owner) as owner:
        name = owner.info.dbname
    migrate(f"{server.rsplit('/', 1)[0]}/{name}")


@pytest.fixture
def old_database(database: Database, server: str) -> Iterator[str]:
    """As version 0.2.0 has left it, with one visit that ended with an order."""
    name = f"crolab_{os.getpid()}_old"
    with psycopg.connect(server, autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name}")
        address = f"{server.rsplit('/', 1)[0]}/{name}"
        migrate(address, "0005")
        bought = {"name": "'checkout_completed'", "step": "8", "checkout_token": "'checkout-1'"}
        with psycopg.connect(address) as owner:
            insert(owner, "hits", {"product_id": "8101", "name": "'product_viewed'", "step": "2"})
            insert(owner, "hits", bought | {"hit_id": "'event-000002'", "amount": "59.90"})
            insert(owner, "orders", {"checkout_token": "'checkout-1'"})
            owner.execute("REFRESH MATERIALIZED VIEW visits")
        yield address
        admin.execute(f"DROP DATABASE {name} WITH (FORCE)")


def test_what_the_version_before_has_saved_is_still_there(old_database: str) -> None:
    visits = "SELECT visitor_id, began_at, first_product, goods, furthest_step, revenue FROM visits"
    with psycopg.connect(old_database) as owner:
        (before,) = owner.execute(visits).fetchall()
    assert [str(each) for each in before[2:]] == ["8101", "59.90", "8", "59.90"]
    migrate(old_database)
    with psycopg.connect(old_database) as owner:
        assert owner.execute(visits).fetchall() == [before]
        assert owner.execute("SELECT versions FROM visits").fetchall() == [(None,)]
        insert(owner, "hits", SEEN | {"hit_id": "'event-000003'"})


def test_types_names_and_indexes_follow_the_rules(connection: Connection) -> None:
    broken = connection.execute(
        r"""
        SELECT conrelid::regclass || '.' || conname AS place, 'foreign key without an index'
        FROM pg_constraint k
        WHERE contype = 'f' AND conparentid = 0 AND NOT EXISTS (
            SELECT FROM pg_index i
            WHERE i.indrelid = k.conrelid AND i.indpred IS NULL AND i.indkey[0] = ANY (k.conkey))
        UNION ALL
        SELECT conrelid::regclass || '.' || conname, 'check without a name of its own'
        FROM pg_constraint
        WHERE contype = 'c' AND connamespace = 'public'::regnamespace AND conname ~ '_check\d*$'
        UNION ALL
        SELECT attrelid::regclass || '.' || attname, 'type ' || format_type(atttypid, atttypmod)
        FROM pg_attribute a JOIN pg_class t ON t.oid = a.attrelid
        WHERE t.relkind IN ('r', 'p') AND t.relnamespace = 'public'::regnamespace
          AND t.relname <> 'alembic_version' AND attnum > 0 AND NOT attisdropped
          AND (atttypid IN ('timestamp'::regtype, 'bpchar'::regtype, 'money'::regtype,
                            'real'::regtype, 'varchar'::regtype)
               OR (atttypid = 'numeric'::regtype AND atttypmod = -1))
        """
    ).fetchall()
    assert broken == []
