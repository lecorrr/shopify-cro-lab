"""How hits become visits, by the rule that Shopify has for its sessions."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg import Connection

from crolab.contracts import Device, Hit, HitName
from crolab.core.channels import Channel
from crolab.core.counts import PathCount, VisitCount
from crolab.core.funnel import Step
from crolab.core.periods import Period
from crolab.db.hits import (
    count_paths,
    count_visits,
    latest_hits,
    rebuild_visits,
    save_hits,
)
from crolab.db.orders import save_orders
from tests.builders import CHECKOUT, NOON, hit, order
from tests.conftest import Database

pytestmark = pytest.mark.integration

WEEK = Period(date(2026, 9, 7), 1)
LOOKED = VisitCount(NOON.date(), Device.PHONE, Channel.DIRECT, None, Step.VISIT, 1, Decimal(0))
BOUGHT = replace(LOOKED, furthest_step=Step.ORDER)


def visits(connection: Connection, hits: Sequence[Hit]) -> list[VisitCount]:
    save_hits(connection, hits)
    rebuild_visits(connection)
    return count_visits(connection, WEEK)


def completed(**changes: Any) -> Hit:
    return hit(HitName.CHECKOUT_COMPLETED, checkout=CHECKOUT, **changes)


def test_a_hit_that_comes_twice_is_saved_once(connection: Connection) -> None:
    first, second = hit(), hit()
    assert save_hits(connection, [first, second, first]) == 2
    assert save_hits(connection, [second, hit()]) == 1


@pytest.mark.parametrize(("silence", "expected"), [(29.99, 1), (30, 2)])
def test_half_an_hour_of_silence_ends_a_visit(
    connection: Connection, silence: float, expected: int
) -> None:
    (row,) = visits(connection, [hit(), hit(minutes=silence)])
    assert row == replace(LOOKED, visits=expected)


def test_midnight_ends_a_visit(connection: Connection) -> None:
    midnight = datetime(2026, 9, 9, tzinfo=UTC)
    rows = visits(connection, [hit(at=midnight - timedelta(seconds=1)), hit(at=midnight)])
    assert sorted((row.day.day, row.visits) for row in rows) == [(8, 1), (9, 1)]


def test_a_late_hit_can_join_two_visits(connection: Connection) -> None:
    (row,) = visits(connection, [hit(), hit(minutes=40)])
    assert row.visits == 2
    (row,) = visits(connection, [hit(minutes=20)])
    assert row.visits == 1


def test_two_visitors_at_the_same_time_are_two_visits(connection: Connection) -> None:
    (row,) = visits(connection, [hit(), hit(visitor="visitor-0002")])
    assert row.visits == 2


def test_a_visit_belongs_to_the_channel_that_brought_it(connection: Connection) -> None:
    (row,) = visits(
        connection,
        [
            hit(minutes=1, referrer="www.google.com"),
            hit(utm_source="instagram", utm_medium="paid_social"),
        ],
    )
    assert row.channel is Channel.PAID_SOCIAL


def test_a_visit_got_as_far_as_its_furthest_hit(connection: Connection) -> None:
    (row,) = visits(
        connection,
        [
            hit(HitName.PRODUCT_VIEWED),
            hit(HitName.PRODUCT_ADDED_TO_CART, minutes=1),
            hit(HitName.PRODUCT_VIEWED, minutes=2),
        ],
    )
    assert row.furthest_step is Step.CART


def test_the_country_is_the_one_of_the_address(connection: Connection) -> None:
    (row,) = visits(
        connection,
        [
            hit(HitName.CHECKOUT_STARTED, checkout=CHECKOUT),
            hit(
                HitName.CHECKOUT_ADDRESS_INFO_SUBMITTED, minutes=1, checkout=CHECKOUT, country="BE"
            ),
            hit(
                HitName.CHECKOUT_ADDRESS_INFO_SUBMITTED, minutes=2, checkout=CHECKOUT, country="NL"
            ),
        ],
    )
    assert row.country == "NL"


def test_what_a_visit_brought_in_is_what_shopify_says(connection: Connection) -> None:
    save_orders(connection, [order(subtotal=Decimal("59.90"))])
    (row,) = visits(connection, [completed(amount=9999)])
    assert row == replace(BOUGHT, revenue=Decimal("59.90"))


def test_a_reloaded_thank_you_page_is_not_a_second_order(connection: Connection) -> None:
    save_orders(connection, [order()])
    (row,) = visits(connection, [completed(), completed(minutes=1)])
    assert row == replace(BOUGHT, revenue=Decimal("59.90"))


def test_an_order_page_opened_again_days_later_is_not_a_second_order(
    connection: Connection,
) -> None:
    save_orders(connection, [order()])
    two_days, three_days = 2 * 24 * 60, 3 * 24 * 60
    rows = visits(
        connection,
        [
            completed(minutes=two_days),
            completed(),
            completed(minutes=three_days, visitor="visitor-0002"),
        ],
    )
    found = [(row.day.day, row.furthest_step, row.revenue) for row in rows]
    assert sorted(found) == [
        (9, Step.ORDER, Decimal("59.90")),
        (11, Step.VISIT, Decimal(0)),
        (12, Step.VISIT, Decimal(0)),
    ]


def test_a_flood_with_one_token_holds_nobody_up(database: Database, connection: Connection) -> None:
    flood = [completed(minutes=-seconds / 60) for seconds in range(20_000)]
    others = [order(order_id=number, checkout=f"other-{number}") for number in range(20_000)]
    with psycopg.connect(database.tests) as sender, psycopg.connect(database.owner) as owner:
        save_hits(sender, flood)
        save_orders(sender, others)
        # PostgreSQL does this by itself now and then. Here it finds many pages, and no row yet.
        owner.execute("ANALYZE hits, orders")
    connection.execute("SET statement_timeout = '5s'")
    rebuild_visits(connection)
    assert count_visits(connection, WEEK) == [BOUGHT]


@pytest.mark.parametrize("nothing", [{"is_test": True}, {"cancelled_at": NOON}])
def test_test_orders_and_cancelled_ones_bring_nothing(
    connection: Connection, nothing: dict[str, object]
) -> None:
    save_orders(connection, [order(**nothing)])
    (row,) = visits(connection, [completed()])
    assert row == BOUGHT


def test_a_checkout_may_end_in_two_orders(connection: Connection) -> None:
    save_orders(connection, [order(subtotal=Decimal(30)), order(order_id=2, subtotal=Decimal(5))])
    (row,) = visits(connection, [hit(), completed()])
    assert row == replace(BOUGHT, revenue=Decimal(35))


def test_visits_of_other_weeks_are_not_counted(connection: Connection) -> None:
    assert visits(connection, [hit(at=WEEK.start - timedelta(days=1)), hit(at=WEEK.end)]) == []


def test_a_visit_knows_the_product_it_opened_first_and_the_price_of_its_goods(
    connection: Connection,
) -> None:
    save_orders(connection, [order(subtotal=Decimal("99.90"))])
    save_hits(
        connection,
        [
            hit(HitName.PRODUCT_VIEWED, minutes=2, product="8102", amount=24.95),
            hit(HitName.PRODUCT_VIEWED, minutes=1, product="8101", amount=39.95),
            hit(HitName.PRODUCT_ADDED_TO_CART, product="8103", amount=59.95),
            hit(HitName.CHECKOUT_STARTED, minutes=3, checkout=CHECKOUT, amount=59.95),
            completed(minutes=4, amount=99.90, country="NL"),
            completed(minutes=5, country="NL"),
        ],
    )
    rebuild_visits(connection)
    goods, revenue = Decimal("99.90"), Decimal("99.90")
    assert count_paths(connection, WEEK) == [
        PathCount(Device.PHONE, 8101, goods, "NL", Step.ORDER, 1, revenue)
    ]


def test_visits_that_met_the_same_are_counted_together(connection: Connection) -> None:
    looked = [hit(HitName.PRODUCT_VIEWED, product="8101", visitor=f"visitor-{n}") for n in range(3)]
    later = [hit(at=WEEK.end + timedelta(minutes=n), visitor="visitor-0") for n in range(2)]
    save_hits(connection, [*looked, *later, hit(visitor="visitor-9")])
    rebuild_visits(connection)
    paths = count_paths(connection, WEEK)
    assert sorted((path.first_product or 0, path.furthest_step, path.visits) for path in paths) == [
        (0, Step.VISIT, 1),
        (8101, Step.PRODUCT, 3),
    ]


def test_the_latest_hits_come_first(connection: Connection) -> None:
    save_hits(connection, [hit(path="/first")])
    save_hits(connection, [hit(path="/second"), hit(path="/third", minutes=1)])
    assert [seen.path for seen in latest_hits(connection, 2)] == ["/third", "/second"]
