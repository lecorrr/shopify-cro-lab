"""The stand-in tells the pixel what Shopify would. Shopify publishes the shapes as types."""

import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from crolab.contracts import HitName
from tests.shopify.customer import ADDRESS, Customer

SHOPIFY = Path("node_modules/@shopify/web-pixels-extension").resolve()
COMPILER = Path("node_modules/.bin/tsc").resolve()


@pytest.fixture
def heard(customer: Customer) -> dict[str, Any]:
    """Everything that a pixel hears from the front page to the order."""
    events: list[dict[str, Any]] = []
    steps: list[Callable[[], object]] = [
        lambda: customer.open("/collections/shapes"),
        lambda: customer.open("/products/eclipse"),
        customer.add,
        customer.check_out,
        customer.sign_in,
        lambda: customer.send(f"{customer.checkout}/information", ADDRESS),
        lambda: customer.send(f"{customer.checkout}/shipping", {"option": "standard"}),
        customer.pay,
    ]
    for step in steps:
        step()
        events += customer.events
    return {event["name"]: event["data"] for event in events}


def errors(events: dict[str, Any], folder: Path) -> str:
    lines = [
        f"const e{n}: PixelEvents['{name}']['data'] = {json.dumps(data)};"
        for n, (name, data) in enumerate(events.items())
    ]
    kinds = "import type { PixelEvents } from '@shopify/web-pixels-extension';"
    used = f"export default [{', '.join(f'e{n}' for n in range(len(lines)))}];"
    (folder / "events.ts").write_text("\n".join([kinds, *lines, used]))
    options = {
        "strict": True,
        "noEmit": True,
        "skipLibCheck": True,
        "module": "esnext",
        "moduleResolution": "bundler",
        "paths": {"@shopify/web-pixels-extension": [str(SHOPIFY)]},
    }
    config = folder / "tsconfig.json"
    config.write_text(json.dumps({"compilerOptions": options, "files": ["events.ts"]}))
    if not COMPILER.exists():
        pytest.fail("there is no TypeScript, run `npm ci`")
    ran = subprocess.run(  # noqa: S603
        [COMPILER, "--project", config], capture_output=True, text=True, check=False
    )
    return ran.stdout


def test_an_order_tells_the_pixel_of_everything_that_it_listens_to(heard: dict[str, Any]) -> None:
    told_by_the_theme = {HitName.TRIAL_SEEN}
    assert set(heard) == set(HitName) - told_by_the_theme


def test_the_events_have_the_shapes_that_shopify_publishes(
    heard: dict[str, Any], tmp_path: Path
) -> None:
    assert errors(heard, tmp_path) == ""


def test_the_compiler_would_notice_a_field_that_is_missing(
    heard: dict[str, Any], tmp_path: Path
) -> None:
    del heard["checkout_started"]["checkout"]["token"]
    heard["cart_viewed"]["cart"]["currency"] = "EUR"
    found = errors(heard, tmp_path)
    assert "Property 'token' is missing" in found
    assert "does not exist in type 'Cart'" in found
