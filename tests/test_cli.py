from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from psycopg import Connection
from typer.testing import CliRunner

from crolab.cli import app
from crolab.contracts import Order
from crolab.db.orders import find_orders_read
from tests.conftest import Database
from tests.core.builders import facts

MONDAY = "2026-09-07"
HANGWELL = Path(__file__).parents[1] / "audit"
DESK = {
    "CROLAB_DATABASE_URL": "postgresql://desk:secret@db/desk",
    "CROLAB_SHOP_NAME": "Hangwell",
    "CROLAB_BASELINE_FROM": MONDAY,
}


def run(*arguments: str, **environment: str) -> tuple[int, str]:
    result = CliRunner().invoke(app, arguments, env=environment)
    return result.exit_code, result.output


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({}, "CROLAB_BASELINE_FROM: Field required"),
        ({"CROLAB_BASELINE_FROM": "2026-09-08"}, "a week begins on a Monday"),
        ({"CROLAB_BASELINE_FROM": MONDAY, "CROLAB_BASELINE_WEEKS": "3"}, "3 weeks have no halves"),
        ({"CROLAB_BASELINE_FROM": MONDAY}, "CROLAB_SHOP_URL: Field required"),
    ],
)
def test_a_setting_that_is_wrong_is_named(changes: dict[str, str], message: str) -> None:
    desk = {"CROLAB_DATABASE_URL": "postgresql://desk:secret@db/desk", "CROLAB_SHOP_NAME": "H"}
    code, output = run("refresh", **desk, **changes)
    assert code == 2
    assert message in output
    assert "secret" not in output


def refresh(database: Database, **more: str) -> tuple[int, str]:
    return run(
        "refresh",
        CROLAB_DATABASE_URL=database.commands,
        CROLAB_SHOP_NAME="Hangwell",
        CROLAB_BASELINE_FROM=MONDAY,
        CROLAB_SHOP_URL="http://127.0.0.1:9",
        CROLAB_CLIENT_ID="desk",
        CROLAB_CLIENT_SECRET="shpss_test",
        **more,
    )


@pytest.mark.integration
def test_without_shopify_the_refresh_says_so(
    database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("crolab.shopify.admin.ATTEMPTS", 1)
    code, output = refresh(database)
    assert code == 2
    assert "no answer from Shopify after 1 attempts, last: ConnectError" in output


@pytest.mark.integration
def test_the_refresh_is_told_how_old_the_orders_are_that_shopify_shows(
    database: Database, connection: Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    def nothing(_api: object, _moment: datetime) -> Iterator[list[Order]]:
        return iter(())

    monkeypatch.setattr("crolab.shopify.admin.AdminApi.orders_changed_since", nothing)
    assert refresh(database, CROLAB_OLDEST_ORDER_DAYS="7") == (
        0,
        "0 orders read, visits are up to date\n",
    )
    known = find_orders_read(connection)
    assert known is not None
    assert known.complete_until - known.since == timedelta(days=7) - timedelta(hours=1)


@pytest.mark.integration
@pytest.mark.parametrize(
    ("command", "title"),
    [
        ("report", "Baseline of Hangwell, 7 September to 1 November 2026"),
        ("audit", "Audit of Hangwell, "),
    ],
)
def test_a_page_is_printed_and_nothing_else_with_it(
    database: Database, command: str, title: str
) -> None:
    code, output = run(
        command,
        CROLAB_DATABASE_URL=database.commands,
        CROLAB_SHOP_NAME="Hangwell",
        CROLAB_BASELINE_FROM=MONDAY,
        CROLAB_AUDIT=str(HANGWELL),
    )
    assert code == 0
    assert output.startswith("<!doctype html>")
    assert output.endswith("</html>\n")
    assert title in output


@pytest.mark.parametrize("command", ["serve", "audit"])
def test_an_audit_that_contradicts_itself_stops_the_desk(tmp_path: Path, command: str) -> None:
    findings = '[[findings]]\nrules = ["no-codes"]\ntitle = "x"\nwhy = "x"\nchange = "x"\n'
    (tmp_path / "facts.json").write_text(facts(asks_for_a_code=True).model_dump_json())
    (tmp_path / "findings.toml").write_text(findings + 'how = "do"\nbecause = "x"\ndays = 1\n')
    code, output = run(command, **DESK, CROLAB_AUDIT=str(tmp_path))
    assert code == 2
    assert output.splitlines() == [
        "no finding speaks of no-code-asked-for, which is broken",
        "a finding speaks of no-codes, which is no rule",
    ]


def test_there_is_no_audit_without_its_folder(tmp_path: Path) -> None:
    code, output = run("audit", **DESK)
    assert (code, output) == (2, "CROLAB_AUDIT: there is no audit without its folder\n")
    code, output = run("audit", **DESK, CROLAB_AUDIT=str(tmp_path / "nowhere"))
    assert (code, output) == (2, "CROLAB_AUDIT: Path does not point to a directory\n")
