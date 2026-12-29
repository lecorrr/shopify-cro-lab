"""Takes the hits from the browsers of customers.

Anybody in the world can send something here. So every hit is checked by itself, and no amount in a
hit is ever added up as money.
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ValidationError

from crolab.contracts import Hit
from crolab.db.hits import save_hits

MOST_HITS = 500
MOST_BYTES = 512 * 1024
FAST_CLOCK = timedelta(minutes=5)

log = logging.getLogger(__name__)


class Received(BaseModel):
    saved: int
    repeated: int
    refused: dict[str, int]


def collector(pool: ConnectionPool, now: Callable[[], datetime], oldest: timedelta) -> APIRouter:
    router = APIRouter()

    def save(hits: list[Hit]) -> int:
        with pool.connection() as connection:
            return save_hits(connection, hits)

    @router.post("/collect")
    async def collect(request: Request, response: Response) -> Received:
        # Shopify runs the pixel in a frame without an origin, so there is none to allow by name.
        response.headers["Access-Control-Allow-Origin"] = "*"
        hits, refused = _sort_out(_parse(await _read(request)), now(), oldest)
        saved = await run_in_threadpool(save, hits) if hits else 0
        if refused:
            log.warning("refused hits: %s", dict(refused))
        return Received(saved=saved, repeated=len(hits) - saved, refused=refused)

    return router


async def _read(request: Request) -> bytes:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MOST_BYTES:
            raise HTTPException(413, f"more than {MOST_BYTES} bytes")
    return bytes(body)


def _parse(body: bytes) -> list[Any]:
    try:
        sent = json.loads(body)
    except ValueError as error:
        raise HTTPException(400, "not JSON") from error
    if not isinstance(sent, dict) or not isinstance(sent.get("hits"), list):
        raise HTTPException(400, 'expected {"hits": [...]}')
    hits: list[Any] = sent["hits"]
    if len(hits) > MOST_HITS:
        raise HTTPException(413, f"more than {MOST_HITS} hits at once")
    return hits


def _sort_out(sent: list[Any], now: datetime, oldest: timedelta) -> tuple[list[Hit], Counter[str]]:
    """The good ones, and why the others are not. What was in them is not repeated anywhere."""
    good: list[Hit] = []
    refused: Counter[str] = Counter()
    for each in sent:
        try:
            hit = Hit.model_validate(each)
        except ValidationError as error:
            refused[_reason(error)] += 1
            continue
        if hit.at > now + FAST_CLOCK:
            refused["at: in the future"] += 1
        elif hit.at < now - oldest:
            refused["at: too long ago"] += 1
        else:
            good.append(hit)
    return good, refused


def _reason(error: ValidationError) -> str:
    """The first one. The name of a field that no hit has could be anything, so it is left out."""
    first = error.errors(include_input=False, include_url=False)[0]
    if not first["loc"]:
        return "not a hit"
    field = first["loc"][0]
    return f"{field}: {first['type']}" if field in Hit.model_fields else "unknown field"
