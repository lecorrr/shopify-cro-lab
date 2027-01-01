"""Who takes part in an A/B test, and what they did in it."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from psycopg import Connection

from crolab.contracts import Device, Hit, HitName, Version
from crolab.core.counts import VersionCount
from crolab.core.periods import Period
from crolab.db.hits import rebuild_visits, save_hits
from crolab.db.orders import save_orders
from crolab.db.trials import count_versions
from tests.builders import NOON, hit, order

pytestmark = pytest.mark.integration

WEEK = Period(date(2026, 9, 7), 1)
DAY = 24 * 60
OLD, NEW = Version.CONTROL, Version.TREATMENT


def saw(version: Version, *, minutes: float = 0, **changes: Any) -> Hit:
    seen: dict[str, Any] = {"trial": "low-button", "version": version}
    return hit(HitName.TRIAL_SEEN, minutes=minutes, **(seen | changes))


def bought(number: int, *, minutes: float = 0, **changes: Any) -> Hit:
    checkout = f"checkout-{number:04}"
    return hit(HitName.CHECKOUT_COMPLETED, minutes=minutes, checkout=checkout, **changes)


def paid(number: int, euros: str) -> dict[str, Any]:
    return {
        "order_id": number,
        "checkout": f"checkout-{number:04}",
        "subtotal": Decimal(euros),
    }


def counts(connection: Connection, hits: Sequence[Hit]) -> list[VersionCount]:
    save_hits(connection, hits)
    rebuild_visits(connection)
    found = count_versions(connection, "low-button", WEEK.start, WEEK.end)
    return sorted(found, key=lambda count: (count.device, count.version or ""))


def group(version: Version | None, visitors: int = 1, **did: Any) -> VersionCount:
    nothing: dict[str, Any] = {"carts": 0, "buyers": 0, "revenue": Decimal(0)}
    nothing["squares"] = Decimal(0)
    return VersionCount(Device.PHONE, version, visitors, **(nothing | did))


def test_everybody_counts_once_with_all_they_did_since_they_saw_it(connection: Connection) -> None:
    save_orders(connection, [order(**paid(1, "30")), order(**paid(2, "50"))])
    found = counts(
        connection,
        [
            saw(NEW),
            bought(1, minutes=5),
            # Came back a day later by a link to the cart, and saw no product.
            hit(HitName.CART_VIEWED, minutes=DAY, quantity=1),
            bought(2, minutes=DAY + 5),
            saw(NEW, minutes=2 * DAY),
        ],
    )
    assert found == [
        group(NEW, carts=1, buyers=1, revenue=Decimal(80), squares=Decimal(80) ** 2),
    ]


def test_what_they_did_before_they_saw_it_does_not_count(connection: Connection) -> None:
    save_orders(connection, [order(**paid(1, "30"))])
    found = counts(connection, [bought(1, minutes=-DAY), saw(OLD)])
    assert found == [group(OLD)]


def test_each_version_has_its_own_visitors_and_each_device_too(connection: Connection) -> None:
    save_orders(connection, [order(**paid(1, "30")), order(**paid(2, "50"))])
    a, b, c, d = (f"visitor-{letter}" for letter in "abcd")
    found = counts(
        connection,
        [
            saw(OLD, visitor=a),
            hit(HitName.PRODUCT_VIEWED, visitor=a, product="8101"),
            saw(OLD, visitor=b),
            hit(HitName.PRODUCT_ADDED_TO_CART, visitor=b),
            saw(NEW, visitor=c),
            bought(1, minutes=5, visitor=c),
            saw(OLD, visitor=d, device=Device.COMPUTER),
            bought(2, minutes=5, visitor=d, device=Device.COMPUTER),
            hit(visitor="saw-neither"),
        ],
    )
    assert found == [
        VersionCount(Device.COMPUTER, OLD, 1, 1, 1, Decimal(50), Decimal(2500)),
        group(OLD, 2, carts=1),
        group(NEW, carts=1, buyers=1, revenue=Decimal(30), squares=Decimal(900)),
    ]


def test_the_first_visit_says_on_which_device_they_take_part(connection: Connection) -> None:
    """A phone can ask for the pages of a computer."""
    later = hit(HitName.PRODUCT_ADDED_TO_CART, minutes=DAY, device=Device.COMPUTER)
    assert counts(connection, [saw(OLD), later]) == [group(OLD, carts=1)]


@pytest.mark.parametrize("later", [1, DAY], ids=["in one visit", "in another visit"])
def test_whoever_saw_both_is_told_apart(connection: Connection, later: int) -> None:
    hits = [saw(OLD), saw(NEW, minutes=later), saw(NEW, minutes=later + DAY)]
    assert counts(connection, hits) == [group(None)]


def test_only_the_days_of_the_test_count(connection: Connection) -> None:
    save_orders(connection, [order(**paid(1, "30"))])
    too_early = (WEEK.start - NOON - timedelta(minutes=1)).total_seconds() / 60
    too_late = (WEEK.end - NOON).total_seconds() / 60
    found = counts(
        connection,
        [
            saw(NEW, minutes=too_early, visitor="looked-at-the-draft"),
            hit(visitor="looked-at-the-draft"),
            saw(NEW),
            bought(1, minutes=too_late),
            saw(NEW, minutes=too_late, visitor="came-too-late"),
            saw(NEW, minutes=too_early + 1, visitor="came-first"),
        ],
    )
    assert found == [group(NEW, 2)]


@pytest.mark.parametrize("later", [1, DAY], ids=["in one visit", "in another visit"])
def test_whoever_looks_at_the_draft_of_another_test_still_counts_for_this_one(
    connection: Connection, later: int
) -> None:
    hits = [saw(NEW, trial="large-first"), saw(OLD, minutes=later)]
    assert counts(connection, hits) == [group(OLD)]


def test_whoever_saw_another_test_only_does_not_take_part(connection: Connection) -> None:
    assert counts(connection, [saw(NEW, trial="low-button-2"), hit(minutes=1)]) == []
