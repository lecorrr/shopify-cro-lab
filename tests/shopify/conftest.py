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

NOW = datetime(2026, 9, 7, 12, tzinfo=UTC)


@pytest.fixture
def store(tmp_path: Path) -> Store:
    return Store(tmp_path / "shop.sqlite")


@pytest.fixture
def shop(tmp_path: Path) -> FastAPI:
    pictures = tmp_path / "pictures"
    pictures.mkdir()
    for handle in BY_HANDLE:
        for width in (600, 1200, 3000):
            (pictures / f"{handle}-{width}.jpg").write_text(f"{width}")
    settings = Shop(
        client_id=CLIENT_ID,
        client_secret=SecretStr(CLIENT_SECRET),
        database=tmp_path / "shop.sqlite",
        pictures=pictures,
    )
    return create_app(settings, lambda: NOW)


@pytest.fixture
def client(shop: FastAPI) -> Iterator[TestClient]:
    with TestClient(shop) as client:
        yield client


@pytest.fixture
def customer(client: TestClient) -> Customer:
    return Customer(client)
