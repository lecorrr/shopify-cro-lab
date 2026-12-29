"""The pages for whoever works on the shop."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request, Response
from fastapi.templating import Jinja2Templates
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from psycopg_pool import ConnectionPool

from crolab.config import Desk
from crolab.db.hits import latest_hits

STATIC = Path(__file__).with_name("static")
SHOWN_LIVE = 40

_environment = Environment(
    loader=FileSystemLoader(Path(__file__).with_name("templates")),
    autoescape=True,
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
_templates = Jinja2Templates(env=_environment)


def pages(pool: ConnectionPool, desk: Desk) -> APIRouter:
    router = APIRouter()

    @router.get("/live")
    def live(request: Request) -> Response:
        """To see that the pixel works, by walking through the shop in another window."""
        with pool.connection() as connection:
            hits = latest_hits(connection, SHOWN_LIVE)
        return _templates.TemplateResponse(
            request, "live.html", {"shop": desk.shop_name, "hits": hits}
        )

    return router
