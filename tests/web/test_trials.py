"""What the page of the A/B tests says, and when it says nothing."""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from psycopg import Connection

from crolab.config import Desk
from crolab.contracts import Device, HitName, Version
from crolab.core.counts import Sales, VersionCount
from crolab.core.outcomes import Look, Outcome, Trouble, judge
from crolab.db.hits import rebuild_visits, save_hits
from crolab.db.orders import OrdersRead, note_orders_read, save_orders
from crolab.db.trials import count_versions
from crolab.folders import Picture
from crolab.trials_folder import PlannedTrial
from crolab.web.app import create_app
from crolab.web.render import standalone_style
from crolab.web.trials import TrialsReport, Tried, load_trials, render_trials
from tests.builders import NOON, hit, order
from tests.conftest import Database
from tests.core.builders import MONDAY, group, look, plan
from tests.web.reading import Page, read

ROOT = Path(__file__).parents[2]
READ = OrdersRead(NOON - timedelta(days=9), NOON, NOON)
SALES = Sales(orders=1000, seen_by_pixel=500, subtotal=Decimal(60_000))

NOBODY = look(group(0, of=0, carts=0), group(0, of=0, carts=0))
SAME = look(group(210), group(212))
BETTER = look(group(210), group(270))
WORSE = look(group(210), group(150))
FEWER_CARTS = look(group(210, carts=900), group(215, carts=700))
UNEVEN = look(group(210, of=7200), group(270, of=6700))
FEW_AND_UNEVEN = look(group(6, of=200, carts=24), group(3, of=100, carts=12))


@pytest.fixture(scope="module")
def pictures(tmp_path_factory: pytest.TempPathFactory) -> dict[Version, Picture]:
    folder = tmp_path_factory.mktemp("low-button")
    for version in Version:
        Image.new("RGB", (390, 844)).save(folder / f"{version}.jpg")
    return {version: Picture(folder / f"{version}.jpg", 390, 844) for version in Version}


class Reports:
    """Writes the report of tests that have gone as somebody says."""

    def __init__(self, pictures: dict[Version, Picture]) -> None:
        self._pictures = pictures

    def page(self, *tried: Tried, style: str | None = None) -> str:
        return render_trials(TrialsReport("Hangwell", tried, READ), style=style)

    def read(self, *tried: Tried) -> Page:
        return read(self.page(*tried))

    def one(self, mondays: Sequence[Look], so_far: Look | None = None, **changes: Any) -> Tried:
        trial = PlannedTrial("low-button", plan(**changes), self._pictures)
        return Tried(trial, judge(trial.plan, mondays, so_far or mondays[-1]), SALES)


@pytest.fixture
def reports(pictures: dict[Version, Picture]) -> Reports:
    return Reports(pictures)


def test_every_test_is_told_in_a_line(reports: Reports) -> None:
    page = reports.read(
        reports.one([BETTER] * 4, device=Device.PHONE),
        reports.one([SAME, FEWER_CARTS], after={"stopped": MONDAY + timedelta(weeks=2)}),
        reports.one([SAME] * 4),
        reports.one([], NOBODY),
    )
    assert "4 tests: 1 won, 1 lost, 1 undecided, 1 planned" in page.text
    title = "A button that is higher up"
    assert page.rows[1:5] == [
        ["1", title, "Phones 7 Sep to 4 Oct", "", "Orders +29% +7.7% to +54%", "Won"],
        ["2", title, "Everybody 7 Sep to 20 Sep", "", "Carts −22% −29% to −15%", "Lost"],
        ["3", title, "Everybody 7 Sep to 4 Oct", "", "Orders +1.0% −16% to +22%", "Undecided"],
        ["4", title, "Everybody 7 Sep to 4 Oct", "", "", "Planned"],
    ]


def test_a_test_that_was_won_says_by_how_much_and_what_that_brings(reports: Reports) -> None:
    live = {"live": MONDAY + timedelta(weeks=4)}
    page = reports.read(reports.one([SAME, SAME, SAME, BETTER], after=live))
    assert "the new version 3.86% ordered, and of the others 3.00%. That is +29%" in page.text
    assert "and the true change is likely between +7.7% and +54%." in page.text
    assert page.rows_of("Visitors") == [["Visitors", "7,000", "7,000", "", ""]]
    assert page.rows_of("Ordered") == [["Ordered", "3.00%", "3.86%", "", "+29% +7.7% to +54%"]]
    spent = "Revenue per buyer"
    assert page.rows_of(spent) == [[spent, "€60.00", "€60.00", "", "+0.0% +0.0% to +0.0%"]]
    # As worked out in tests/core/test_gains.py.
    assert "about 260 more orders a month (likely 70 to 490), or €16,000." in page.text
    assert "What follows Keep it. That was on 5 October 2026." in page.text


def test_old_and_new_are_told_apart(reports: Reports) -> None:
    unlike = look(group(210, of=6900), group(270, of=7050, each=70))
    won = reports.one([unlike] * 4, decides="revenue", title="A <b>low</b> button")
    html, page = reports.page(won), reports.read(won)
    assert "took in €2.68 from each visitor with the new version, and €1.83 from" in page.text
    assert page.rows_of("Visitors") == [["Visitors", "6,900", "7,050", "", ""]]
    assert page.rows_of("Ordered")[0][1:3] == ["3.04%", "3.83%"]
    assert page.rows_of("Revenue per buyer")[0][1:3] == ["€60.00", "€70.00"]
    assert page.rows_of("Revenue per visitor")[0][1:3] == ["€1.83", "€2.68"]
    assert "6,900 visitors saw the old version and 7,050 the new one, which is as" in page.text
    captions = re.findall(r'low-button/(\w+)\.jpg"[^>]*>\s*<figcaption>([^<]+)<', html)
    assert captions == [("control", "The shop as it was"), ("treatment", "The new version")]
    assert html.count("A &lt;b&gt;low&lt;/b&gt; button") == 2
    assert "<b>low</b>" not in html


def test_the_row_that_decides_is_marked_and_every_change_has_a_dot(reports: Reports) -> None:
    week = {"stopped": MONDAY + timedelta(weeks=1)}
    for decides, harmed in (("revenue", "Had something in the cart"), ("cart", "Ordered")):
        first_week = FEWER_CARTS if decides == "revenue" else look(group(210), group(110))
        html = reports.page(reports.one([first_week], decides=decides, after=week))
        assert re.findall(r'class="decides">\s*<th scope="row">([^<]+)', html) == [harmed]
        # One among all tests, and one in each of the four rows.
        assert html.count('<circle class="dot') == 5


def test_what_was_won_by_carts_says_nothing_of_orders(reports: Reports) -> None:
    more_carts = look(group(210), group(215, carts=1000))
    text = reports.read(reports.one([more_carts] * 4, decides="cart")).text
    assert "14.29% had something in the cart, and of the others 11.43%. That is +25%" in text
    assert "more orders a month (likely" not in text


def test_what_was_lost_promises_nothing(reports: Reports) -> None:
    text = reports.read(reports.one([SAME, SAME, SAME, WORSE])).text
    assert "That is −29%" in text
    assert "more orders a month (likely" not in text
    assert "What follows Drop it." in text


def test_a_test_that_did_harm_says_when_and_what_nobody_will_know(reports: Reports) -> None:
    stopped = {"stopped": MONDAY + timedelta(weeks=2)}
    page = reports.read(reports.one([SAME, FEWER_CARTS], decides="revenue", after=stopped))
    text = page.text
    assert (
        "After 2 weeks the new version had done harm. Of the visitors with the new version 10.00%"
        " had something in the cart, and of the others 12.86%. Chance makes so large a gap less"
        " than once in a thousand times. So the test was stopped on 21 September 2026" in text
    )
    assert "decided by revenue. By its last day that had changed by +2.4%, likely" in text
    assert "What follows Drop it." in text
    assert "Last day 20 September 2026" in text
    assert "On each of these Mondays somebody looked for harm, and for nothing else." in text
    assert page.rows[-1] == ["2 weeks", "", "−22% −29% to −15%"]


def test_harm_to_what_was_to_decide_leaves_nothing_open(reports: Reports) -> None:
    fewer_orders = look(group(210), group(110))
    text = reports.read(reports.one([fewer_orders, SAME, SAME, SAME])).text
    assert "After 1 week the new version had done harm." in text
    assert "It was to be decided by" not in text


def test_harm_is_told_as_it_was_when_it_was_first_seen(reports: Reports) -> None:
    fewer_still = look(group(210, carts=900), group(210, carts=600))
    text = reports.read(reports.one([SAME, FEWER_CARTS, fewer_still, SAME])).text
    assert (
        "After 2 weeks the new version had done harm. Of the visitors with the new version 10.0"
        in text
    )


def test_what_was_done_about_an_odd_result_is_told_whatever_it_is(reports: Reports) -> None:
    week = MONDAY + timedelta(weeks=1)
    for first_week in (FEWER_CARTS, SAME):
        after = {"stopped": week, "note": "We found no fault in `hung-print`."}
        page = reports.page(reports.one([first_week], after=after))
        assert "We found no fault in <code>hung-print</code>." in page
        assert read(page).text.count("What we did then") == 1
    assert "What we did then" not in reports.read(reports.one([FEWER_CARTS])).text


def test_an_undecided_test_says_what_it_could_have_seen(reports: Reports) -> None:
    text = reports.read(reports.one([SAME] * 4)).text
    assert "So it may have helped or harmed. A rise of 31% is seen in four tests of five" in text
    assert "What follows Drop it too." in text


def test_the_halves_are_told_and_who_saw_both(reports: Reports) -> None:
    text = reports.read(reports.one([BETTER] * 4)).text
    assert "7,000 visitors saw the old version and 7,000 the new one, which is as even" in text
    assert "20 more saw both, and count for neither." in text


def test_after_the_end_it_shows_how_each_week_looked(reports: Reports) -> None:
    page = reports.read(reports.one([WORSE, SAME, BETTER, BETTER]))
    assert [row[0] for row in page.rows[-4:]] == ["1 week", "2 weeks", "3 weeks", "4 weeks"]
    assert page.rows[-4][2] == "−29% −42% to −12%"
    assert page.rows[-1][2] == "+29% +7.7% to +54%"
    assert "Nobody acted on this before the end." in page.text


def test_no_axis_shows_a_fall_by_more_than_everything(reports: Reports) -> None:
    usual = reports.read(reports.one([SAME] * 4)).text
    assert "Orders until then −30% 0 +30%" in usual
    rare = look(group(8), group(20))
    assert "Orders until then 0 +470%" in reports.read(reports.one([rare] * 4)).text


@pytest.mark.parametrize("so_far", [BETTER, FEWER_CARTS])
def test_as_long_as_it_runs_nobody_learns_who_is_ahead(reports: Reports, so_far: Look) -> None:
    page = reports.read(reports.one([SAME, SAME], so_far))
    assert "1 test: running" in page.text
    assert "Nobody knows it yet. It is read once, after 4 October 2026" in page.text
    assert "checks every Monday whether it does harm, and so far it does not." in page.text
    assert "Visitors 14,000" in page.text
    for told in ("3.86%", "+29%", "10.00%", "−22%", "Keep it.", "Drop it.", "Ordered"):
        assert told not in page.text


def test_a_stopped_test_waits_for_its_orders_too(reports: Reports) -> None:
    stopped = {"stopped": MONDAY + timedelta(weeks=2)}
    text = reports.read(reports.one([SAME], after=stopped)).text
    assert "Nobody knows it yet. It is read once, after 20 September 2026" in text


def test_before_its_first_monday_nobody_has_looked_for_harm(reports: Reports) -> None:
    text = reports.read(reports.one([], SAME)).text
    assert "checks every Monday whether it does harm. " in text
    assert "So far the desk knows those that last changed between 31 August 2026, 12:00" in text


def test_a_test_that_does_harm_or_is_not_fair_should_be_stopped(reports: Reports) -> None:
    harm = reports.read(reports.one([SAME, FEWER_CARTS])).text
    assert "It should be stopped. After 2 weeks the new version had done harm." in harm
    uneven = reports.read(reports.one([UNEVEN])).text
    assert "It should be stopped. After 1 week 7,200 visitors had seen the old version" in uneven
    assert "and 6,700 the new one. Chance makes such a difference less than once" in uneven
    assert "which is as even as chance makes it" not in uneven


def test_halves_that_are_uneven_between_two_mondays_may_still_get_even(reports: Reports) -> None:
    text = reports.read(reports.one([SAME], UNEVEN)).text
    assert "Nobody knows it yet." in text
    assert "7,200 visitors saw the old version and 6,700 the new one. Chance makes such a" in text
    assert "if it is still there on Monday, the test is worth nothing." in text
    assert "which is as even as chance makes it" not in text


def test_halves_that_were_uneven_once_are_told_as_they_were_then(reports: Reports) -> None:
    text = reports.read(reports.one([FEW_AND_UNEVEN, SAME, SAME, SAME])).text
    assert "After 1 week 200 visitors had seen the old version and 100 the new one." in text
    assert "7,000" not in text


def test_a_test_that_nobody_sees_is_noticed_on_its_first_monday(reports: Reports) -> None:
    text = reports.read(reports.one([NOBODY])).text
    assert "1 test: running" in text
    assert "Something is wrong. 1 week is over, and nobody who was counted has seen" in text
    assert "the name of this test has to be low-button ." in text
    assert "so far it does not" not in text


@pytest.mark.parametrize(
    ("mondays", "after", "why"),
    [
        ([UNEVEN] * 4, {}, "So something else has sorted them, and nothing that they did"),
        (
            [SAME],
            {"stopped": MONDAY + timedelta(weeks=1)},
            "it did no harm, as far as anybody can tell",
        ),
        ([NOBODY] * 4, {}, "Nobody who was counted has seen either version."),
    ],
)
def test_nothing_follows_from_a_test_that_is_worth_nothing(
    reports: Reports, mondays: list[Look], after: dict[str, Any], why: str
) -> None:
    page = reports.read(reports.one(mondays, after=after))
    assert "1 test: invalid" in page.text
    assert why in page.text
    assert "What follows" not in page.text
    assert not page.rows_of("Ordered")


def test_a_version_that_went_live_stays_so_whatever_is_cancelled_later(reports: Reports) -> None:
    live = {"live": MONDAY + timedelta(weeks=4)}
    text = reports.read(reports.one([SAME] * 4, after=live)).text
    assert "1 test: undecided" in text
    assert "What followed The shop has had the new version since 5 October 2026." in text
    assert "By the orders as they stand today the test was not won." in text
    assert "Drop it too." not in text


def test_where_nobody_bought_before_there_is_no_change_to_show(reports: Reports) -> None:
    first_buyers = look(group(0), group(30))
    page = reports.read(reports.one([first_buyers] * 4))
    assert page.rows_of("1")[0][4:] == ["", "Undecided"]
    assert "0.43% ordered, and of the others 0.00%." in page.text
    assert page.rows_of("Ordered") == [["Ordered", "0.00%", "0.43%", "", ""]]
    assert "What follows Drop it too." in page.text
    assert "None" not in page.text


def test_what_somebody_wrote_is_text_and_code_is_marked(reports: Reports) -> None:
    html = reports.page(reports.one([SAME] * 4, why="A `<form>` & a <b>button</b>."))
    assert "A <code>&lt;form&gt;</code> &amp; a &lt;b&gt;button&lt;/b&gt;." in html


def test_the_file_for_the_client_has_the_pictures_in_it(reports: Reports) -> None:
    one = reports.one([SAME] * 4)
    assert 'src="/tests/low-button/treatment.jpg" width="390" height="844"' in reports.page(one)
    loads = read(reports.page(one, style=standalone_style())).loads
    assert [address[:23] for address in loads] == [
        "data:font/woff2;base64,",
        "#low-button",
        "data:image/jpeg;base64,",
        "data:image/jpeg;base64,",
    ]


@pytest.fixture
def settings(database: Database) -> Desk:
    return Desk(
        database_url=database.desk,  # type: ignore[arg-type]
        shop_name="Hangwell",
        note="Hangwell is invented.",
        baseline_from=date(2026, 6, 29),
        audit=ROOT / "audit",
        trials=ROOT / "trials",
    )


def saw(version: Version, visitor: int, day: int, device: Device = Device.PHONE) -> Any:
    changes = {"trial": "low-button", "version": version, "device": device}
    who = f"visitor-{visitor:04}"
    return hit(HitName.TRIAL_SEEN, minutes=day * 24 * 60, visitor=who, **changes)


@pytest.fixture
def two_weeks(connection: Connection, pictures: dict[Version, Picture]) -> PlannedTrial:
    """Two visitors in the first of them and one in the second."""
    old, new = Version.CONTROL, Version.TREATMENT
    save_hits(connection, [saw(old, 1, 0), saw(new, 2, 0), saw(new, 3, 7)])
    rebuild_visits(connection)
    return PlannedTrial("low-button", plan(weeks=2), pictures)


def load(settings: Desk, trial: PlannedTrial) -> Tried:
    with psycopg.connect(settings.database_url.get_secret_value(), autocommit=True) as reader:
        (tried,) = load_trials(reader, settings, [trial]).tried
    return tried


@pytest.mark.integration
@pytest.mark.parametrize(
    ("complete_until", "visitors"),
    [
        (None, []),
        (datetime.fromisoformat("2026-09-13T23:59Z"), []),
        (datetime.fromisoformat("2026-09-14T00:00Z"), [2]),
        (datetime.fromisoformat("2026-09-21T00:00Z"), [2, 3]),
    ],
)
def test_a_monday_is_known_when_every_order_before_it_was_read(
    settings: Desk,
    connection: Connection,
    two_weeks: PlannedTrial,
    complete_until: datetime | None,
    visitors: list[int],
) -> None:
    if complete_until:
        since = READ.since
        note_orders_read(connection, OrdersRead(since, complete_until, complete_until))
    result = load(settings, two_weeks).result
    assert [look.visitors for look in result.mondays] == visitors
    assert result.so_far.visitors == 3
    is_over = len(visitors) == 2
    assert result.outcome is (Outcome.UNDECIDED if is_over else Outcome.RUNNING)


@pytest.mark.integration
def test_a_test_on_phones_counts_only_phones(
    settings: Desk, connection: Connection, pictures: dict[Version, Picture]
) -> None:
    save_hits(connection, [saw(Version.CONTROL, 1, 0), saw(Version.CONTROL, 2, 0, Device.COMPUTER)])
    rebuild_visits(connection)
    for device, visitors in ((Device.PHONE, 1), (None, 2)):
        trial = PlannedTrial("low-button", plan(device=device), pictures)
        assert load(settings, trial).result.so_far.visitors == visitors


@pytest.mark.integration
def test_nothing_counts_from_the_day_on_which_a_test_was_stopped(
    settings: Desk, connection: Connection, two_weeks: PlannedTrial
) -> None:
    next_monday = MONDAY + timedelta(weeks=1)
    stopped = replace(two_weeks, plan=plan(after={"stopped": next_monday}))
    in_each_week = [order(order_id=n, created_at=NOON + timedelta(weeks=n)) for n in range(2)]
    save_orders(connection, in_each_week)
    tried = load(settings, stopped)
    assert (tried.result.outcome, tried.result.so_far.visitors) == (Outcome.RUNNING, 2)
    weeks_later = NOON + timedelta(weeks=5)
    note_orders_read(connection, OrdersRead(READ.since, weeks_later, weeks_later))
    tried = load(settings, stopped)
    assert [look.visitors for look in tried.result.mondays] == [2]
    assert tried.result.trouble is Trouble.STOPPED
    assert tried.sales.orders == 1


@pytest.mark.integration
def test_nobody_waits_for_orders_that_shopify_no_longer_shows(
    settings: Desk, connection: Connection, two_weeks: PlannedTrial
) -> None:
    woke_up = NOON + timedelta(days=90)
    note_orders_read(connection, OrdersRead(NOON, woke_up, woke_up))
    with psycopg.connect(settings.database_url.get_secret_value(), autocommit=True) as reader:
        report = load_trials(reader, settings, [two_weeks])
    (tried,) = report.tried
    assert (tried.result.outcome, tried.result.trouble) == (Outcome.VOID, Trouble.FORGOTTEN)
    text = read(render_trials(report)).text
    assert "1 test: invalid" in text
    assert "The desk has every order only since 9 September 2026, 12:00 UTC, and this" in text
    assert "Is it fair?" not in text


@pytest.mark.integration
def test_every_week_is_counted_as_of_one_moment(
    settings: Desk,
    connection: Connection,
    two_weeks: PlannedTrial,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    note_orders_read(connection, OrdersRead(READ.since, NOON, NOON + timedelta(weeks=4)))

    def count_later(
        reader: Connection, trial: str, start: datetime, end: datetime
    ) -> list[VersionCount]:
        save_hits(connection, [saw(Version.CONTROL, 9, 0)])
        rebuild_visits(connection)
        return count_versions(reader, trial, start, end)

    monkeypatch.setattr("crolab.web.trials.count_versions", count_later)
    assert [look.visitors for look in load(settings, two_weeks).result.mondays] == [2, 3]


@pytest.fixture
def desk(settings: Desk) -> Iterator[TestClient]:
    with TestClient(create_app(settings, now=lambda: NOON)) as client:
        yield client


@pytest.mark.integration
def test_the_desk_shows_the_tests_of_its_folder_and_nothing_else_of_it(desk: TestClient) -> None:
    page = read(desk.get("/tests").text)
    assert "3 tests: 3 planned" in page.text
    assert "Hangwell is invented." in page.text
    assert page.loads[2:6] == ["/", "/audit", "/tests", "/live"]
    pictures = [address for address in page.loads if address.endswith(".jpg")]
    assert len(pictures) == 6
    for address in pictures:
        assert desk.get(address).headers["Content-Type"] == "image/jpeg"
    folder = "/tests/button-below-price"
    assert desk.get(f"{folder}/plan.toml").status_code == 404
    assert desk.get(f"{folder}/plan.jpg").status_code == 422
    assert desk.get("/tests/another/control.jpg").status_code == 404


@pytest.mark.integration
def test_a_desk_without_tests_does_not_speak_of_them(settings: Desk) -> None:
    without = settings.model_copy(update={"trials": None})
    with TestClient(create_app(without, now=lambda: NOON)) as client:
        assert client.get("/tests").status_code == 404
        assert "/tests" not in read(client.get("/").text).loads
