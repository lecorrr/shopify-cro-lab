"""An invented visit leaves the same hits as one that is walked through the shop with the pixel."""

import json
import re
import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from random import Random
from typing import Any

import pytest
from fastapi.testclient import TestClient

from crolab.contracts import Version
from lab.shopify.app import Shop, create_app
from lab.shopify.front.rollouts import COOKIE
from lab.shopify.store import stamp
from lab.shoppers.baskets import Basket
from lab.shoppers.crowd import Visit
from lab.shoppers.footsteps import Page, as_hit, pages_of, steps_on, walk
from lab.shoppers.storefront import Seen
from lab.shoppers.world import TODAY, Reached
from tests.shopify.customer import ADDRESS, Customer
from tests.shoppers.people import some_people

BROWSERS = {
    "phone": "Mozilla/5.0 (Linux; Android 16; Pixel 10) Chrome/143.0.0.0 Mobile Safari/537.36",
    "tablet": "Mozilla/5.0 (iPad; CPU OS 18_1 like Mac OS X) Mobile/15E148 Safari/604.1",
    "computer": "Mozilla/5.0 (X11; Linux x86_64) Chrome/143.0.0.0 Safari/537.36",
}


def _visits_of_every_kind() -> dict[str, Visit]:
    """By how far they got, and with what in the cart."""
    found: dict[str, Visit] = {}
    for visits in some_people(2_000, seed=4):
        for visit in visits:
            for kind in _kinds(visit):
                found.setdefault(kind, visit)
    return found


def _kinds(visit: Visit) -> Iterator[str]:
    if visit.has_old_basket:
        yield f"{visit.reached.name} with an old cart"
        return
    yield visit.reached.name
    if visit.reached >= Reached.CART and len(visit.basket.lines) == 3:
        yield "three prints"
    if visit.reached >= Reached.CART and visit.basket.lines[-1].quantity == 2:
        yield "two of a print"


VISITS = _visits_of_every_kind()


def test_there_are_visits_of_every_kind() -> None:
    old = {f"{reached.name} with an old cart" for reached in Reached if reached >= Reached.CART}
    assert set(VISITS) == set(Reached.__members__) | old | {"three prints", "two of a print"}


@pytest.mark.parametrize("kind", VISITS)
def test_a_visit_leaves_what_the_pixel_would_have_sent(customer: Customer, kind: str) -> None:
    visit = VISITS[kind]
    pages = list(pages_of(visit, f"{7:032x}", Random(2)))
    invented = [as_hit(step, visit, Random(3)) for step in steps_on(pages, visit.at, Random(4))]
    assert without_chance(invented) == without_chance(sent_by_the_pixel(customer, visit, pages))


@pytest.mark.parametrize("version", Version)
def test_while_a_test_runs_every_print_tells_its_version(settings: Shop, version: Version) -> None:
    client = TestClient(create_app(settings, lambda: datetime(2026, 9, 7, 12, tzinfo=UTC)))
    client.cookies[COOKIE] = f"button-below-price.{version}"
    visit = replace(VISITS["three prints"], seen=Seen("button-below-price", version))
    pages = list(pages_of(visit, f"{7:032x}", Random(2)))
    invented = [as_hit(step, visit, Random(3)) for step in steps_on(pages, visit.at, Random(4))]
    sent = sent_by_the_pixel(Customer(client), visit, pages)
    assert without_chance(invented) == without_chance(sent)
    assert [hit["version"] for hit in sent if hit["name"] == "trial_seen"] == [version] * 3


def test_an_order_changes_once_more_after_it_was_placed() -> None:
    walks = [walk(VISITS["ORDER"], Random(seed)) for seed in range(300)]
    orders = [each.order for each in walks if each.order]
    assert len(orders) == 300
    assert all(order.created_at < order.updated_at <= stamp(TODAY) for order in orders)
    cancelled = [order for order in orders if order.cancelled_at]
    assert 0 < len(cancelled) < 15
    assert all(order.cancelled_at == order.updated_at for order in cancelled)


def test_some_close_the_browser_before_the_page_that_thanks_them() -> None:
    names = [
        [step.told.name for step in walk(VISITS["ORDER"], Random(seed)).footsteps]
        for seed in range(300)
    ]
    closed_early = [seen for seen in names if "checkout_completed" not in seen]
    assert 0 < len(closed_early) < 20
    assert all(seen[-1] == "payment_info_submitted" for seen in closed_early)


def sent_by_the_pixel(customer: Customer, visit: Visit, pages: list[Page]) -> list[Any]:
    tags = visit.tags
    utm = {"utm_source": tags.source, "utm_medium": tags.medium, "utm_campaign": tags.campaign}
    way_here = {
        "search": "?" + "&".join(f"{name}={value}" for name, value in utm.items() if value),
        "referrer": f"https://{tags.referrer}/" if tags.referrer else "",
    }
    seen = [
        {
            "pathname": customer.path,
            "userAgent": BROWSERS[visit.visitor.device],
            "events": customer.events,
            **(way_here if number == 0 else {}),
        }
        for number, _ in enumerate(walked_again(customer, visit, pages))
    ]
    node = shutil.which("node")
    assert node is not None
    ran = subprocess.run(  # noqa: S603
        [node, "pixel/replay.js"],
        input=json.dumps(seen),
        capture_output=True,
        text=True,
        check=True,
    )
    hits: list[Any] = json.loads(ran.stdout)
    return hits


def walked_again(customer: Customer, visit: Visit, pages: list[Page]) -> Iterator[None]:
    """Does what brings the visitor to each of the pages, and stops there."""
    if visit.has_old_basket:
        fill_the_cart(customer, visit.basket)
    put_in = 0
    for page in pages:
        told = {each.name: each.details for each in page.events}
        match page.path.rsplit("/", 1)[-1]:
            case "cart" if "product_added_to_cart" in told:
                customer.add(int(told["product_added_to_cart"]["variant"]))
                put_in += 1
            case "cart" if put_in:
                customer.change(put_in, 2)
            case "information":
                customer.check_out(*(line.quantity for line in visit.basket.lines))
                customer.sign_in()
            case "shipping":
                home = ADDRESS | {"country": visit.visitor.country}
                customer.send(f"{customer.checkout}/information", home)
            case "payment" if "checkout_shipping_info_submitted" in told:
                customer.send(f"{customer.checkout}/shipping", {"option": "standard"})
            case "payment":
                customer.pay("2")
            case "thank-you":
                customer.pay()
            case _:
                customer.open(page.path)
        yield


def fill_the_cart(customer: Customer, basket: Basket) -> None:
    for number, line in enumerate(basket.lines, start=1):
        customer.add(line.variant)
        customer.change(number, line.quantity)


def without_chance(hits: list[Any]) -> list[Any]:
    """Without what is different every time: ids, moments, and the token of the checkout."""
    text = re.sub(r"\b[0-9a-f]{32}\b", "TOKEN", json.dumps(hits))
    return [
        {
            field: value
            for field, value in hit.items()
            if field not in {"id", "at", "visitor"} and value is not None
        }
        for hit in json.loads(text)
    ]
