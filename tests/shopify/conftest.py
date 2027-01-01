from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from lab.shopify.app import Shop, create_app
from lab.shopify.catalogue import BY_HANDLE
from lab.shopify.store import Store
from tests.shopify.customer import Customer
from tests.shopify.orders import CLIENT_ID, CLIENT_SECRET

# A Monday on which no A/B test runs, so every customer sees the same shop.
NOW = datetime(2027, 1, 4, 12, tzinfo=UTC)


@pytest.fixture
def store(tmp_path: Path) -> Store:
    return Store(tmp_path / "shop.sqlite")


@pytest.fixture
def settings(tmp_path: Path) -> Shop:
    pictures = tmp_path / "pictures"
    pictures.mkdir()
    for handle in BY_HANDLE:
        for width in (600, 1200, 3000):
            (pictures / f"{handle}-{width}.jpg").write_text(f"{width}")
    return Shop(
        client_id=CLIENT_ID,
        client_secret=SecretStr(CLIENT_SECRET),
        database=tmp_path / "shop.sqlite",
        pictures=pictures,
    )


@pytest.fixture
def shop(settings: Shop) -> FastAPI:
    return create_app(settings, lambda: NOW)


@pytest.fixture
def client(shop: FastAPI) -> Iterator[TestClient]:
    with TestClient(shop) as client:
        yield client


@pytest.fixture
def customer(client: TestClient) -> Customer:
    return Customer(client)
