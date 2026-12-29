"""Makes pages of templates. The baseline is a page of the desk, and a file for the client."""

from __future__ import annotations

from base64 import b64encode
from dataclasses import dataclass
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from psycopg import Connection

from crolab.config import Desk
from crolab.contracts import Device
from crolab.core.baseline import STEPS_WITH_A_COUNTRY, Baseline, build_baseline
from crolab.core.funnel import NOBODY, Step
from crolab.db.hits import count_visits
from crolab.db.orders import count_orders, newest_update
from crolab.web import words
from crolab.web.figures import Scale, scale_for, weeks_figure

STATIC = Path(__file__).with_name("static")
FONT = "instrument-sans.woff2"
MOST_OPPORTUNITIES = 4

environment = Environment(
    loader=FileSystemLoader(Path(__file__).with_name("templates")),
    autoescape=True,
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
environment.filters |= words.FILTERS
environment.globals["version"] = version("shopify-cro-lab")


@dataclass(frozen=True, slots=True)
class Report:
    shop: str
    baseline: Baseline
    # The newest change of an order that the desk knows.
    known_until: datetime | None

    @property
    def is_complete(self) -> bool:
        return self.known_until is not None and self.known_until >= self.baseline.whole.period.end


def load_report(connection: Connection, desk: Desk) -> Report:
    period = desk.baseline
    baseline = build_baseline(
        period, count_visits(connection, period), count_orders(connection, period)
    )
    return Report(desk.shop_name, baseline, newest_update(connection))


def render_report(report: Report, *, style: str | None = None) -> str:
    """With `style` the page needs nothing but itself, and can be sent as a file."""
    baseline = report.baseline
    phone = baseline.devices.get(Device.PHONE, NOBODY)
    computer = baseline.devices.get(Device.COMPUTER, NOBODY)
    countries = baseline.countries
    return environment.get_template("baseline.html").render(
        style=style,
        report=report,
        baseline=baseline,
        phone=phone,
        computer=computer,
        steps=[(step, words.GOT_THIS_FAR[step]) for step in Step],
        doing=words.DOING,
        opportunities=baseline.opportunities[:MOST_OPPORTUNITIES],
        all_of_it=Scale(0, 1),
        checkout_steps=[(step, words.GOT_THIS_FAR[step]) for step in STEPS_WITH_A_COUNTRY],
        counted_with_a_country=[
            (step, words.GOT_THIS_FAR[step]) for step in (Step.DETAILS, *STEPS_WITH_A_COUNTRY)
        ],
        behind={(each.group, each.lag.step) for each in baseline.opportunities},
        in_checkout=scale_for(
            [
                funnel.went_on(step)
                for funnel in countries.values()
                for step in STEPS_WITH_A_COUNTRY
            ],
            step=0.1,
        ),
        of_channels=scale_for(
            [funnel.conversion for funnel in baseline.channels.values()], step=0.01
        ),
        weeks=weeks_figure(baseline.weeks, baseline.whole.funnel.conversion),
    )


def standalone_style() -> str:
    """The stylesheet with the font in it."""
    font = b64encode((STATIC / FONT).read_bytes()).decode()
    style = (STATIC / "desk.css").read_text(encoding="utf-8")
    return style.replace(f"/static/{FONT}", f"data:font/woff2;base64,{font}")
