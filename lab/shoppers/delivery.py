"""Brings the invented weeks to the shop and to the desk, the way that real ones come."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from itertools import batched
from operator import attrgetter
from random import Random

import httpx2

from lab.shopify.store import NewOrder
from lab.shoppers.history import SEED, Hit, Person, hits_of, orders_of, tests_by_the_agency

PEOPLE_AT_ONCE = 2_000
HITS_IN_A_REQUEST = 500
REQUESTS_AT_ONCE = 4
ORDERS_IN_A_REQUEST = 1_000


class DeskGone(Exception):
    """In the middle of it. Says how many hits the desk had called saved until then."""


def deliver(shop: httpx2.Client, desk: httpx2.Client, everybody: Iterable[Person]) -> Counter[str]:
    """What became of the hits. To do all of it again changes nothing."""
    random = Random(SEED + 2)
    orders = tests_by_the_agency()
    became: Counter[str] = Counter()
    with ThreadPoolExecutor(REQUESTS_AT_ONCE) as threads:
        for people in batched(everybody, PEOPLE_AT_ONCE, strict=False):
            orders += orders_of(people)
            requests = batched(hits_of(people, random), HITS_IN_A_REQUEST, strict=False)
            try:
                for answer in threads.map(lambda hits: _send_hits(desk, hits), requests):
                    became += answer
            except httpx2.HTTPError as error:
                saved = f"after it had saved {became['saved']} hits"
                raise DeskGone(f"the desk has gone, {saved}: {error}") from error
    _send_orders(shop, sorted(orders, key=attrgetter("created_at")))
    return became + Counter(orders=len(orders))


def _send_hits(desk: httpx2.Client, hits: Sequence[Hit]) -> Counter[str]:
    answer = desk.post("/collect", content=json.dumps({"hits": hits})).raise_for_status().json()
    if answer["refused"]:
        raise ValueError(f"the desk refuses hits: {answer['refused']}")
    return Counter(saved=answer["saved"], repeated=answer["repeated"])


def _send_orders(shop: httpx2.Client, orders: list[NewOrder]) -> None:
    for some in batched(orders, ORDERS_IN_A_REQUEST, strict=False):
        shop.post("/lab/orders", json=[asdict(order) for order in some]).raise_for_status()
