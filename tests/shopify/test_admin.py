"""The client against the stand-in, which speaks the schema that Shopify publishes."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg import Connection

from crolab.contracts import Order
from crolab.db.orders import OrdersRead, find_orders_read
from crolab.refresh import refresh
from crolab.shopify.admin import AdminApi, ShopifyError
from lab.shopify.admin import Bucket, admin_api
from lab.shopify.store import NewOrder, Store, stamp
from tests.killed import Killed, killed_after

MONDAY = datetime(2026, 9, 7, tzinfo=UTC)
TOKEN = "shpat_test"


def new_order(number: int, **changes: object) -> NewOrder:
    at = stamp(MONDAY + timedelta(minutes=number))
    usual = {
        "created_at": at,
        "updated_at": at,
        "cancelled_at": None,
        "test": False,
        "checkout_token": f"checkout-{number:04}",
        "subtotal": "59.90",
        "delivery": "5.95",
    }
    return NewOrder(**usual | changes)  # type: ignore[arg-type]


@pytest.fixture
def store(tmp_path: Path) -> Store:
    return Store(tmp_path / "shop.sqlite")


def client(store: Store, bucket: Bucket | None = None, token: str = TOKEN) -> httpx2.Client:
    app = FastAPI()
    app.include_router(admin_api(store, TOKEN, bucket or Bucket(20_000, 1_000)))
    return TestClient(app, headers={"X-Shopify-Access-Token": token})


def read(api: AdminApi, since: datetime = MONDAY) -> list[Order]:
    return [order for page in api.orders_changed_since(since) for order in page]


def test_an_order_arrives_as_shopify_has_it(store: Store) -> None:
    store.add_orders([new_order(1, cancelled_at="2026-09-08T10:00:00Z", test=True)])
    assert read(AdminApi(client(store))) == [
        Order(
            order_id=6_100_000_001,
            name="#1001",
            created_at=MONDAY + timedelta(minutes=1),
            updated_at=MONDAY + timedelta(minutes=1),
            cancelled_at=datetime(2026, 9, 8, 10, tzinfo=UTC),
            is_test=True,
            checkout="checkout-0001",
            subtotal=Decimal("59.90"),
            delivery=Decimal("5.95"),
            currency="EUR",
        )
    ]


def test_every_order_comes_once_over_many_pages(store: Store) -> None:
    # All changed in the same second, so only the cursor tells them apart.
    same = stamp(MONDAY)
    store.add_orders([new_order(n, updated_at=same) for n in range(250)])
    orders = read(AdminApi(client(store)))
    assert len({order.order_id for order in orders}) == len(orders) == 250


def test_only_what_changed_since_then_is_read(store: Store) -> None:
    store.add_orders([new_order(n) for n in range(10)])
    orders = read(AdminApi(client(store)), MONDAY + timedelta(minutes=7))
    assert [order.checkout for order in orders] == [f"checkout-{n:04}" for n in (7, 8, 9)]


def test_a_throttled_client_waits_as_long_as_it_takes(store: Store) -> None:
    now = [0.0]
    waits: list[float] = []

    def sleep(seconds: float) -> None:
        waits.append(seconds)
        now[0] += seconds

    store.add_orders([new_order(n) for n in range(150)])
    bucket = Bucket(600, 100, clock=lambda: now[0])
    assert len(read(AdminApi(client(store, bucket), sleep))) == 150
    # The first page left 98 points, the second costs 502, and 100 come back every second.
    assert waits == [pytest.approx(4.04)]


def answers(*responses: httpx2.Response | Exception) -> httpx2.Client:
    """A Shopify that gives these answers, one after the other."""
    left = list(responses)

    def answer(_request: httpx2.Request) -> httpx2.Response:
        response = left.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    return httpx2.Client(transport=httpx2.MockTransport(answer), base_url="https://shop.example")


NOTHING_CHANGED = {
    "data": {"orders": {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}
}


def reply(body: object = NOTHING_CHANGED, version: str = "2026-10") -> httpx2.Response:
    return httpx2.Response(200, json=body, headers={"X-Shopify-API-Version": version})


def refusal(message: str, **extensions: str) -> httpx2.Response:
    return reply({"errors": [{"message": message, "extensions": extensions}]})


def order_with(**changes: object) -> httpx2.Response:
    money = {"shopMoney": {"amount": "59.9", "currencyCode": "EUR"}}
    node = {
        "id": "gid://shopify/Order/5001",
        "name": "#1001",
        "createdAt": "2026-09-07T10:00:00Z",
        "updatedAt": "2026-09-07T10:00:00Z",
        "cancelledAt": None,
        "test": False,
        "checkoutToken": None,
        "subtotalPriceSet": money,
        "totalShippingPriceSet": money,
    }
    page = {"nodes": [node | changes], "pageInfo": {"hasNextPage": False, "endCursor": None}}
    return reply({"data": {"orders": page}})


def test_a_short_outage_is_waited_out() -> None:
    waits: list[float] = []
    shop = answers(
        httpx2.ConnectError("refused"),
        httpx2.Response(502),
        httpx2.Response(429),
        refusal("Internal error", code="INTERNAL_SERVER_ERROR"),
        reply(),
    )
    assert read(AdminApi(shop, waits.append)) == []
    assert waits == [1, 2, 4, 8]


@pytest.mark.parametrize(
    ("shop", "message"),
    [
        (lambda: answers(*[httpx2.ReadTimeout("slow")] * 5), "after 5 attempts, last: ReadTimeout"),
        (lambda: answers(httpx2.Response(403)), "refused the access token"),
        (lambda: answers(refusal("Not for you", code="ACCESS_DENIED")), "refused the access token"),
        (lambda: answers(httpx2.Response(404, text="no shop")), "HTTP 404 from Shopify: no shop"),
        (lambda: answers(reply(version="2027-01")), "Shopify answered with 2027-01"),
        (lambda: answers(refusal("No such field", code="undefinedField")), "No such field"),
        (lambda: answers(reply({"errors": [{"message": "Not a query"}]})), "Not a query"),
        (
            lambda: answers(*[refusal("Oops", code="INTERNAL_SERVER_ERROR")] * 5),
            "after 5 attempts, last: an internal error",
        ),
        (
            lambda: answers(
                httpx2.Response(
                    200, text="<html>Back soon", headers={"X-Shopify-API-Version": "2026-10"}
                )
            ),
            "not JSON: <html>Back soon",
        ),
        (
            lambda: answers(order_with(subtotalPriceSet=None)),
            "order #1001 cannot be used: subtotalPriceSet: Input should be",
        ),
    ],
)
def test_what_cannot_be_used_says_why(shop: Callable[[], httpx2.Client], message: str) -> None:
    with pytest.raises(ShopifyError, match=message):
        read(AdminApi(shop(), lambda _seconds: None))


def test_a_wrong_token_is_refused_by_the_stand_in_too(store: Store) -> None:
    with pytest.raises(ShopifyError, match="refused the access token"):
        read(AdminApi(client(store, token="shpat_other")))


class Dying(AdminApi):
    """Reads some pages, and then the power goes."""

    def __init__(self, shop: httpx2.Client, pages: int) -> None:
        super().__init__(shop)
        self._pages = pages

    def orders_changed_since(self, moment: datetime) -> Iterator[list[Order]]:
        return killed_after(super().orders_changed_since(moment), self._pages)


@pytest.mark.integration
@pytest.mark.parametrize("pages", [1, 2, 3])
def test_a_run_that_was_killed_goes_on_where_it_stopped(
    store: Store, connection: Connection, pages: int
) -> None:
    store.add_orders([new_order(n) for n in range(250)])
    with pytest.raises(Killed):
        refresh(Dying(client(store), pages), connection, MONDAY)
    refresh(AdminApi(client(store)), connection, MONDAY)
    count, total = connection.execute("SELECT count(*), sum(subtotal) FROM orders").fetchone() or ()
    assert (count, total) == (250, Decimal("14975.00"))
    assert find_orders_read(connection) == OrdersRead(MONDAY, MONDAY + timedelta(minutes=249))


@pytest.mark.integration
def test_a_baseline_that_begins_earlier_reads_the_earlier_orders_too(
    store: Store, connection: Connection
) -> None:
    store.add_orders([new_order(n) for n in range(250)])
    refresh(AdminApi(client(store)), connection, MONDAY + timedelta(minutes=200))
    with pytest.raises(Killed):
        refresh(Dying(client(store), pages=1), connection, MONDAY)
    refresh(AdminApi(client(store)), connection, MONDAY)
    assert connection.execute("SELECT count(*) FROM orders").fetchone() == (250,)
