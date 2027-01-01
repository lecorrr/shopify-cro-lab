from typing import Any

import pytest
from pydantic import ValidationError

from crolab.contracts import Hit, Version
from scripts.hit_type import TARGET, declaration

HIT: dict[str, Any] = {
    "id": "3f0c2a9e-0001",
    "name": "product_added_to_cart",
    "at": "2026-09-07T10:00:00.120Z",
    "visitor": "b1946ac9-2ad4",
    "device": "phone",
    "path": "/products/low-tide",
    "product": "8101",
    "variant": "810103",
    "quantity": 1,
    "amount": 49.95,
    "currency": "EUR",
}
TRIAL_SEEN = {"name": "trial_seen", "trial": "low-button", "version": "treatment"}


def test_a_hit_as_the_pixel_sends_it() -> None:
    hit = Hit.model_validate(HIT)
    assert str(hit.amount) == "49.95"
    assert hit.at.utcoffset() is not None
    assert Hit.model_validate(HIT | TRIAL_SEEN).version is Version.TREATMENT


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"email": "a@example.com"}, "Extra inputs are not permitted"),
        ({"name": "clicked"}, "Input should be 'page_viewed'"),
        ({"at": "2026-09-07T10:00:00"}, "should have timezone info"),
        ({"visitor": "a b"}, "should match pattern"),
        ({"path": "https://elsewhere.example/"}, "should match pattern"),
        ({"amount": -1}, "greater than or equal to 0"),
        ({"amount": 1.234}, "no more than 2 decimal places"),
        ({"product": "gid://shopify/Product/8101"}, "should match pattern"),
        ({"product": "9" * 19}, "should match pattern"),
        ({"country": "Netherlands"}, "should match pattern"),
        ({"name": "checkout_started"}, "without the token of its checkout"),
        ({"trial": "low-button", "version": "control"}, "belong to trial_seen"),
        ({"name": "trial_seen"}, "and both of them"),
        ({"name": "trial_seen", "trial": "low-button"}, "and both of them"),
        ({"name": "trial_seen", "version": "control"}, "and both of them"),
        (TRIAL_SEEN | {"trial": "../etc"}, "should match pattern"),
        (TRIAL_SEEN | {"trial": "a" * 61}, "at most 60 characters"),
        (TRIAL_SEEN | {"version": "both"}, "Input should be 'control' or 'treatment'"),
    ],
)
def test_what_a_hit_may_not_be(change: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        Hit.model_validate(HIT | change)


def test_a_name_that_is_too_long_is_cut_and_the_hit_still_counts() -> None:
    long = {"path": "/pages/" + "a" * 500, "utm_campaign": "autumn walls \n\x00" + "b" * 500}
    hit = Hit.model_validate(HIT | long)
    assert hit.path == "/pages/" + "a" * 293
    assert hit.utm_campaign == "autumn walls   " + "b" * 85


def test_the_pixel_is_checked_against_this_contract() -> None:
    assert TARGET.read_text(encoding="utf-8") == declaration(), "run `make schema`"
