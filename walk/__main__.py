"""The command of whoever does an audit."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

import typer
from playwright.async_api import Error, Page, async_playwright

from crolab.audit_folder import FACTS, PICTURES
from crolab.core.checks import Verdict
from crolab.core.rules import RULES
from crolab.facts import Facts
from walk.checkout import Buyer
from walk.shop import shop_at
from walk.tour import Photographs, walk

app = typer.Typer(pretty_exceptions_enable=False, add_completion=False)


def _address(text: str) -> str:
    """Written into the facts, so it may have neither a password in it nor a token."""
    parts = urlsplit(text)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise typer.BadParameter(f"{text!r} is no address such as https://shop.example")
    if "@" in parts.netloc or parts.query or parts.fragment:
        raise typer.BadParameter("no more than the shop and the folder of a language, please")
    return text.rstrip("/")


@app.command()
def main(
    shop: Annotated[
        str,
        typer.Argument(
            parser=_address, help="Its address, such as https://shop.example or …/en for a language"
        ),
    ],
    folder: Annotated[Path, typer.Argument(help="Where the facts and the pictures go")],
    *,
    email: Annotated[str, typer.Option(help="To sign in with, if the shop wants an account")],
    axe: Annotated[Path | None, typer.Option(help="axe.min.js, to look for barriers")] = None,
    code_at: Annotated[
        str, typer.Option(help="Where a test shop shows the code that it does not send")
    ] = "",
    on: Annotated[
        datetime | None,
        typer.Option(
            formats=["%Y-%m-%d"], help="The day to write down, if the shop plays on another one"
        ),
    ] = None,
    sandbox: Annotated[
        bool, typer.Option(help="Go without only in a shop of yours, if it cannot start otherwise")
    ] = True,
) -> None:
    """Walks from the home page to the page where somebody would pay, and buys nothing."""

    async def read_code(page: Page) -> str:
        if code_at:
            return await page.locator(code_at).inner_text()
        sent = f"the code that {email} has been sent"
        try:
            return str(await asyncio.to_thread(typer.prompt, sent.capitalize()))
        except typer.Abort as error:
            raise LookupError(f"nobody has typed {sent}") from error

    source = axe.read_text() if axe else None
    today = (on or datetime.now(UTC)).date()
    buyer = Buyer(email, read_code)
    missed: list[str] = []
    try:
        facts, photographs = asyncio.run(_walk(shop, buyer, source, today, sandbox=sandbox))
    except* (LookupError, Error) as errors:
        # Both devices may have been stopped by the same.
        missed.extend(dict.fromkeys(_reasons(errors)))
    if missed:
        for reason in missed:
            typer.echo(f"walk: {reason}", err=True)
        raise typer.Exit(1)
    _write(folder / PICTURES, photographs)
    (folder / FACTS).write_text(facts.model_dump_json(indent=2) + "\n")
    _tell(facts)


async def _walk(
    url: str, buyer: Buyer, axe: str | None, today: date, *, sandbox: bool
) -> tuple[Facts, Photographs]:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            executable_path=os.environ.get("CHROMIUM"), chromium_sandbox=sandbox
        )
        shop = shop_at(url, playwright, browser)
        return await walk(shop, buyer, axe=axe, today=today)


def _reasons(errors: BaseExceptionGroup[Exception]) -> Iterator[str]:
    """Of everything that was going on at the same time."""
    for error in errors.exceptions:
        if isinstance(error, BaseExceptionGroup):
            yield from _reasons(error)
        else:
            # What a shop has written may be in it, and a terminal obeys more than it shows.
            yield "".join(each for each in str(error) if each.isprintable() or each == "\n")


def _write(folder: Path, photographs: Photographs) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, picture in photographs.items():
        (folder / f"{name}.jpg").write_bytes(picture)
    others = sorted({each.stem for each in folder.glob("*.jpg")} - set(photographs))
    if others:
        typer.echo(f"walk: not of today, but still in {folder}: {', '.join(others)}", err=True)


def _tell(facts: Facts) -> None:
    seen = [(rule, rule.check(facts)) for rule in RULES]
    for rule, answer in seen:
        typer.echo(f"{answer.verdict:7} {rule.demands}. {answer.what}")
    broken = sum(answer.verdict is Verdict.BROKEN for _, answer in seen)
    typer.echo(f"\n{broken} of {len(seen)} rules are broken")


if __name__ == "__main__":
    app()
