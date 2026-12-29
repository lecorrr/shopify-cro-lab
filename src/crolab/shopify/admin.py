"""Reads orders out of Shopify, through the GraphQL Admin API.

Asks for no name, e-mail or address, so none can get lost here.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any

import httpx2
from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, ValidationError
from pydantic.alias_generators import to_camel

from crolab.contracts import Order

API_VERSION = "2026-10"
ATTEMPTS = 5

# One query may cost 1,000 points, and an order with its two sums costs five.
ORDERS = """
query ChangedOrders($changed: String!, $after: String) {
  orders(first: 100, after: $after, query: $changed, sortKey: UPDATED_AT) {
    nodes {
      id
      name
      createdAt
      updatedAt
      cancelledAt
      test
      checkoutToken
      subtotalPriceSet { shopMoney { amount currencyCode } }
      totalShippingPriceSet { shopMoney { amount currencyCode } }
    }
    pageInfo { hasNextPage endCursor }
  }
}
"""


NOT_ALLOWED = "Shopify refused the access token, or it lacks the scope read_orders"


class ShopifyError(Exception):
    """Shopify did not answer, or answered something that cannot be used."""


class _NotNow(Exception):
    """Worth another attempt, after a pause that Shopify may have asked for."""

    def __init__(self, why: str, pause: float | None = None) -> None:
        super().__init__(why)
        self.pause = pause


class _Answer(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)


class _Money(_Answer):
    amount: Decimal
    currency_code: str


class _MoneyBag(_Answer):
    shop_money: _Money


class _Order(_Answer):
    id: Annotated[int, BeforeValidator(lambda gid: gid.removeprefix("gid://shopify/Order/"))]
    name: str
    created_at: AwareDatetime
    updated_at: AwareDatetime
    cancelled_at: AwareDatetime | None
    test: bool
    checkout_token: str | None
    subtotal_price_set: _MoneyBag
    total_shipping_price_set: _MoneyBag

    def to_order(self) -> Order:
        subtotal = self.subtotal_price_set.shop_money
        return Order(
            order_id=self.id,
            name=self.name,
            created_at=self.created_at,
            updated_at=self.updated_at,
            cancelled_at=self.cancelled_at,
            is_test=self.test,
            checkout=self.checkout_token,
            subtotal=subtotal.amount,
            delivery=self.total_shipping_price_set.shop_money.amount,
            currency=subtotal.currency_code,
        )


class _PageInfo(_Answer):
    has_next_page: bool
    end_cursor: str | None


class _Orders(_Answer):
    nodes: list[dict[str, Any]]
    page_info: _PageInfo


class AdminApi:
    """`client` knows the address of the shop and the access token."""

    def __init__(self, client: httpx2.Client, sleep: Callable[[float], None] = time.sleep) -> None:
        self._client, self._sleep = client, sleep

    def orders_changed_since(self, moment: datetime) -> Iterator[list[Order]]:
        """Page by page, the longest unchanged first.

        So whoever stops after any page can go on later from the newest change they have.
        """
        changed = f"updated_at:>='{moment.astimezone(UTC).isoformat()}'"
        after: str | None = None
        while True:
            data = self._ask(ORDERS, {"changed": changed, "after": after})
            page = _Orders.model_validate(data["orders"])
            yield [_order(node) for node in page.nodes]
            if not page.page_info.has_next_page:
                return
            after = page.page_info.end_cursor

    def _ask(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        last: _NotNow | None = None
        for attempt in range(ATTEMPTS):
            if last:
                self._sleep(2.0 ** (attempt - 1) if last.pause is None else last.pause)
            try:
                return self._ask_once(query, variables)
            except _NotNow as error:
                last = error
        raise ShopifyError(f"no answer from Shopify after {ATTEMPTS} attempts, last: {last}")

    def _ask_once(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self._client.post(
                f"/admin/api/{API_VERSION}/graphql.json",
                json={"query": query, "variables": variables},
            )
        except httpx2.TransportError as error:
            raise _NotNow(f"{type(error).__name__}: {error}") from error
        answer = _checked(response)
        if answer.get("errors"):
            raise _refusal(answer)
        data: dict[str, Any] = answer["data"]
        return data


def _checked(response: httpx2.Response) -> dict[str, Any]:
    if response.status_code == 429 or response.status_code >= 500:
        raise _NotNow(f"HTTP {response.status_code}")
    if response.status_code in {401, 403}:
        raise ShopifyError(NOT_ALLOWED)
    if response.status_code != 200:
        raise ShopifyError(f"HTTP {response.status_code} from Shopify: {response.text[:200]}")
    served = response.headers.get("X-Shopify-API-Version")
    if served != API_VERSION:
        # A version that is no longer supported is answered by another one, without an error.
        raise ShopifyError(f"asked for Admin API {API_VERSION}, and Shopify answered with {served}")
    try:
        answer: dict[str, Any] = response.json()
    except ValueError as error:
        raise ShopifyError(f"what Shopify sent is not JSON: {response.text[:200]}") from error
    return answer


def _refusal(answer: dict[str, Any]) -> _NotNow | ShopifyError:
    """Most of what goes wrong at Shopify comes with the status 200."""
    first = answer["errors"][0]
    match first.get("extensions", {}).get("code"):
        case "THROTTLED":
            return _NotNow("still throttled", _until_enough_points(answer["extensions"]["cost"]))
        case "INTERNAL_SERVER_ERROR":
            return _NotNow("an internal error")
        case "ACCESS_DENIED":
            return ShopifyError(NOT_ALLOWED)
        case _:
            return ShopifyError(f"Shopify did not understand the query: {first['message']}")


def _until_enough_points(cost: dict[str, Any]) -> float:
    """In seconds, for the same query."""
    status = cost["throttleStatus"]
    missing = cost["requestedQueryCost"] - status["currentlyAvailable"]
    return max(0.1, float(missing / status["restoreRate"]))


def _order(node: dict[str, Any]) -> Order:
    try:
        return _Order.model_validate(node).to_order()
    except ValidationError as error:
        first = error.errors()[0]
        field = ".".join(map(str, first["loc"]))
        raise ShopifyError(
            f"order {node.get('name')} cannot be used: {field}: {first['msg']}"
        ) from error
