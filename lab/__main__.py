"""Everything that is played on this machine: Shopify, its customers, and what really happened."""

from __future__ import annotations

import logging

import httpx2
import psycopg
import typer
import uvicorn
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from crolab.config import Desk
from crolab.shopify.admin import ClientCredentials
from lab.shopify.app import Shop, create_app
from lab.shoppers.check import compare
from lab.shoppers.delivery import DeskGone, deliver
from lab.shoppers.history import everybody
from lab.shoppers.truth import count

app = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False, add_completion=False)


class Addresses(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LAB_", frozen=True)

    client_id: str
    client_secret: SecretStr
    shop_url: str = "http://127.0.0.1:8940"
    desk_url: str = "http://127.0.0.1:8941"


@app.command()
def shop(host: str = "127.0.0.1", port: int = 8940) -> None:
    """The stand-in for Shopify, with the theme and the pixel of this repository."""
    settings = Shop()
    settings.database.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    uvicorn.run(create_app(settings), host=host, port=port, access_log=False)


@app.command()
def shoppers() -> None:
    """Ten weeks of customers. They come only once, however often this is run."""
    addresses = Addresses()
    secret = addresses.client_secret.get_secret_value()
    credentials = ClientCredentials(addresses.client_id, secret)
    with (
        httpx2.Client(base_url=addresses.shop_url, auth=credentials, timeout=60) as shop,
        httpx2.Client(base_url=addresses.desk_url, timeout=60) as desk,
    ):
        try:
            became = deliver(shop, desk)
        except DeskGone as gone:
            print(gone)
            raise typer.Exit(1) from gone
    print(
        f"{became['saved']:,} hits saved, {became['repeated']:,} the desk knew already, "
        f"{became['orders']:,} orders at the shop"
    )


@app.command()
def check() -> None:
    """Is what the desk has counted what really happened?"""
    desk = Desk()
    truth = count(everybody(), desk.baseline.monday, desk.baseline.last_day)
    with psycopg.connect(desk.database_url.get_secret_value()) as connection:
        figures = compare(connection, desk.baseline, truth)

    print(f"{desk.baseline.monday:%-d %B} to {desk.baseline.last_day:%-d %B %Y}\n")
    print(f"{'':46}{'the desk':>14}{'the truth':>14}")
    for figure in figures:
        ending = "" if figure.is_equal else "  <- wrong"
        print(f"{figure.what:46}{figure.desk:14,}{figure.truth:14,}{ending}")
    wrong = sum(not figure.is_equal for figure in figures)
    print(f"\n{len(figures) - wrong} of {len(figures)} equal what really happened.")

    seen = sum(truth.visits.values())
    bought = truth.everybody_who_bought / truth.everybody
    print(
        f"\nWhat no shop can know: with those who were not counted there were {truth.everybody:,} "
        f"visits,\nand {bought:.2%} of them bought. The pixel saw {seen / truth.everybody:.0%} "
        f"of them."
    )
    raise typer.Exit(1 if wrong else 0)


if __name__ == "__main__":
    app()
