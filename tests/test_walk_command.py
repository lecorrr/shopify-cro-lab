"""The command of the walk, as far as it needs no browser."""

from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import NoReturn

import pytest
from playwright.async_api import BrowserType, Error
from typer.testing import CliRunner, Result

from walk.__main__ import app
from walk.checkout import Buyer

type Walk = Callable[..., Result]


@pytest.fixture
def walk(tmp_path: Path) -> Walk:
    def walk(shop: str = "https://shop.example", *options: str, typed: str = "") -> Result:
        arguments = [shop, str(tmp_path), "--email", "you@example.com", *options]
        return CliRunner().invoke(app, arguments, input=typed)

    return walk


@pytest.mark.parametrize(
    "address",
    [
        "shop.example",
        "file:///etc/passwd",
        "https://you:secret@shop.example",
        "https://shop.example/?key=1",
        "https://shop.example/#top",
    ],
)
def test_an_address_is_that_of_a_shop_and_nothing_more(walk: Walk, address: str) -> None:
    refused = walk(address)
    assert refused.exit_code == 2
    assert "Invalid value" in refused.stderr


@pytest.mark.parametrize(
    ("typed", "says"),
    [
        ("123456\n", "signed in with 123456"),
        ("", "nobody has typed the code that you@example.com has been sent"),
    ],
)
def test_the_code_to_sign_in_with_is_asked_for(
    walk: Walk, monkeypatch: pytest.MonkeyPatch, typed: str, says: str
) -> None:
    async def sign_in(
        url: str, buyer: Buyer, axe: str | None, today: date, *, sandbox: bool
    ) -> NoReturn:
        raise LookupError(f"signed in with {await buyer.read_code(None)}")  # type: ignore[arg-type]

    monkeypatch.setattr("walk.__main__._walk", sign_in)
    done = walk(typed=typed)
    assert (done.exit_code, done.stderr) == (1, f"walk: {says}\n")


def test_the_day_is_today_unless_the_shop_plays_on_another_one(
    walk: Walk, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def look_at_the_calendar(*arguments: object, sandbox: bool) -> NoReturn:
        raise LookupError(str(arguments[-1]))

    monkeypatch.setattr("walk.__main__._walk", look_at_the_calendar)
    in_august = walk("https://shop.example", "--on", "2026-08-26")
    assert in_august.stderr == "walk: 2026-08-26\n"
    before = datetime.now(UTC).date()
    assert walk().stderr in {f"walk: {before}\n", f"walk: {datetime.now(UTC).date()}\n"}


def test_a_browser_has_its_sandbox_unless_somebody_says_no(
    walk: Walk, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def launch(_: BrowserType, **options: object) -> NoReturn:
        raise Error(f"\x1b[31msandbox: {options['chromium_sandbox']}")

    monkeypatch.setattr(BrowserType, "launch", launch)
    # Without what a terminal would obey.
    assert walk().stderr == "walk: [31msandbox: True\n"
    assert walk("https://shop.example", "--no-sandbox").stderr == "walk: [31msandbox: False\n"
