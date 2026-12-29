"""The stand-in for Shopify: the shop, and the Admin API behind it."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import Response
from pydantic import DirectoryPath, FilePath, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from lab.shopify.admin import Bucket, admin_api
from lab.shopify.front.files import COLLECTOR, files
from lab.shopify.front.pages import ShopFront, cart_pages, shop_pages
from lab.shopify.front.theme import Page, Theme
from lab.shopify.store import Store


class Shop(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LAB_", frozen=True)

    admin_token: SecretStr
    database: Path = Path("out/shop.sqlite")
    theme: DirectoryPath = Path("theme")
    pictures: DirectoryPath = Path("out/pictures")
    pixel: FilePath = Path("pixel/pixel.js")
    collector_url: str = COLLECTOR


def create_app(shop: Shop) -> FastAPI:
    app = FastAPI(title="Stand-in for Shopify", docs_url=None, redoc_url=None, openapi_url=None)
    token = shop.admin_token.get_secret_value()
    store = Store(shop.database)
    front = ShopFront(Theme(shop.theme), store)

    app.include_router(admin_api(store, token, Bucket(20_000, 1_000)))
    app.include_router(files(shop.theme, shop.pictures, shop.pixel, shop.collector_url))
    app.include_router(cart_pages(front))
    app.include_router(shop_pages(front))

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.exception_handler(404)
    async def not_found(request: Request, _: Exception) -> Response:
        return front.answer(request, Page("404", "Not found"), status=404)

    return app
