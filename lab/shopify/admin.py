"""The Admin API of the stand-in: one app, and one query, in the schema that Shopify publishes."""

from __future__ import annotations

import base64
import re
import secrets
import time
from collections.abc import Callable
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Form, Header, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response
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


class Access:
    """The app that the shop has made for the desk, and its token."""

    def __init__(self, client_id: str, client_secret: str) -> None:
        self._credentials = f"{client_id}:{client_secret}"
        self.token = f"shpat_{secrets.token_hex(16)}"

    def knows(self, client_id: str, client_secret: str) -> bool:
        return _is_same(f"{client_id}:{client_secret}", self._credentials)

    def allows(self, token: str) -> bool:
        return _is_same(token, self.token)


def _is_same(given: str, secret: str) -> bool:
    return secrets.compare_digest(given.encode(), secret.encode())


def admin_api(store: Store, access: Access, bucket: Bucket) -> APIRouter:
    router = APIRouter()

    @router.post("/admin/oauth/access_token")
    def access_token(
        grant_type: Annotated[Literal["client_credentials"], Form()],
        client_id: Annotated[str, Form()],
        client_secret: Annotated[str, Form()],
    ) -> Response:
        if not access.knows(client_id, client_secret):
            refusal = f"Could not find Shopify API application with api_key {client_id}"
            return PlainTextResponse(f"Oauth error application_cannot_be_found: {refusal}", 400)
        granted = {"access_token": access.token, "scope": "read_orders", "expires_in": 86_399}
        return JSONResponse(granted)

    @router.post("/admin/api/{version}/graphql.json")
    async def graphql(
        request: Request, x_shopify_access_token: Annotated[str, Header()] = ""
    ) -> JSONResponse:
        if not access.allows(x_shopify_access_token):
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
    """The most it could be: two points for a list, and five for every order with its two sums."""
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
