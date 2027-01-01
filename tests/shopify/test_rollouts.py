"""While an A/B test runs, one half of the visitors see its new version."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crolab.folders import FolderError
from lab.shopify.app import Shop, create_app
from lab.shopify.front.rollouts import COOKIE, YEAR

PRINT = "/products/eclipse"
LOW, HIGH = "product__about--below-the-text", "product__about--below-the-price"
# The button test is from 31 August to 27 September, and the next one begins on the day after.
IN_SEPTEMBER = datetime(2026, 9, 7, 12, tzinfo=UTC)
IN_OCTOBER = datetime(2026, 9, 28, tzinfo=UTC)
# The second test would have run until the 25th.
AFTER_IT_WAS_STOPPED = datetime(2026, 10, 19, tzinfo=UTC)
IN_JANUARY = datetime(2027, 1, 4, tzinfo=UTC)


def visitor(settings: Shop, moment: datetime) -> TestClient:
    return TestClient(create_app(settings, lambda: moment))


def test_half_of_the_visitors_get_the_new_version(settings: Shop) -> None:
    shop = create_app(settings, lambda: IN_SEPTEMBER)
    seen = Counter(TestClient(shop).get(PRINT).cookies[COOKIE] for _ in range(200))
    assert set(seen) == {"button-below-price.control", "button-below-price.treatment"}
    # Chance alone would be further off once in a million times.
    assert 65 < seen["button-below-price.treatment"] < 135


def test_the_version_is_kept_for_longer_than_any_test_takes(settings: Shop) -> None:
    page = visitor(settings, IN_SEPTEMBER).get(PRINT)
    assert f"Max-Age={YEAR};" in page.headers["Set-Cookie"]


@pytest.mark.parametrize(("version", "place"), [("control", LOW), ("treatment", HIGH)])
def test_whoever_comes_back_sees_the_same_version_again(
    settings: Shop, version: str, place: str
) -> None:
    client = visitor(settings, IN_SEPTEMBER)
    client.cookies[COOKIE] = f"button-below-price.{version}"
    for _ in range(8):
        page = client.get(PRINT)
        assert place in page.text
        assert COOKIE not in page.cookies


@pytest.mark.parametrize("version", ["control", "treatment"])
def test_the_page_tells_the_pixel_which_version_it_is(settings: Shop, version: str) -> None:
    client = visitor(settings, IN_SEPTEMBER)
    client.cookies[COOKIE] = f"button-below-price.{version}"
    told = client.get(PRINT).text.split("Shopify.analytics.publish(")[1].split("</script>")[0]
    assert '"button-below-price"' in told
    assert f'"{version}"' in told


@pytest.mark.parametrize(
    "moment", [datetime(2026, 8, 30, 23, 59, tzinfo=UTC), AFTER_IT_WAS_STOPPED, IN_JANUARY]
)
def test_while_no_test_runs_everybody_sees_the_same_and_nothing_is_kept(
    settings: Shop, moment: datetime
) -> None:
    page = visitor(settings, moment).get(PRINT)
    assert LOW in page.text
    assert "crolab:trial_seen" not in page.text
    assert COOKIE not in page.cookies


def test_the_version_of_an_earlier_test_says_nothing_about_the_next_one(settings: Shop) -> None:
    client = visitor(settings, IN_OCTOBER)
    client.cookies[COOKIE] = "button-below-price.treatment"
    page = client.get(PRINT)
    assert page.cookies[COOKIE].startswith("largest-size-first.")
    assert LOW in page.text


@pytest.mark.parametrize("moment", [IN_SEPTEMBER, IN_JANUARY])
def test_a_draft_can_be_looked_at_without_taking_part(settings: Shop, moment: datetime) -> None:
    page = visitor(settings, moment).get(f"{PRINT}?preview_theme_id=150000000101")
    assert HIGH in page.text
    assert COOKIE not in page.cookies


def test_a_draft_that_does_not_exist_is_the_shop_as_it_is(settings: Shop) -> None:
    assert LOW in visitor(settings, IN_JANUARY).get(f"{PRINT}?preview_theme_id=1").text


def test_a_shop_without_plans_does_not_open(settings: Shop, tmp_path: Path) -> None:
    (tmp_path / "trials").mkdir()
    with pytest.raises(FolderError, match="there is no folder with a plan"):
        create_app(settings.model_copy(update={"trials": tmp_path / "trials"}))
