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
from tests.shopify.customer import Customer

NOW = datetime(2026, 9, 7, 12, tzinfo=UTC)
TOKEN = "shpat_test"


@pytest.fixture
def shop(tmp_path: Path) -> FastAPI:
    pictures = tmp_path / "pictures"
    pictures.mkdir()
    for handle in BY_HANDLE:
        for width in (600, 1200, 3000):
            (pictures / f"{handle}-{width}.jpg").write_text(f"{width}")
    settings = Shop(
        admin_token=SecretStr(TOKEN), database=tmp_path / "shop.sqlite", pictures=pictures
    )
    return create_app(settings, lambda: NOW)


@pytest.fixture
def client(shop: FastAPI) -> Iterator[TestClient]:
    with TestClient(shop) as client:
        yield client


@pytest.fixture
def customer(client: TestClient) -> Customer:
    return Customer(client)
