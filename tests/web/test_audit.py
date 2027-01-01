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
from PIL import Image
from psycopg import Connection

from crolab.audit_folder import AuditFolder, read_audit
from crolab.config import Desk
from crolab.contracts import HitName
from crolab.core.audit import build_audit
from crolab.core.counts import DayOfOrders, PathCount
from crolab.core.funnel import Step
from crolab.core.periods import Period
from crolab.core.rules import RULES
from crolab.core.trials import smallest_seen
from crolab.db.hits import rebuild_visits, save_hits
from crolab.db.orders import OrdersRead, count_orders, note_orders_read, save_orders
from crolab.findings import Finding, Findings, How
from crolab.folders import Picture
from crolab.web.app import create_app
from crolab.web.audit import AuditReport, load_audit, render_audit
from crolab.web.render import standalone_style
from tests.builders import CHECKOUT, NOON, hit, order
from tests.conftest import Database
from tests.core.builders import FOUR_WEEKS, checkout, facts, finding, orders, paths, product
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


@pytest.fixture
def picture(tmp_path: Path) -> Picture:
    path = tmp_path / "sold-out.jpg"
    Image.new("RGB", (412, 839)).save(path)
    return Picture(path, 412, 839)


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


def test_a_gap_is_shown_from_both_sides() -> None:
    page = read(render_audit(report_of(finding("opens-in-stock"), **SOLD_OUT_AT_FIRST)))
    assert page.rows[-3:] == [
        ["Visits that looked at a product", "Had something in the cart 5% 25%"],
        ["Low Tide", "1,000 of 10,000, likely 9.4 to 10.6%", "10.0%"],
        ["All others in stock", "2,000 of 10,000, likely 19.2 to 20.8%", "20.0%"],
    ]
    assert (
        "Something about opens-in-stock More orders a month 540 How sure 80% Days of" in page.text
    )
    # Those who began with Low Tide paid €30 for an order, and all together €50.
    said = "about 540 more orders a month (likely 470 to 620), or €16,000. What these products"
    assert said in page.text


def test_what_only_a_survey_knows_is_told_from_what_the_shop_shows() -> None:
    stops: list[dict[str, Any]] = [{"page": page, "amounts": []} for page in ("sign-in", "payment")]
    wants_an_account = report_of(
        finding("no-account-needed"),
        counts=(paths(1000, Step.CART), paths(100, Step.ORDER)),
        checkout=checkout(total="29.00", stops=stops),
    )
    text = read(render_audit(wants_an_account)).text
    # 1,000 x 58% x 18% ÷ 100 are 104% more than the 1,500 of these 28 days, at €50 each.
    assert "If it is the same here, about 1,700 orders a month, or €85,000. That is what" in text
    assert "If the gap closed" not in text
    assert "(likely" not in text


def test_a_test_comes_with_its_plan() -> None:
    known = finding("opens-in-stock", how=How.TEST, expect="More carts, because it is in stock.")
    unknown = finding("shown-to-scale", how=How.TEST, expect="More carts, because it is clear.")
    text = read(render_audit(report_of(known, unknown, **SOLD_OUT_AT_FIRST))).text
    with_a_gap, without = text.split("More carts, because it is in stock.")[1].split(
        "More carts, because it is clear."
    )
    # 500 orders of 10,000 visits, and half of the 500 that closing the gap would add.
    assert "Low Tide, every visit that looked at a product." in with_a_gap
    assert "How many of them ordered. So far 5.0%." in with_a_gap
    assert "A rise to 7.5%, which is 50% of what it could bring." in with_a_gap
    assert "2 weeks, unless it does harm before." in with_a_gap
    assert "Every visit that looked at a product." in without
    assert "How many of them had something in the cart. So far 15.0%." in without
    assert "of what it could bring" not in without
    assert "4 weeks, unless it does harm before." in without


def test_it_is_told_how_little_a_test_of_the_whole_shop_would_show() -> None:
    text = read(render_audit(report_of(finding("opens-in-stock"), **SOLD_OUT_AT_FIRST))).text
    # 1,500 of 20,000 visits order. In eight weeks both halves have 20,000 of them.
    assert smallest_seen(0.075, 20_000) == pytest.approx(0.0825, abs=1e-4)
    assert "can tell 10% more orders from chance, and it needs 8 weeks for that." in text


def test_the_page_begins_with_what_was_kept_and_what_was_not() -> None:
    each = (finding("opens-in-stock"), finding("no-code-asked-for"))
    wrong = report_of(*each, asks_for_a_code=True, **SOLD_OUT_AT_FIRST)
    text = read(render_audit(wrong)).text
    assert "Of 19 things that a shop should do, Hangwell does 16 and misses 2. The rest" in text
    folder = read_audit(HANGWELL)
    audit = build_audit(FOUR_WEEKS, folder.facts, folder.findings, list(TWO_PRINTS), [])
    text = read(render_audit(AuditReport("Hangwell", audit, folder, ALL))).text
    assert "Hangwell does 8 and misses 11, some of them for the same reason. Here is" in text


def test_every_rule_is_told_once_whatever_became_of_it() -> None:
    folder = read_audit(HANGWELL)
    audit = build_audit(FOUR_WEEKS, folder.facts, folder.findings, list(TWO_PRINTS), [])
    text = read(render_audit(AuditReport("Hangwell", audit, folder, ALL))).text
    assert {rule.key: text.count(f"{rule.demands}") for rule in RULES} == dict.fromkeys(
        (rule.key for rule in RULES), 1
    )


def test_what_nobody_could_look_at_is_not_called_fine() -> None:
    text = read(render_audit(report_of(barriers=None))).text
    fine, unseen = text.split("What is fine")[1].split("What nobody has looked at")
    assert "A machine finds nothing" not in fine
    assert "A machine finds nothing" in unseen


def test_a_picture_keeps_its_place_while_it_loads(picture: Picture) -> None:
    shown = finding(
        "opens-in-stock", photographs=[{"name": "sold-out", "shows": "Low Tide on a phone"}]
    )
    html = render_audit(report_of(shown, pictures={"sold-out": picture}, **SOLD_OUT_AT_FIRST))
    assert 'src="/audit/pictures/sold-out.jpg" width="412" height="839"' in html
    assert "Low Tide on a phone" in read(html).text


def test_the_file_for_the_client_has_the_pictures_in_it(picture: Picture) -> None:
    shown = finding(
        "opens-in-stock", photographs=[{"name": "sold-out", "shows": "Low Tide on a phone"}]
    )
    report = report_of(shown, pictures={"sold-out": picture}, **SOLD_OUT_AT_FIRST)
    loads = read(render_audit(report, style=standalone_style())).loads
    inside = [address for address in loads if not address.startswith("https://")]
    assert [address[:23] for address in inside] == [
        "data:font/woff2;base64,",
        "#idea-1",
        "data:image/jpeg;base64,",
    ]


def test_what_somebody_wrote_is_text_and_code_is_marked() -> None:
    html = render_audit(
        report_of(
            finding("opens-in-stock", why="A `<form>` & a <b>button</b>."),
            shop="<script>alert(1)</script>",
            also_seen=("`cart.liquid` is empty.",),
            **SOLD_OUT_AT_FIRST,
        )
    )
    assert "<script" not in html
    assert "A <code>&lt;form&gt;</code> &amp; a &lt;b&gt;button&lt;/b&gt;." in html
    assert "<code>cart.liquid</code> is empty." in html


def test_an_audit_that_may_lack_orders_says_so() -> None:
    complete = report_of(finding("opens-in-stock"), **SOLD_OUT_AT_FIRST)
    assert "may be missing" not in read(render_audit(complete)).text
    text = read(render_audit(replace(complete, read=None))).text
    assert "Some orders of these 4 weeks may be missing. The desk has not read any yet." in text


def test_a_shop_that_begins_today_has_an_audit_too() -> None:
    wrong = report_of(
        finding("opens-in-stock"), finding("no-code-asked-for"), counts=(), **SOLD_OUT_AT_FIRST
    )
    text = read(render_audit(wrong)).text
    assert text.count("Nobody can say yet. The shop") == 2
    assert "nan" not in text.lower().split()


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
    pictures = [address for address in page.loads if address.startswith("/audit/pictures/")]
    assert len(pictures) > 10
    for address in pictures:
        assert desk.get(address).headers["Content-Type"] == "image/jpeg"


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
