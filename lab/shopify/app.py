"""The stand-in for Shopify: the shop with its checkout, and the Admin API behind it."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import DirectoryPath, FilePath, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from crolab.trials_folder import read_plans
from lab.shopify.admin import Access, Bucket, admin_api
from lab.shopify.front.checkout_pages import checkout_pages
from lab.shopify.front.files import COLLECTOR, files
from lab.shopify.front.pages import ShopFront, cart_pages, product_pages, shop_pages
from lab.shopify.front.rollouts import Rollouts
from lab.shopify.front.theme import Page, Theme
from lab.shopify.store import NewOrder, Store

# Of Shopify's largest plan. With those of a smaller one the desk would wait for its first orders.
POINTS, POINTS_A_SECOND = 40_000, 2_000


class Shop(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LAB_", frozen=True)

    client_id: str
    client_secret: SecretStr
    database: Path = Path("out/shop.sqlite")
    theme: DirectoryPath = Path("theme")
    trials: DirectoryPath = Path("trials")
    pictures: DirectoryPath = Path("out/pictures")
    pixel: FilePath = Path("pixel/pixel.js")
    collector_url: str = COLLECTOR


def _now() -> datetime:
    return datetime.now(UTC)


def create_app(shop: Shop, now: Callable[[], datetime] = _now) -> FastAPI:
    app = FastAPI(title="Stand-in for Shopify", docs_url=None, redoc_url=None, openapi_url=None)
    access = Access(shop.client_id, shop.client_secret.get_secret_value())
    store = Store(shop.database)
    rollouts = Rollouts(Theme(shop.theme), read_plans(shop.trials), lambda: now().date())
    front = ShopFront(rollouts, store)

    app.include_router(admin_api(store, access, Bucket(POINTS, POINTS_A_SECOND)))
    app.include_router(files(shop.theme, shop.pictures, shop.pixel, shop.collector_url))
    app.include_router(checkout_pages(store, now))
    app.include_router(cart_pages(front))
    app.include_router(shop_pages(front))
    app.include_router(product_pages(front))

    @app.post("/lab/orders", status_code=204)
    def take_orders(
        orders: list[NewOrder], x_shopify_access_token: Annotated[str, Header()] = ""
    ) -> None:
        """The orders of half a year at once, which no real shop can be given."""
        if not access.allows(x_shopify_access_token):
            raise HTTPException(401)
        store.add_orders(orders)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.exception_handler(404)
    async def not_found(request: Request, _: Exception) -> Response:
        return front.answer(request, Page("404", "Not found"), status=404)

    return app
