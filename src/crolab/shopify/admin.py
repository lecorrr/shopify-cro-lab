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
from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict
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


class ShopifyError(Exception):
    """Shopify did not answer, or answered something that cannot be used."""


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
    nodes: list[_Order]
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
            yield [node.to_order() for node in page.nodes]
            if not page.page_info.has_next_page:
                return
            after = page.page_info.end_cursor

    def _ask(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        problem, wait = "", 0.0
        for attempt in range(ATTEMPTS):
            if attempt:
                self._sleep(wait)
            wait = 2.0**attempt
            try:
                response = self._client.post(
                    f"/admin/api/{API_VERSION}/graphql.json",
                    json={"query": query, "variables": variables},
                )
            except httpx2.TransportError as error:
                problem = f"{type(error).__name__}: {error}"
                continue
            if response.status_code == 429 or response.status_code >= 500:
                problem = f"HTTP {response.status_code}"
                continue
            answer = _checked(response)
            until_enough_points = _throttled(answer)
            if until_enough_points is None:
                data: dict[str, Any] = answer["data"]
                return data
            problem, wait = "still throttled", until_enough_points
        raise ShopifyError(f"no answer from Shopify after {ATTEMPTS} attempts, last: {problem}")


def _checked(response: httpx2.Response) -> dict[str, Any]:
    if response.status_code in {401, 403}:
        raise ShopifyError("Shopify refused the access token, or it lacks the scope read_orders")
    if response.status_code != 200:
        raise ShopifyError(f"HTTP {response.status_code} from Shopify: {response.text[:200]}")
    served = response.headers.get("X-Shopify-API-Version")
    if served != API_VERSION:
        # A version that is no longer supported is answered by another one, without an error.
        raise ShopifyError(f"asked for Admin API {API_VERSION}, and Shopify answered with {served}")
    answer: dict[str, Any] = response.json()
    return answer


def _throttled(answer: dict[str, Any]) -> float | None:
    """How many seconds until there are enough points for the same query, or None if it ran."""
    errors = answer.get("errors")
    if not errors:
        return None
    if errors[0].get("extensions", {}).get("code") != "THROTTLED":
        raise ShopifyError(f"Shopify did not understand the query: {errors[0]['message']}")
    cost = answer["extensions"]["cost"]
    status = cost["throttleStatus"]
    missing = cost["requestedQueryCost"] - status["currentlyAvailable"]
    return max(0.1, float(missing / status["restoreRate"]))
