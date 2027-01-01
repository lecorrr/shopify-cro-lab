"""The pages for whoever works on the shop."""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from psycopg_pool import ConnectionPool

from crolab.audit_folder import AuditFolder
from crolab.config import Desk
from crolab.contracts import Version
from crolab.db.hits import latest_hits
from crolab.trials_folder import PlannedTrial
from crolab.web.audit import load_audit, render_audit
from crolab.web.render import Link, environment, load_report, render_report
from crolab.web.trials import load_trials, render_trials

SHOWN_LIVE = 40

_templates = Jinja2Templates(env=environment)


def pages(
    pool: ConnectionPool, desk: Desk, folder: AuditFolder | None, trials: Sequence[PlannedTrial]
) -> APIRouter:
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

    if folder:
        nav.insert(-1, Link("/audit", "Audit"))

        @router.get("/audit")
        def audit() -> HTMLResponse:
            with pool.connection() as connection:
                return HTMLResponse(render_audit(load_audit(connection, desk, folder), nav=nav))

    if trials:
        nav.insert(-1, Link("/tests", "Tests"))
        router.include_router(_pages_of_tests(pool, desk, trials, nav))

    return router


def _pages_of_tests(
    pool: ConnectionPool, desk: Desk, trials: Sequence[PlannedTrial], nav: Sequence[Link]
) -> APIRouter:
    router = APIRouter(prefix="/tests")
    pictures = {trial.name: trial.pictures for trial in trials}

    @router.get("")
    def tests() -> HTMLResponse:
        with pool.connection() as connection:
            return HTMLResponse(render_trials(load_trials(connection, desk, trials), nav=nav))

    @router.get("/{trial}/{version}.jpg")
    def picture(trial: str, version: Version) -> FileResponse:
        """One of these and nothing else, because the plans are in the same folder."""
        if trial not in pictures:
            raise HTTPException(404)
        return FileResponse(pictures[trial][version].path)

    return router
