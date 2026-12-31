from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import Connection

from crolab.audit_folder import AuditFolder, Picture, read_audit
from crolab.config import Desk
from crolab.contracts import HitName
from crolab.core.audit import build_audit
from crolab.core.counts import DayOfOrders, PathCount
from crolab.core.funnel import Step
from crolab.core.periods import Period
from crolab.db.hits import rebuild_visits, save_hits
from crolab.db.orders import OrdersRead, count_orders, note_orders_read, save_orders
from crolab.findings import Finding, Findings, How
from crolab.web.app import create_app
from crolab.web.audit import AuditReport, load_audit, render_audit
from tests.builders import CHECKOUT, NOON, hit, order
from tests.conftest import Database
from tests.core.builders import FOUR_WEEKS, facts, finding, orders, paths, product
from tests.web.reading import read

HANGWELL = Path(__file__).parents[2] / "audit"
AFTERWARDS = NOON.replace(month=10)
ALL = OrdersRead(NOON.replace(day=1), AFTERWARDS, AFTERWARDS)
# Of those who open Low Tide first, one in ten puts a print into the cart, and of the others two.
TWO_PRINTS = (
    paths(9000, Step.PRODUCT, first_product=8101),
    paths(500, Step.CART, first_product=8101),
    paths(500, Step.ORDER, first_product=8101, revenue=Decimal(15_000)),
    paths(8000, Step.PRODUCT, first_product=8102),
    paths(1000, Step.CART, first_product=8102),
    paths(1000, Step.ORDER, first_product=8102, revenue=Decimal(60_000)),
)
SOLD_OUT_AT_FIRST: dict[str, Any] = {
    "products": [product(opens_in_stock=False), product(id="8102")]
}


def report_of(
    *findings: Finding,
    counts: tuple[PathCount, ...] = TWO_PRINTS,
    pictures: dict[str, Picture] | None = None,
    shop: str = "Hangwell",
    also_seen: tuple[str, ...] = (),
    **found: Any,
) -> AuditReport:
    folder = AuditFolder(
        facts(**found), Findings(findings=findings, also_seen=also_seen), pictures or {}
    )
    days = [orders(1500 if counts else 0, week=1)]
    audit = build_audit(FOUR_WEEKS, folder.facts, folder.findings, list(counts), days)
    return AuditReport(shop, audit, folder, ALL)


def test_the_list_says_what_to_do_what_it_brings_how_sure_that_is_and_what_it_takes() -> None:
    page = read(
        render_audit(
            report_of(
                finding("shown-to-scale", how=How.TEST, expect="More carts.", days=3),
                finding("says-who-runs-it", how=How.MUST),
                finding("opens-in-stock", days=0.5),
                **SOLD_OUT_AT_FIRST,
            )
        )
    )
    ranked = [row for row in page.rows if row[0] in {"", "1", "2", "3"}][1:]
    # 2,000 carts in place of 1,000 would bring 500 more orders than the 1,500 of these 28 days.
    assert ranked == [
        ["1", "Something about opens-in-stock", "Mend it", "", "540", "80%", "0.5"],
        ["", "The law asks for it, whatever it brings"],
        ["2", "Something about says-who-runs-it", "Do it anyway", "", "", "", "1"],
        ["", "Nobody can say yet what it would bring"],
        ["3", "Something about shown-to-scale", "Test it", "", "", "", "3"],
    ]


def test_the_page_begins_with_what_was_kept_and_what_was_not() -> None:
    each = (finding("opens-in-stock"), finding("no-code-asked-for"))
    wrong = report_of(*each, asks_for_a_code=True, **SOLD_OUT_AT_FIRST)
    text = read(render_audit(wrong)).text
    assert "Of 19 things that a shop should do, Hangwell does 16 and misses 2. The rest" in text
    folder = read_audit(HANGWELL)
    audit = build_audit(FOUR_WEEKS, folder.facts, folder.findings, list(TWO_PRINTS), [])
    text = read(render_audit(AuditReport("Hangwell", audit, folder, ALL))).text
    assert "Hangwell does 8 and misses 11, some of them for the same reason. Here is" in text


def test_an_audit_that_may_lack_orders_says_so() -> None:
    complete = report_of(finding("opens-in-stock"), **SOLD_OUT_AT_FIRST)
    assert "may be missing" not in read(render_audit(complete)).text
    text = read(render_audit(replace(complete, read=None))).text
    assert "Some orders of these 4 weeks may be missing. The desk has not read any yet." in text


@pytest.fixture
def settings(database: Database) -> Desk:
    return Desk(
        database_url=database.desk,  # type: ignore[arg-type]
        shop_name="Hangwell",
        note="Hangwell is invented.",
        baseline_from=date(2026, 9, 7),
        baseline_weeks=2,
        audit=HANGWELL,
    )


@pytest.fixture
def desk(settings: Desk) -> Iterator[TestClient]:
    with TestClient(create_app(settings, now=lambda: NOON)) as client:
        yield client


@pytest.mark.integration
def test_the_desk_shows_the_audit_of_its_folder(desk: TestClient, connection: Connection) -> None:
    bought = [hit(), hit(HitName.CHECKOUT_COMPLETED, minutes=2, checkout=CHECKOUT)]
    save_hits(connection, bought)
    save_orders(connection, [order(subtotal=Decimal(60))])
    rebuild_visits(connection)
    page = read(desk.get("/audit").text)
    assert "10 things to mend, and which of them first" in page.text
    assert "Hangwell is invented." in page.text
    assert page.loads[:5] == ["/static/icon.svg", "/static/desk.css", "/", "/audit", "/live"]


@pytest.mark.integration
def test_an_audit_counts_every_day_of_one_moment(
    settings: Desk, connection: Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    cart = hit(HitName.PRODUCT_ADDED_TO_CART, visitor="visitor-0002")
    save_hits(connection, [cart, hit(HitName.CHECKOUT_COMPLETED, checkout=CHECKOUT)])
    a_day_later = {"order_id": 5002, "checkout": None, "created_at": NOON + timedelta(days=1)}
    save_orders(connection, [order(), order(**a_day_later)])
    rebuild_visits(connection)

    def count_later(reader: Connection, period: Period) -> list[DayOfOrders]:
        save_orders(connection, [order(order_id=5003, checkout=None)])
        note_orders_read(connection, ALL)
        return count_orders(reader, period)

    monkeypatch.setattr("crolab.web.audit.count_orders", count_later)
    with psycopg.connect(settings.database_url.get_secret_value(), autocommit=True) as reader:
        report = load_audit(reader, settings, read_audit(HANGWELL))
    (account,) = [idea for idea in report.audit.ideas if idea.gain]
    assert account.finding.title == "Nobody can buy without an account"
    assert account.gain
    # One of two carts was left. It would be 0.58 x 0.18 more orders than these two in 14 days.
    assert account.gain.orders == pytest.approx(0.58 * 0.18 * 2 * 30.4375 / 14)
    assert report.read is None


@pytest.mark.integration
def test_a_desk_without_an_audit_does_not_speak_of_one(settings: Desk) -> None:
    without = settings.model_copy(update={"audit": None})
    with TestClient(create_app(without, now=lambda: NOON)) as client:
        assert client.get("/audit").status_code == 404
        assert "/audit" not in read(client.get("/").text).loads
