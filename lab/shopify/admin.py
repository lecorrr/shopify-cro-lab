"""The Admin API of the stand-in. It answers one query, in the schema that Shopify publishes."""

from __future__ import annotations

import base64
import re
import secrets
import time
from collections.abc import Callable
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Header, Request
from fastapi.responses import JSONResponse
from graphql import GraphQLError, build_schema, graphql_sync

from lab.shopify.store import Store, StoredOrder

VERSION = "2026-10"
_SCHEMA = build_schema(Path(__file__).with_name("admin.graphql").read_text(encoding="utf-8"))
_CHANGED = re.compile(r"^updated_at:>='([^']+)'$")
_MOST_FOR_ONE_QUERY = 1000


class Bucket:
    """The points an app may spend: every query takes some, and time brings them back."""

    def __init__(
        self, size: float, per_second: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.size, self.per_second, self._clock = size, per_second, clock
        self._points, self._at = size, clock()

    def available(self) -> float:
        now = self._clock()
        self._points = min(self.size, self._points + (now - self._at) * self.per_second)
        self._at = now
        return self._points

    def take(self, points: float) -> bool:
        if self.available() < points:
            return False
        self._points -= points
        return True


def admin_api(store: Store, token: str, bucket: Bucket) -> APIRouter:
    router = APIRouter()

    @router.post("/admin/api/{version}/graphql.json")
    async def graphql(
        request: Request, x_shopify_access_token: Annotated[str, Header()] = ""
    ) -> JSONResponse:
        if not secrets.compare_digest(x_shopify_access_token, token):
            return JSONResponse({"errors": "[API] Invalid API key or access token"}, 401)
        asked = await request.json()
        cost = _cost(asked["query"])
        if cost > _MOST_FOR_ONE_QUERY:
            answer = _refusal(f"Query cost is {cost}, which exceeds the limit", "MAX_COST_EXCEEDED")
        elif not bucket.take(cost):
            answer = _refusal("Throttled", "THROTTLED")
        else:
            resolvers = {"orders": partial(_orders, store)}
            variables = asked.get("variables")
            result = graphql_sync(_SCHEMA, asked["query"], resolvers, variable_values=variables)
            answer = dict(result.formatted)
        answer["extensions"] = {"cost": _account(cost, bucket)}
        return JSONResponse(answer, headers={"X-Shopify-API-Version": VERSION})

    return router


def _cost(query: str) -> int:
    """Two points for a list, and five for every order in it with its two sums of money."""
    return sum(2 + 5 * int(first) for first in re.findall(r"\bfirst:\s*(\d+)", query))


def _refusal(message: str, code: str) -> dict[str, Any]:
    return {"errors": [{"message": message, "extensions": {"code": code}}]}


def _account(cost: int, bucket: Bucket) -> dict[str, Any]:
    return {
        "requestedQueryCost": cost,
        "throttleStatus": {
            "maximumAvailable": bucket.size,
            "currentlyAvailable": int(bucket.available()),
            "restoreRate": bucket.per_second,
        },
    }


def _orders(
    store: Store,
    _info: object,
    *,
    first: int,
    query: str,
    sortKey: str,
    after: str | None = None,
) -> dict[str, Any]:
    changed = _CHANGED.match(query)
    if changed is None or sortKey != "UPDATED_AT":
        raise GraphQLError("the stand-in only finds orders by the time of their last change")
    found = store.orders_changed(changed[1], _from_cursor(after), first + 1)
    page = found[:first]
    return {
        "nodes": [_node(order) for order in page],
        "pageInfo": {
            "hasNextPage": len(found) > first,
            "endCursor": _to_cursor(page[-1]) if page else None,
        },
    }


def _node(order: StoredOrder) -> dict[str, Any]:
    return {
        "id": f"gid://shopify/Order/{order.id}",
        "name": order.name,
        "createdAt": order.created_at,
        "updatedAt": order.updated_at,
        "cancelledAt": order.cancelled_at,
        "test": order.test,
        "checkoutToken": order.checkout_token,
        "subtotalPriceSet": _in_euro(order.subtotal),
        "totalShippingPriceSet": _in_euro(order.delivery),
    }


def _in_euro(amount: Decimal) -> dict[str, Any]:
    return {"shopMoney": {"amount": str(amount), "currencyCode": "EUR"}}


def _to_cursor(order: StoredOrder) -> str:
    return base64.urlsafe_b64encode(f"{order.updated_at}|{order.id}".encode()).decode()


def _from_cursor(cursor: str | None) -> tuple[str, int]:
    if cursor is None:
        return "", 0
    updated_at, number = base64.urlsafe_b64decode(cursor).decode().split("|")
    return updated_at, int(number)
