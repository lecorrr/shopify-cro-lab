"""Everything that is played on this machine: Shopify, its customers, and what really happened."""

from __future__ import annotations

import logging
from pathlib import Path

import httpx2
import psycopg
import typer
import uvicorn
from pydantic import DirectoryPath, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from crolab.audit_folder import read_audit
from crolab.config import Desk
from crolab.core.outcomes import Outcome
from crolab.plans import Measure
from crolab.shopify.admin import ClientCredentials
from crolab.trials_folder import read_plans, read_trials
from crolab.web.audit import load_audit
from crolab.web.trials import load_trials
from lab.shopify.app import Shop, create_app
from lab.shoppers.audited import Found, find_mistakes
from lab.shoppers.check import Figure, compare
from lab.shoppers.delivery import DeskGone, deliver
from lab.shoppers.history import everybody
from lab.shoppers.mending import what_mending_brings
from lab.shoppers.repeats import TIMES, FalseAlarms
from lab.shoppers.storefront import Timetable
from lab.shoppers.tested import Comparison, hold_against_truth, two_that_are_the_same
from lab.shoppers.truth import Truth, count
from lab.shoppers.world import Mistake

app = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False, add_completion=False)


class Addresses(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LAB_", frozen=True)

    client_id: str
    client_secret: SecretStr
    shop_url: str = "http://127.0.0.1:8940"
    desk_url: str = "http://127.0.0.1:8941"
    trials: DirectoryPath = Path("trials")


@app.command()
def shop(host: str = "127.0.0.1", port: int = 8940) -> None:
    """The stand-in for Shopify, with the theme and the pixel of this repository."""
    settings = Shop()
    settings.database.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    uvicorn.run(create_app(settings), host=host, port=port, access_log=False)


@app.command()
def shoppers() -> None:
    """23 weeks of customers. They come only once, however often this is run."""
    addresses = Addresses()
    secret = addresses.client_secret.get_secret_value()
    credentials = ClientCredentials(addresses.client_id, secret)
    with (
        httpx2.Client(base_url=addresses.shop_url, auth=credentials, timeout=60) as shop,
        httpx2.Client(base_url=addresses.desk_url, timeout=60) as desk,
    ):
        try:
            became = deliver(shop, desk, everybody(Timetable(read_plans(addresses.trials))))
        except DeskGone as gone:
            print(gone)
            raise typer.Exit(1) from gone
    print(
        f"{became['saved']:,} hits saved, {became['repeated']:,} the desk knew already, "
        f"{became['orders']:,} orders at the shop"
    )


@app.command()
def check() -> None:
    """Is what the desk has counted what really happened, and has the audit found every mistake?

    What an A/B test says may be wrong although everything is right, so that is only shown.
    """
    desk = Desk()
    trials = read_trials(desk.trials) if desk.trials else []
    plans = {trial.name: trial.plan for trial in trials}
    truth = count(everybody(Timetable(plans)), desk.baseline, plans)
    found = None
    with psycopg.connect(desk.database_url.get_secret_value(), autocommit=True) as connection:
        figures = compare(connection, desk.baseline, plans, truth)
        tried = load_trials(connection, desk, trials).tried
        if desk.audit:
            audit = load_audit(connection, desk, read_audit(desk.audit)).audit
            found = find_mistakes(audit, what_mending_brings(truth.newcomers))

    print(f"{desk.baseline.monday:%-d %B} to {desk.baseline.last_day:%-d %B %Y}\n")
    is_right = _print_figures(figures)
    _print_everybody(truth)
    if found is not None:
        is_right &= _print_mistakes(found)
    if tested := hold_against_truth(tried, truth.takers, Timetable(plans)):
        _print_tests(tested)
        _print_false_alarms(two_that_are_the_same(tested[0]))
    raise typer.Exit(0 if is_right else 1)


def _print_figures(figures: list[Figure]) -> bool:
    print(f"{'':46}{'the desk':>14}{'the truth':>14}")
    for figure in figures:
        ending = "" if figure.is_equal else "  <- wrong"
        print(f"{figure.what:46}{figure.desk:14,}{figure.truth:14,}{ending}")
    right = sum(figure.is_equal for figure in figures)
    print(f"\n{right} of {len(figures)} equal what really happened.")
    if right < len(figures):
        print(
            "Was a plan or this program changed after the customers had come? Then they have to "
            "come anew:\nmake destroy, and make demo."
        )
    return right == len(figures)


def _print_everybody(truth: Truth) -> None:
    seen = sum(truth.visits.values())
    bought = truth.everybody_who_bought / truth.everybody
    print(
        f"\nWhat no shop can know: with those who were not counted there were {truth.everybody:,} "
        f"visits,\nand {bought:.2%} of them bought. The pixel saw {seen / truth.everybody:.0%} "
        f"of them."
    )


def _print_mistakes(found: list[Found]) -> bool:
    print(f"\n{'What it brings to mend one of them alone':46}{'more orders':>16}{'place':>16}")
    print(f"{'':46}{'audit':>8}{'truth':>8}{'audit':>8}{'truth':>8}")
    for each in found:
        said = "?" if each.said is None else f"{each.said:+.0%}"
        place = "?" if each.place is None else each.place
        print(f"{each.mistake:46}{said:>8}{each.really:+8.0%}{place:>8}{each.really_at:8}")
    for mistake in set(Mistake) - {each.mistake for each in found}:
        print(f"{mistake:46}  <- the audit does not know of it")
    print(f"\nThe audit has found {len(found)} of {len(Mistake)} mistakes.")
    return len(found) == len(Mistake)


def _print_tests(tested: list[Comparison]) -> None:
    print(f"\n{'What a new version changes':46}{'carts':>16}{'orders':>16}{'revenue':>16}")
    print(f"{'':46}{f'{"test":>8}{"truth":>8}' * len(Measure)}")
    for each in tested:
        changes = (f"{_said(each, measure):>8}{each.really[measure]:+8.1%}" for measure in Measure)
        print(f"{each.plan.title:46}{''.join(changes)}")

    ends = (Outcome.WON, Outcome.LOST, Outcome.UNDECIDED, Outcome.VOID)
    print(f"\n{f'How {TIMES:,} tests like it would end':46}{''.join(f'{end:>12}' for end in ends)}")
    for each in tested:
        print(f"{each.plan.title:46}{''.join(f'{each.ends[end]:12,}' for end in ends)}")


def _said(tested: Comparison, measure: Measure) -> str:
    said = tested.said.get(measure)
    return f"{said:+.1%}" if said is not None else "?"


def _print_false_alarms(found: FalseAlarms) -> None:
    print(f"\nOf {TIMES:,} tests of two versions that are the same, so many find a difference")
    print(f"{'  judged once, after the last day':46}{found.judged_once:16,}")
    print(f"{'  looked at every day, until there is one':46}{found.looked_at_every_day:16,}")
    print(f"{'  judged by our rules':46}{found.by_our_rules:16,}")


if __name__ == "__main__":
    app()
