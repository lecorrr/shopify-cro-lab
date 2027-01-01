"""The truth is counted right, and the desk is told apart from it when it is wrong."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx2
import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import Connection
from pydantic import SecretStr

from crolab.config import Desk
from crolab.contracts import Version
from crolab.core.periods import Period
from crolab.refresh import refresh
from crolab.shopify.admin import AdminApi
from crolab.trials_folder import read_plans
from crolab.web.app import create_app
from lab.shopify.store import Line, NewOrder
from lab.shoppers import delivery
from lab.shoppers.baskets import Basket
from lab.shoppers.check import compare
from lab.shoppers.crowd import Visit, Visitor
from lab.shoppers.delivery import deliver
from lab.shoppers.footsteps import Footstep, Told, Walk
from lab.shoppers.history import Person, everybody
from lab.shoppers.mistakes import Customer, Wish
from lab.shoppers.storefront import Seen, Timetable
from lab.shoppers.truth import Kind, Truth, Way, count
from lab.shoppers.world import TODAY, Reached, Tags
from tests.conftest import Database
from tests.core.builders import plan
from tests.shopify.orders import credentials

MONDAY = date(2026, 6, 29)
EIGHT_WEEKS = Period(MONDAY, 8)
EVENING = datetime(2026, 7, 9, 23, 20, tzinfo=UTC)
CART = Told("cart_viewed", Reached.CART)
PAID = Told("payment_info_submitted", Reached.PAYMENT, {"country": "NL"})
THANKS = Told("checkout_completed", Reached.ORDER, {"country": "NL"})
ORDER = NewOrder(
    created_at="2026-07-09T23:30:00Z",
    updated_at="2026-07-10T12:00:00Z",
    cancelled_at=None,
    test=False,
    checkout_token="c" * 32,
    subtotal="24.95",
    delivery="5.95",
)


def person(*told: tuple[float, Told], order: NewOrder | None = None) -> Person:
    """Comes from a letter, and does this so many minutes after 23:20 UTC."""
    visitor = Visitor("visitor-0001", "phone", "NL", is_counted=True)
    basket = Basket((Line(811001, 1),))
    visit = Visit(
        visitor=visitor,
        customer=Customer("phone", "NL", has_account=False, wish=Wish.for_(basket)),
        at=EVENING,
        channel="Email",
        tags=Tags(source="newsletter", medium="email"),
        reached=max(each.reached for _, each in told),
        basket=basket,
        has_old_basket=False,
    )
    steps = [
        Footstep(EVENING + timedelta(minutes=minutes), "/", each, is_on_first_page=number == 0)
        for number, (minutes, each) in enumerate(told)
    ]
    return Person(visitor, [Walk(visit, steps, order)])


def truth_about(somebody: Person) -> Truth:
    return count([somebody], EIGHT_WEEKS, {})


def kinds(somebody: Person) -> list[tuple[int, str, str | None, int]]:
    visits = truth_about(somebody).visits
    return [(kind.day.day, kind.channel, kind.country, kind.reached) for kind in visits.elements()]


@pytest.mark.parametrize(
    ("minutes", "visits"),
    [
        (29.9, [(9, "Email", "NL", 7)]),
        (30, [(9, "Email", None, 3), (9, "Direct", "NL", 7)]),
        (40, [(9, "Email", None, 3), (10, "Direct", "NL", 7)]),
    ],
)
def test_half_an_hour_and_midnight_end_a_visit(
    minutes: float, visits: list[tuple[int, str, str | None, int]]
) -> None:
    assert kinds(person((0, CART), (minutes, PAID))) == visits


def test_midnight_ends_a_visit_in_the_middle_of_a_purchase() -> None:
    somebody = person((39, PAID), (41, THANKS), order=ORDER)
    assert kinds(somebody) == [(9, "Email", "NL", 7), (10, "Direct", "NL", 8)]
    truth = truth_about(somebody)
    second = Kind(date(2026, 7, 10), "phone", "Direct", "NL", 8)
    assert truth.money == {second: Decimal("24.95")}
    assert (truth.orders, truth.seen_orders, truth.everybody_who_bought) == (1, 1, 1)


def test_an_order_that_was_cancelled_is_no_money() -> None:
    cancelled = replace(ORDER, cancelled_at=ORDER.updated_at)
    truth = truth_about(person((0, PAID), (1, THANKS), order=cancelled))
    assert (truth.orders, truth.everybody_who_bought) == (0, 1)
    assert truth.goods + sum(truth.money.values()) == Decimal(0)


def test_a_way_has_the_print_that_was_opened_first_and_the_goods_of_its_checkout() -> None:
    opened = [
        (minute, Told("product_viewed", Reached.PRODUCT, {"product": product}))
        for minute, product in enumerate(["8110", "8101"])
    ]
    (way,) = truth_about(person(*opened, (2, CART), (3, PAID))).ways
    assert way == Way("phone", 8110, Decimal("24.95"), "NL", 7)
    (way,) = truth_about(person(*opened, (2, CART))).ways
    assert way == Way("phone", 8110, None, None, 3)
    (way,) = truth_about(person((0, CART))).ways
    assert way == Way("phone", None, None, None, 3)


OLD, NEW = Version.CONTROL, Version.TREATMENT
DAY = 24 * 60
# A Monday, and four days after the people of these tests have come for the first time.
TEST = {"button": plan(written=MONDAY, begins=date(2026, 7, 13), weeks=2)}


def told(version: Version, trial: str = "button") -> Told:
    return Told("trial_seen", details={"trial": trial, "version": version})


@pytest.mark.parametrize(
    ("steps", "took_part"),
    [
        # Before the version they had a cart, and that is no merit of the version.
        ([(4 * DAY, CART), (5 * DAY, told(NEW))], (NEW, False, 0)),
        ([(4 * DAY, told(NEW)), (5 * DAY, CART)], (NEW, True, 0)),
        ([(4 * DAY, told(OLD)), (5 * DAY, PAID), (5 * DAY + 1, THANKS)], (OLD, True, 24.95)),
        ([(4 * DAY, told(OLD)), (5 * DAY, told(NEW))], (None, False, 0)),
        # When the test was over, and when it had not begun.
        ([(17 * DAY, told(OLD)), (18 * DAY, CART)], (OLD, False, 0)),
        ([(3 * DAY, told(OLD)), (4 * DAY, CART)], None),
        ([(4 * DAY, told(OLD, "another")), (5 * DAY, CART)], None),
    ],
)
def test_somebody_takes_part_from_the_first_version_on_that_they_saw(
    steps: list[tuple[float, Told]], took_part: tuple[Version | None, bool, float] | None
) -> None:
    somebody = person(*steps, order=ORDER)
    seen = Seen("button", OLD)
    walks = [replace(walk, visit=replace(walk.visit, seen=seen)) for walk in somebody.walks]
    takers = count([replace(somebody, walks=walks)], EIGHT_WEEKS, TEST).takers
    found = [(taker.version, taker.had_a_cart, float(taker.spent)) for taker in takers.elements()]
    assert found == ([took_part] if took_part else [])


def desk_for(database: Database, oldest_hit_days: int) -> TestClient:
    settings = Desk(
        database_url=SecretStr(database.desk),
        shop_name="Hangwell",
        baseline_from=MONDAY,
        oldest_hit_days=oldest_hit_days,
    )
    return TestClient(create_app(settings, lambda: TODAY))


def people() -> Iterator[Person]:
    return everybody(Timetable(read_plans(Path("trials"))))


@pytest.mark.integration
@pytest.mark.usefixtures("quiet_shop")
def test_a_desk_that_takes_only_new_hits_says_so(client: TestClient, database: Database) -> None:
    with (
        desk_for(database, oldest_hit_days=7) as desk,
        pytest.raises(ValueError, match=r"the desk refuses hits: .*too long ago"),
    ):
        deliver(client, desk, people())


@pytest.mark.usefixtures("quiet_shop")
def test_a_delivery_that_is_cut_short_says_what_the_desk_had_saved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers = iter([httpx2.Response(200, json={"saved": 400, "repeated": 9, "refused": []})] * 3)

    def answer(request: httpx2.Request) -> httpx2.Response:
        return next(answers, None) or httpx2.Response(500, request=request)

    monkeypatch.setattr(delivery, "REQUESTS_AT_ONCE", 1)
    with (
        httpx2.Client(base_url="http://desk", transport=httpx2.MockTransport(answer)) as desk,
        pytest.raises(delivery.DeskGone, match=r"after it had saved 1200 hits: Server error '500"),
    ):
        deliver(desk, desk, people())


@pytest.mark.integration
@pytest.mark.usefixtures("quiet_shop")
def test_the_desk_counts_what_really_happened(
    client: TestClient, connection: Connection, database: Database
) -> None:
    client.auth = credentials()
    with desk_for(database, oldest_hit_days=400) as desk:
        first = deliver(client, desk, people())
        again = deliver(client, desk, people())
    assert again["saved"] == 0
    assert again["repeated"] == first["saved"] + first["repeated"]

    refresh(AdminApi(client), connection, EIGHT_WEEKS.start, TODAY, TODAY - timedelta(days=200))
    trials = read_plans(Path("trials"))
    truth = count(people(), EIGHT_WEEKS, trials)
    figures = compare(connection, EIGHT_WEEKS, trials, truth)
    assert [figure for figure in figures if not figure.is_equal] == []
    assert truth.orders > 40
    assert {taker.trial for taker in truth.takers} == set(trials)
    assert numbers_go_back(connection) == 0

    with psycopg.connect(database.owner, autocommit=True) as owner:
        owner.execute("DELETE FROM hits WHERE step = 8")
        owner.execute("REFRESH MATERIALIZED VIEW visits")
    figures = compare(connection, EIGHT_WEEKS, trials, truth)
    assert {figure.what.strip() for figure in figures if not figure.is_equal} == {
        "that the pixel saw",
        "that ordered",
        "paid in these visits",
        "kinds of visits with the right number and sum",
        "ways through the shop with the right number",
        "groups of them with the right numbers",
    }


def numbers_go_back(connection: Connection) -> int:
    """How often an order was placed before the one that has the number before."""
    row = connection.execute(
        "SELECT count(*) FROM (SELECT created_at < lag(created_at) OVER (ORDER BY order_id) AS back"
        " FROM orders) numbered WHERE back"
    ).fetchone()
    assert row is not None
    return int(row[0])
