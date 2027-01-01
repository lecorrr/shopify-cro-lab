"""The desk: the collector for browsers, and the pages for whoever works on the shop."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from psycopg_pool import ConnectionPool

from crolab.audit_folder import PICTURES, read_audit
from crolab.config import Desk
from crolab.trials_folder import read_trials
from crolab.web.collect import collector
from crolab.web.pages import pages
from crolab.web.render import STATIC

_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


def create_app(desk: Desk, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> FastAPI:
    audit = read_audit(desk.audit) if desk.audit else None
    trials = read_trials(desk.trials) if desk.trials else []
    pool = ConnectionPool(
        desk.database_url.get_secret_value(),
        min_size=1,
        max_size=8,
        open=False,
        kwargs={"autocommit": True},
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        with pool:
            pool.wait(timeout=10)
            yield

    app = FastAPI(title="shopify-cro-lab", lifespan=lifespan, openapi_url=None)
    app.include_router(collector(pool, now, timedelta(days=desk.oldest_hit_days)))
    app.include_router(pages(pool, desk, audit, trials))
    app.mount("/static", StaticFiles(directory=STATIC))
    if desk.audit:
        app.mount("/audit/pictures", StaticFiles(directory=desk.audit / PICTURES))

    @app.middleware("http")
    async def add_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.update(_HEADERS)
        return response

    @app.get("/health")
    def health() -> dict[str, str]:
        with pool.connection(timeout=2) as connection:
            connection.execute("SELECT FROM hits LIMIT 1")
        return {"status": "ok"}

    return app
