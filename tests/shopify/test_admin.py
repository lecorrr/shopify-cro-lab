"""The client against the stand-in, which speaks the schema that Shopify publishes."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import httpx2
import pytest

from crolab.contracts import Order
from crolab.shopify.admin import AdminApi, ShopifyError
from lab.shopify.admin import Bucket
from lab.shopify.store import Store, stamp
from tests.shopify.orders import MONDAY, client, credentials, new_order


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


def answers(
    *responses: httpx2.Response | Exception, asked: list[httpx2.Request] | None = None
) -> httpx2.Client:
    """A Shopify that gives these answers, one after the other, and notes what it was asked."""
    left = list(responses)

    def answer(request: httpx2.Request) -> httpx2.Response:
        if asked is not None:
            asked.append(request)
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


def test_a_moment_is_written_as_shopify_writes_it() -> None:
    asked: list[httpx2.Request] = []
    two_in_amsterdam = datetime(2026, 9, 7, 2, tzinfo=timezone(timedelta(hours=2)))
    read(AdminApi(answers(reply(), asked=asked)), two_in_amsterdam)
    variables = json.loads(asked[0].content)["variables"]
    assert variables == {"changed": "updated_at:>='2026-09-07T00:00:00Z'", "after": None}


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
        (lambda: answers(httpx2.Response(404, text="no shop")), "HTTP 404 from Shopify: no shop"),
        (
            lambda: answers(refusal("Required access: `read_orders`", code="ACCESS_DENIED")),
            "refused the query: Required access: `read_orders`",
        ),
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


def token(value: str = "shpat_1") -> httpx2.Response:
    body = {"access_token": value, "scope": "read_orders", "expires_in": 86399}
    return httpx2.Response(200, json=body)


def test_the_app_signs_in_once_and_shows_its_token_from_then_on() -> None:
    asked: list[httpx2.Request] = []
    shop = answers(token(), reply(), reply(), asked=asked)
    shop.auth, shop.timeout = credentials(), httpx2.Timeout(30)
    api = AdminApi(shop)
    assert read(api) == read(api) == []

    sign_in, *queries = asked
    assert sign_in.url == "https://shop.example/admin/oauth/access_token"
    assert sign_in.content == (
        b"grant_type=client_credentials&client_id=desk&client_secret=shpss_test"
    )
    assert [query.headers["X-Shopify-Access-Token"] for query in queries] == ["shpat_1"] * 2
    # A request that is made while signing in has no timeout of its own.
    assert sign_in.extensions["timeout"] == queries[0].extensions["timeout"]
    assert sign_in.headers["User-Agent"] == queries[0].headers["User-Agent"]


def test_an_outage_while_signing_in_is_waited_out_as_well() -> None:
    waits: list[float] = []
    shop = answers(httpx2.ConnectError("refused"), httpx2.Response(503), token(), reply())
    shop.auth = credentials()
    assert read(AdminApi(shop, waits.append)) == []
    assert waits == [1, 2]


@pytest.mark.parametrize("body", ["", "<html>", "{}", '{"token": "shpat_1"}', "[]"])
def test_an_answer_without_a_token_is_not_repeated_to_anybody(body: str) -> None:
    shop = answers(httpx2.Response(200, text=body))
    shop.auth = credentials()
    with pytest.raises(ShopifyError) as error:
        read(AdminApi(shop))
    assert str(error.value) == "Shopify let the app sign in, and gave it no token"


def test_the_stand_in_refuses_an_app_that_it_does_not_know(store: Store) -> None:
    shop = client(store)
    shop.auth = credentials("shpss_other")
    with pytest.raises(ShopifyError, match="HTTP 400 from Shopify: Oauth error application_cannot"):
        read(AdminApi(shop))


def test_the_stand_in_refuses_a_token_that_it_has_not_given_out(store: Store) -> None:
    shop = client(store)
    shop.auth = lambda request: request
    shop.headers["X-Shopify-Access-Token"] = "shpat_other"
    with pytest.raises(ShopifyError, match=r"HTTP 401 from Shopify: .*Invalid API key"):
        read(AdminApi(shop))


def test_the_stand_in_refuses_a_query_that_leaves_the_order_to_shopify(store: Store) -> None:
    """It would sort by PROCESSED_AT, and whoever pages through that misses what has changed."""
    since = "updated_at:>='2026-09-07T00:00:00Z'"
    query = f'{{ orders(first: 1, query: "{since}") {{ nodes {{ id }} }} }}'
    answer = client(store).post("/admin/api/2026-10/graphql.json", json={"query": query}).json()
    assert [error["message"] for error in answer["errors"]] == [
        "the stand-in only finds orders by the time of their last change"
    ]
