"""Orders for the stand-in, and a client that reads them from it."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx2
from fastapi import FastAPI
from fastapi.testclient import TestClient

from crolab.shopify.admin import ClientCredentials
from lab.shopify.admin import Access, Bucket, admin_api
from lab.shopify.store import NewOrder, Store, stamp

MONDAY = datetime(2026, 9, 7, tzinfo=UTC)
CLIENT_ID, CLIENT_SECRET = "desk", "shpss_test"


def new_order(number: int, **changes: object) -> NewOrder:
    """The first of all came on Monday at midnight, and then one every minute."""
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


def credentials(client_secret: str = CLIENT_SECRET) -> ClientCredentials:
    return ClientCredentials(CLIENT_ID, client_secret)


def client(store: Store, bucket: Bucket | None = None) -> httpx2.Client:
    app = FastAPI()
    access = Access(CLIENT_ID, CLIENT_SECRET)
    app.include_router(admin_api(store, access, bucket or Bucket(20_000, 1_000)))
    client = TestClient(app)
    client.auth = credentials()
    return client
