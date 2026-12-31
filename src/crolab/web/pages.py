"""The pages for whoever works on the shop."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from psycopg_pool import ConnectionPool

from crolab.config import Desk
from crolab.db.hits import latest_hits
from crolab.web.render import Link, environment, load_report, render_report

SHOWN_LIVE = 40

_templates = Jinja2Templates(env=environment)


def pages(pool: ConnectionPool, desk: Desk) -> APIRouter:
    router = APIRouter()
    nav = [Link("/", "Baseline"), Link("/live", "Live hits")]

    @router.get("/")
    def baseline() -> HTMLResponse:
        with pool.connection() as connection:
            return HTMLResponse(render_report(load_report(connection, desk), nav=nav))

    @router.get("/live")
    def live(request: Request) -> Response:
        """To see that the pixel works, by walking through the shop in another window."""
        with pool.connection() as connection:
            hits = latest_hits(connection, SHOWN_LIVE)
        shown = {"shop": desk.shop_name, "hits": hits, "nav": nav, "style": None}
        return _templates.TemplateResponse(request, "live.html", shown)

    return router
