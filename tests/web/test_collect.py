from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from crolab.config import Desk
from crolab.web.app import create_app
from crolab.web.collect import MOST_BYTES, MOST_HITS
from tests.builders import NOON, hit
from tests.conftest import Database

pytestmark = pytest.mark.integration


@pytest.fixture
def desk(database: Database) -> Iterator[TestClient]:
    settings = Desk(
        database_url=database.program,  # type: ignore[arg-type]
        shop_name="Hangwell",
        baseline_from=date(2026, 9, 7),
    )
    with TestClient(create_app(settings, now=lambda: NOON)) as client:
        yield client


def sent(**changes: Any) -> dict[str, Any]:
    return hit(**changes).model_dump(mode="json", exclude_none=True)


def collect(desk: TestClient, *hits: object) -> dict[str, Any]:
    response = desk.post("/collect", json={"hits": hits})
    assert response.status_code == 200, response.text
    answer: dict[str, Any] = response.json()
    return answer


def test_hits_are_saved_once_however_often_they_come(desk: TestClient) -> None:
    first, second = sent(), sent(path="/collections/all")
    assert collect(desk, first, second) == {"saved": 2, "repeated": 0, "refused": {}}
    assert collect(desk, second, sent()) == {"saved": 1, "repeated": 1, "refused": {}}


def test_a_bad_hit_does_not_take_the_good_ones_with_it(desk: TestClient) -> None:
    answer = collect(desk, sent(), "nonsense", sent() | {"email": "a@example.com"}, {})
    assert answer["saved"] == 1
    assert answer["refused"] == {
        "not a hit": 1,
        "unknown field": 1,
        "id: missing": 1,
    }


@pytest.mark.parametrize(
    ("minutes", "why"),
    [
        (4, None),
        (6, "at: in the future"),
        (-7 * 24 * 60 + 1, None),
        (-7 * 24 * 60 - 1, "at: too long ago"),
    ],
)
def test_nobody_can_write_into_the_future_or_the_past(
    desk: TestClient, minutes: int, why: str | None
) -> None:
    answer = collect(desk, sent(at=NOON + timedelta(minutes=minutes)))
    assert answer["refused"] == ({} if why is None else {why: 1})


@pytest.mark.parametrize(
    ("body", "status"),
    [
        (b"", 400),
        (b"{", 400),
        (b"[]", 400),
        (b'{"hits": 1}', 400),
        (b'{"hits": [' + b",".join([b"1"] * (MOST_HITS + 1)) + b"]}", 413),
        (b" " * (MOST_BYTES + 1), 413),
    ],
)
def test_what_is_not_a_batch_of_hits_is_refused(desk: TestClient, body: bytes, status: int) -> None:
    assert desk.post("/collect", content=body).status_code == status


def test_the_pixel_may_read_the_answer_from_a_frame_without_origin(desk: TestClient) -> None:
    response = desk.post(
        "/collect",
        content=b'{"hits": []}',
        headers={"Origin": "null", "Content-Type": "text/plain;charset=UTF-8"},
    )
    assert response.headers["Access-Control-Allow-Origin"] == "*"
    assert "Access-Control-Allow-Credentials" not in response.headers


def test_a_saved_hit_shows_up_live(desk: TestClient) -> None:
    assert "Nothing has arrived yet" in desk.get("/live").text
    collect(desk, sent(path="/products/low-tide", utm_source="instagram", utm_medium="paid"))
    page = desk.get("/live").text
    assert "/products/low-tide" in page
    assert "Paid social" in page


def test_what_a_visitor_sends_cannot_run_as_code(desk: TestClient) -> None:
    collect(desk, sent(path="/<script>alert(1)</script>"))
    response = desk.get("/live")
    assert "<script>" not in response.text
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]


def test_healthy_means_that_the_database_answers(desk: TestClient) -> None:
    response: httpx2.Response = desk.get("/health")
    assert response.json() == {"status": "ok"}
