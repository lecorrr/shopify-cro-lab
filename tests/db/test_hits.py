"""What becomes of a hit in the table."""

from datetime import timedelta
from decimal import Decimal

import pytest
from psycopg import Connection
from psycopg.rows import dict_row

from crolab.contracts import Device, HitName
from crolab.db.hits import save_hits
from tests.builders import CHECKOUT, NOON, hit

pytestmark = pytest.mark.integration


def test_nothing_of_a_hit_gets_lost(connection: Connection) -> None:
    everything = hit(
        HitName.CHECKOUT_COMPLETED,
        id="sh-0001",
        at="2026-09-09T14:00:00.120+02:00",
        visitor="b1946ac9",
        device=Device.TABLET,
        path="/checkouts",
        referrer="www.instagram.com",
        utm_source="instagram",
        utm_medium="paid_social",
        utm_campaign="autumn-walls",
        product="8101",
        variant="810103",
        quantity=2,
        amount="79.90",
        currency="EUR",
        checkout=CHECKOUT,
        country="NL",
    )
    save_hits(connection, [everything])
    with connection.cursor(row_factory=dict_row) as cursor:
        (row,) = cursor.execute("SELECT * FROM hits").fetchall()
    received_at = row.pop("received_at")
    assert received_at.tzinfo is not None
    assert row == {
        "hit_id": "sh-0001",
        "name": "checkout_completed",
        "step": 8,
        "happened_at": NOON + timedelta(milliseconds=120),
        "visitor_id": "b1946ac9",
        "device": "tablet",
        "channel": "Paid social",
        "path": "/checkouts",
        "referrer": "www.instagram.com",
        "utm_source": "instagram",
        "utm_medium": "paid_social",
        "utm_campaign": "autumn-walls",
        "product_id": 8101,
        "variant_id": 810103,
        "quantity": 2,
        "amount": Decimal("79.90"),
        "currency": "EUR",
        "checkout_token": CHECKOUT,
        "country": "NL",
        "trial": None,
        "version": None,
    }


def test_the_version_of_a_trial_is_kept(connection: Connection) -> None:
    save_hits(connection, [hit(HitName.TRIAL_SEEN, trial="low-button", version="treatment")])
    row = connection.execute("SELECT name, step, trial, version FROM hits").fetchone()
    assert row == ("trial_seen", 1, "low-button", "treatment")
