from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from html.parser import HTMLParser
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import Connection

from crolab.config import Desk
from crolab.contracts import Device, HitName
from crolab.core.channels import Channel
from crolab.core.counts import DayOfOrders
from crolab.core.funnel import Step
from crolab.core.periods import Period
from crolab.db.hits import rebuild_visits, save_hits
from crolab.db.orders import OrdersRead, count_orders, note_orders_read, save_orders
from crolab.web.app import create_app
from crolab.web.render import Report, load_report, render_report, standalone_style
from tests.builders import CHECKOUT, NOON, hit, order
from tests.conftest import Database
from tests.core.builders import build, orders, visits

MONDAY = datetime(2026, 9, 7, tzinfo=UTC)
AFTERWARDS = datetime(2026, 10, 6, tzinfo=UTC)
ALL = OrdersRead(MONDAY, AFTERWARDS, AFTERWARDS)


@dataclass
class Page(HTMLParser):
    """What a reader reads, and what a browser has to load."""

    words: list[str] = field(default_factory=list)
    loads: list[str] = field(default_factory=list)
    inside: list[str] = field(default_factory=list)
    # Of every row of every table the texts of its cells.
    rows: list[list[str]] = field(default_factory=list)
    in_cell: bool = False

    def __post_init__(self) -> None:
        super().__init__()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.inside.append(tag)
        if tag == "tr":
            self.rows.append([])
        if tag in {"th", "td"}:
            self.rows[-1].append("")
            self.in_cell = True
        self.loads += [value or "" for name, value in attrs if name in {"href", "src", "style"}]

    def handle_endtag(self, tag: str) -> None:
        if tag in {"th", "td"}:
            self.in_cell = False

    def handle_data(self, data: str) -> None:
        if self.inside[-1:] == ["style"]:
            self.loads += re.findall(r"url\('(.{0,29})", data)
            self.inside.pop()
        else:
            self.words.append(data)
            if self.in_cell:
                self.rows[-1][-1] = " ".join(f"{self.rows[-1][-1]} {data}".split())

    def rows_of(self, name: str) -> list[list[str]]:
        return [row for row in self.rows if row[0] == name]

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.words).split())


def read(html: str) -> Page:
    page = Page()
    page.feed(html)
    return page


@pytest.fixture
def shop() -> Report:
    """Phones put a product into the cart half as often, and the Dutch stop before they pay."""
    computer: dict[str, Any] = {"device": Device.COMPUTER, "channel": Channel.EMAIL}
    baseline = build(
        visits(500),
        visits(400, Step.PRODUCT),
        visits(60, Step.DELIVERY, country="NL"),
        visits(40, Step.ORDER, country="NL", revenue=Decimal(2000)),
        visits(500, week=3, **computer),
        visits(300, Step.PRODUCT, week=3, **computer),
        visits(200, Step.ORDER, week=3, country="DE", revenue=Decimal(10_000), **computer),
        days=(orders(100, week=1, seen=40), orders(250, week=3, seen=200)),
    )
    return Report("Hangwell", baseline, ALL)


def test_the_page_opens_with_the_one_number(shop: Report) -> None:
    text = read(render_report(shop)).text
    assert "Baseline of Hangwell, 7 September to 4 October 2026" in text
    assert "120 of 1,000 visits end with an order" in text
    assert "Conversion rate 12.00% 4.00%, then 20.00%" in text
    assert "Average order €50.00" in text
    assert "Revenue €17,500 €5,000, then €12,500" in text
    assert "Carts left behind 20.0% 60.0%, then 0.0%" in text


def test_the_gaps_are_named_with_the_dearest_first(shop: Report) -> None:
    text = read(render_report(shop)).text
    found = r"(\w+: [a-z ]+) ([\d.]+%) do it, against ([\d.]+%) .*? (\+\d+%) orders at most"
    # Phones and the Dutch are the same 40 of 240 orders here.
    assert re.findall(found, text) == [
        ("Phones: starting to pay", "40.0%", "100.0%", "+25%"),
        ("Netherlands: starting to pay", "40.0%", "100.0%", "+25%"),
        ("Phones: putting a product into the cart", "20.0%", "40.0%", "+17%"),
    ]


def test_phones_stand_left_and_computers_right(shop: Report) -> None:
    figure, counts = read(render_report(shop)).rows_of("Had something in the cart")
    phone, computer = "100 of 500, likely 16.7 to 23.7%", "200 of 500, likely 35.8 to 44.4%"
    assert figure == [
        "Had something in the cart",
        "150",
        "300 of 2,000 visits",
        "20%",
        f"{phone} {computer}",
        "40%",
    ]
    assert counts == ["Had something in the cart", "300", "100", "200"]


def test_only_what_falls_behind_is_bold(shop: Report) -> None:
    html = render_report(shop)
    figure, counts = read(html).rows_of("Netherlands")
    assert figure[2::2] == ["100%", "40%", "100%"]
    assert counts == ["Netherlands", "100", "100", "40", "40"]
    assert re.findall(r'<td class="n"><strong>(\d+%)</strong>', html) == ["40%"]
    assert "against 100.0% in the other countries." in read(html).text


def test_a_channel_has_its_rate_and_its_money(shop: Report) -> None:
    figure, counts = read(render_report(shop)).rows_of("Email")
    likely = "17.6 to 22.6%"
    assert figure == [
        "Email",
        "1,000",
        "50%",
        f"200 of 1,000, likely {likely}",
        "20.0%",
        "€10.00",
    ]
    assert counts == ["Email", "1,000", "200", likely, "€10,000", "€10.00"]


def test_a_week_has_its_visits_from_the_pixel_and_its_orders_from_shopify(shop: Report) -> None:
    page = read(render_report(shop))
    assert page.rows_of("7 Sep") == [
        ["7 Sep", "1,000", "4.00%", "2.95 to 5.40%", "100", "€5,000", "40%"]
    ]
    assert page.rows_of("14 Sep") == [["14 Sep", "0", "n/a", "n/a", "0", "€0", "n/a"]]


def test_other_visits_are_told_from_other_behaviour(shop: Report) -> None:
    others = read(render_report(shop)).text
    assert "Conversion went from 4.00% in the first 2 weeks to 20.00% in the last 2." in others
    assert "+16.00 points come from who visited. Email brought 100% of the visits" in others
    assert "+0.00 points come from what the same kinds of visits did, which is within" in others

    baseline = build(
        visits(900, week=1),
        visits(100, Step.ORDER, week=1),
        visits(980, week=3),
        visits(20, Step.ORDER, week=3),
    )
    broken = read(render_report(Report("Hangwell", baseline, ALL))).text
    assert "+0.00 points come from who visited." in broken
    assert "−8.00 points come from what the same kinds of visits did, which is more than" in broken


def test_the_two_sources_are_kept_apart(shop: Report) -> None:
    text = read(render_report(shop)).text
    assert "It saw 240 of the 350 orders, 69%." in text


@pytest.mark.parametrize(
    ("known", "notice"),
    [
        (None, "The desk has not read any yet."),
        # Two runs that did not come to their end. The second was already past the four weeks, and
        # those of them that changed again after it are still to come.
        (
            OrdersRead(MONDAY, NOON, complete_until=MONDAY),
            "between 7 September 2026, 00:00 UTC and 9 September 2026, 12:00 UTC.",
        ),
        (
            OrdersRead(MONDAY, AFTERWARDS, complete_until=NOON),
            "between 7 September 2026, 00:00 UTC and 6 October 2026, 00:00 UTC.",
        ),
        (
            OrdersRead(NOON, NOON, complete_until=AFTERWARDS),
            "between 9 September 2026, 12:00 UTC and 6 October 2026, 00:00 UTC.",
        ),
        (ALL, None),
        # Nobody ordered anything since.
        (OrdersRead(MONDAY, NOON, complete_until=AFTERWARDS), None),
    ],
)
def test_a_page_without_all_of_its_orders_says_so(
    shop: Report, known: OrdersRead | None, notice: str | None
) -> None:
    text = read(render_report(Report("Hangwell", shop.baseline, known))).text
    assert ("Some orders of these 4 weeks may be missing." in text) == (notice is not None)
    assert notice is None or notice in text


def test_a_shop_that_begins_today_has_a_page_too() -> None:
    text = read(render_report(Report("Hangwell", build(), None))).text
    assert "No visits yet" in text
    assert "Where to look first" not in text
    assert "nan" not in text.lower()


def test_the_name_of_a_shop_is_not_a_part_of_the_page() -> None:
    html = render_report(Report("<script>alert(1)</script>", build(), None))
    assert "<script" not in html


def test_the_file_for_the_client_needs_nothing_but_itself(shop: Report) -> None:
    page = read(render_report(shop, style=standalone_style()))
    assert page.loads == ["data:font/woff2;base64,d09GMg"]
    assert "Live hits" not in page.text


@pytest.fixture
def settings(database: Database) -> Desk:
    return Desk(
        database_url=database.desk,  # type: ignore[arg-type]
        shop_name="Hangwell",
        baseline_from=date(2026, 9, 7),
        baseline_weeks=2,
    )


@pytest.fixture
def desk(settings: Desk) -> Iterator[TestClient]:
    with TestClient(create_app(settings, now=lambda: NOON)) as client:
        yield client


@pytest.mark.integration
def test_the_desk_shows_what_was_saved(desk: TestClient, connection: Connection) -> None:
    bought = [hit(), hit(HitName.CHECKOUT_COMPLETED, minutes=2, checkout=CHECKOUT)]
    save_hits(connection, [*bought, *(hit(visitor=f"visitor-{n:04}") for n in range(2, 6))])
    save_orders(connection, [order(), order(order_id=5002, checkout="refused-tracking")])
    rebuild_visits(connection)
    response = desk.get("/")
    page = read(response.text)
    assert "200 of 1,000 visits end with an order" in page.text
    assert "It saw 1 of the 2 orders, 50%." in page.text
    # The browser refuses whatever is written into the page itself, see the headers.
    assert "style-src 'self'" in response.headers["Content-Security-Policy"]
    assert page.loads == ["/static/icon.svg", "/static/desk.css", "/", "/live"]


@pytest.mark.integration
def test_a_refresh_in_the_middle_of_a_report_does_not_show_in_it(
    settings: Desk, connection: Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It would have the orders of after, and the visits of before."""

    def count_later(reader: Connection, period: Period) -> list[DayOfOrders]:
        save_orders(connection, [order()])
        note_orders_read(connection, ALL)
        return count_orders(reader, period)

    monkeypatch.setattr("crolab.web.render.count_orders", count_later)
    with psycopg.connect(settings.database_url.get_secret_value(), autocommit=True) as reader:
        report = load_report(reader, settings)
    assert report.baseline.whole.sales.orders == 0
    assert report.read is None


@pytest.mark.integration
def test_live_hits_come_with_the_newest_first(desk: TestClient, connection: Connection) -> None:
    assert "Nothing has arrived yet." in read(desk.get("/live").text).text
    save_hits(connection, [hit(path="/first")])
    save_hits(connection, [hit(path="/second", utm_medium="email")])
    text = read(desk.get("/live").text).text
    assert text.index("/second") < text.index("/first")
    assert "Email" in text
