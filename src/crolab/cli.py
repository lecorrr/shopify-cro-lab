"""The commands. Each reads from the environment what it needs, see crolab.config."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from pathlib import Path

import httpx2
import psycopg
import typer
import uvicorn
from pydantic import ValidationError
from pydantic_settings import BaseSettings

from crolab.audit_folder import read_audit
from crolab.config import Desk, Owner, ShopifyAccess
from crolab.db.schema import migrate as migrate_schema
from crolab.folders import FolderError
from crolab.refresh import refresh as refresh_desk
from crolab.shopify.admin import AdminApi, ClientCredentials, ShopifyError
from crolab.trials_folder import read_trials
from crolab.web.app import create_app
from crolab.web.audit import load_audit, render_audit
from crolab.web.render import load_report, render_report, standalone_style
from crolab.web.trials import load_trials, render_trials

app = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False, add_completion=False)


@app.callback()
def _logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)


@app.command("version")
def show_version() -> None:
    """Which version this is."""
    print(version("shopify-cro-lab"))


@app.command()
def migrate() -> None:
    """Bring the tables up to date."""
    migrate_schema(_read(Owner).owner_database_url.get_secret_value())


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8941) -> None:
    """The collector and the pages."""
    try:
        desk = create_app(_read(Desk))
    except FolderError as error:
        raise _stop(*error.wrong) from None
    uvicorn.run(desk, host=host, port=port, access_log=False)


@app.command()
def refresh() -> None:
    """Read new and changed orders from Shopify, and put the hits together to visits."""
    desk, access, now = _read(Desk), _read(ShopifyAccess), datetime.now(UTC)
    shown_since = now - timedelta(days=access.oldest_order_days)
    credentials = ClientCredentials(access.client_id, access.client_secret.get_secret_value())
    with (
        httpx2.Client(base_url=access.shop_url, auth=credentials, timeout=30) as client,
        psycopg.connect(desk.database_url.get_secret_value(), autocommit=True) as connection,
    ):
        try:
            read = refresh_desk(AdminApi(client), connection, desk.baseline.start, now, shown_since)
        except ShopifyError as error:
            raise _stop(str(error)) from None
    print(f"{read:,} orders read, visits are up to date")


@app.command()
def report() -> None:
    """Print the baseline as one HTML file that can be sent to the client."""
    desk = _read(Desk)
    with psycopg.connect(desk.database_url.get_secret_value(), autocommit=True) as connection:
        typer.echo(render_report(load_report(connection, desk), style=standalone_style()))


@app.command()
def audit() -> None:
    """Print the audit as one HTML file that can be sent to the client."""
    desk = _read(Desk)
    folder = _read_folder("CROLAB_AUDIT", desk.audit, read_audit)
    with psycopg.connect(desk.database_url.get_secret_value(), autocommit=True) as connection:
        typer.echo(render_audit(load_audit(connection, desk, folder), style=standalone_style()))


@app.command("tests")
def trials() -> None:
    """Print the A/B tests as one HTML file that can be sent to the client."""
    desk = _read(Desk)
    planned = _read_folder("CROLAB_TRIALS", desk.trials, read_trials)
    with psycopg.connect(desk.database_url.get_secret_value(), autocommit=True) as connection:
        typer.echo(render_trials(load_trials(connection, desk, planned), style=standalone_style()))


def _read[Settings: BaseSettings](settings: type[Settings]) -> Settings:
    try:
        return settings()
    except ValidationError as error:
        raise _stop(
            *(
                f"{'_'.join(['CROLAB', *map(str, problem['loc'])]).upper()}: {problem['msg']}"
                for problem in error.errors(include_input=False)
            )
        ) from None


def _read_folder[Read](setting: str, folder: Path | None, read: Callable[[Path], Read]) -> Read:
    if folder is None:
        raise _stop(f"{setting}: this page is made of a folder, and there is none")
    try:
        return read(folder)
    except FolderError as error:
        raise _stop(*error.wrong) from None


def _stop(*reasons: str) -> typer.Exit:
    for reason in reasons:
        typer.echo(reason, err=True)
    return typer.Exit(2)


if __name__ == "__main__":
    app()
