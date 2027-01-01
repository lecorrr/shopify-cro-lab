from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date, timedelta, timezone
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from crolab.config import Desk
from crolab.contracts import Device, HitName
from crolab.web.app import create_app
from crolab.web.collect import MOST_BYTES, MOST_HITS
from tests.builders import NOON, hit
from tests.conftest import Database

pytestmark = pytest.mark.integration


@pytest.fixture
def desk(database: Database) -> Iterator[TestClient]:
    settings = Desk(
        database_url=database.desk,  # type: ignore[arg-type]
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


OFFSETS = st.integers(-1439, 1439).map(lambda minutes: timezone(timedelta(minutes=minutes)))
WORDS = st.text(st.sampled_from("aZ é€🖼\x00\n\x7f\ud800"), max_size=400)
TOKENS = st.text(st.sampled_from("aZ0-_.:/=%é\x00 "), min_size=1, max_size=300)
NUMBERS = st.sampled_from([0, 10**6 + 1, 10**18 - 1, 10**18, 2**63, 10**20]) | st.integers(0)
ODD = {
    "id": TOKENS,
    "name": st.sampled_from(HitName),
    "at": OFFSETS.map(lambda offset: NOON.astimezone(offset).isoformat()),
    "visitor": TOKENS,
    "device": st.sampled_from(Device),
    "path": WORDS.map("/{}".format),
    "referrer": WORDS,
    "utm_source": WORDS,
    "utm_medium": WORDS,
    "utm_campaign": WORDS,
    "product": NUMBERS.map(str),
    "variant": NUMBERS.map(str),
    "quantity": NUMBERS,
    "amount": NUMBERS | st.floats(0) | st.decimals(0, 10**12, places=2).map(str),
    "currency": st.sampled_from(["EUR", "eur", "\x00\x00\x00", ""]),
    "checkout": TOKENS,
    "country": st.sampled_from(["NL", "nl", "\x00\x00", ""]),
    "trial": TOKENS | st.sampled_from(["low-button", "a" * 61]),
    "version": st.sampled_from(["control", "treatment", "both", ""]),
}
# An A/B test and its version are in no other hit.
IN_A_TRIAL = {"name": "trial_seen", "trial": "low-button", "version": "control"}


@pytest.mark.parametrize("field", ODD)
def test_whatever_the_contract_lets_through_the_table_takes(desk: TestClient, field: str) -> None:
    """Otherwise one hit would keep all others of its request out, and the pixel would try again."""

    @given(ODD[field])
    @settings(max_examples=60, deadline=None)
    def send(odd: object) -> None:
        usual = sent(amount="79.90", currency="EUR")
        one = usual | (IN_A_TRIAL if field in IN_A_TRIAL else {}) | {field: odd}
        response = desk.post("/collect", content=json.dumps({"hits": [one]}))
        assert response.status_code == 200, response.text

    send()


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
        (b'{"hits": ' + b"[" * 100_000, 400),
        (b'{"hits": [' + b",".join([b"1"] * (MOST_HITS + 1)) + b"]}", 413),
        (b" " * (MOST_BYTES + 1), 413),
    ],
)
def test_what_is_not_a_batch_of_hits_is_refused(desk: TestClient, body: bytes, status: int) -> None:
    response = desk.post("/collect", content=body)
    assert response.status_code == status
    # A pixel that may not read the refusal would take it for a dead network, and try for ever.
    assert response.headers["Access-Control-Allow-Origin"] == "*"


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
    collect(desk, sent(name=HitName.TRIAL_SEEN, trial="low-button", version="treatment"))
    page = desk.get("/live").text
    assert "/products/low-tide" in page
    assert "Paid social" in page
    assert "low-button, treatment" in page


def test_what_a_visitor_sends_cannot_run_as_code(desk: TestClient) -> None:
    collect(desk, sent(path="/<script>alert(1)</script>"))
    response = desk.get("/live")
    assert "<script>" not in response.text
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]


def test_healthy_means_that_the_database_answers(desk: TestClient) -> None:
    response: httpx2.Response = desk.get("/health")
    assert response.json() == {"status": "ok"}
