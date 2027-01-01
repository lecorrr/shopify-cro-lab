"""The A/B tests as a page of the desk, and as a file for the client.

As long as a test runs the page has no result in it, not even one that nobody should look at.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import NamedTuple

from psycopg import Connection

from crolab.config import Desk
from crolab.contracts import Version
from crolab.core.counts import Sales, sales_of
from crolab.core.gains import Gain, gain_from
from crolab.core.means import Change, change_of
from crolab.core.outcomes import Group, Look, Outcome, Result, judge, look_at
from crolab.core.periods import Period
from crolab.db.orders import OrdersRead, count_orders, find_orders_read
from crolab.db.snapshot import at_one_moment
from crolab.db.trials import count_versions
from crolab.plans import Measure, Plan
from crolab.trials_folder import PlannedTrial
from crolab.web import words
from crolab.web.figures import scale_around_nothing
from crolab.web.render import Link, embedded, environment

_ENDED = {Outcome.WON, Outcome.LOST, Outcome.UNDECIDED}
_STEP = 0.1


@dataclass(frozen=True, slots=True)
class Tried:
    trial: PlannedTrial
    result: Result
    # Of the whole shop, in the weeks of the test.
    sales: Sales

    @property
    def plan(self) -> Plan:
        return self.trial.plan

    @property
    def change(self) -> Change | None:
        """The one that says whether it was won. None as long as nobody may know it."""
        if self.result.outcome not in _ENDED:
            return None
        return self.result.so_far.change(self.result.measure)

    @property
    def weeks_to_harm(self) -> int | None:
        found = [weeks for weeks, look in enumerate(self.result.mondays, 1) if look.harm]
        return found[0] if found else None


@dataclass(frozen=True, slots=True)
class TrialsReport:
    shop: str
    tried: Sequence[Tried]
    read: OrdersRead | None
    note: str | None = None


class Row(NamedTuple):
    """What those did who saw the one version, and what those did who saw the other."""

    what: str
    old: str
    new: str
    change: Change | None
    decides: bool


def load_trials(connection: Connection, desk: Desk, trials: Sequence[PlannedTrial]) -> TrialsReport:
    with at_one_moment(connection):
        read = find_orders_read(connection)
        tried = [_load(connection, trial, read) for trial in trials]
    return TrialsReport(desk.shop_name, tried, read, desk.note)


def _load(connection: Connection, trial: PlannedTrial, read: OrdersRead | None) -> Tried:
    plan = trial.plan

    def look(period: Period) -> Look:
        counts = count_versions(connection, trial.name, period.start, period.end)
        return look_at(counts, plan.device)

    until_each_monday = [Period(plan.begins, weeks) for weeks in range(1, plan.ran.weeks + 1)]
    mondays = [look(period) for period in until_each_monday if read and read.covers(period)]
    so_far = mondays[-1] if len(mondays) == plan.ran.weeks else look(plan.ran)
    return Tried(trial, judge(plan, mondays, so_far), sales_of(count_orders(connection, plan.ran)))


def render_trials(
    report: TrialsReport, *, nav: Sequence[Link] = (), style: str | None = None
) -> str:
    """With `style` the page needs nothing but itself, and can be sent as a file."""
    changes = [tried.change for tried in report.tried]
    return environment.get_template("trials.html").render(
        nav=nav,
        style=style,
        report=report,
        ended=words.how_they_ended(tried.result.outcome for tried in report.tried),
        overview=scale_around_nothing(filter(None, changes), _STEP),
        address_of=_embedded if style else _address,
        rows_of=_rows,
        mondays_of=_mondays,
        gain_of=_gain,
        scale_of=lambda changes: scale_around_nothing(filter(None, changes), _STEP),
        outcomes=words.OUTCOMES,
        measures=words.MEASURES,
        who=words.WHO,
        did={Measure.CART: "had something in the cart", Measure.ORDER: "ordered"},
    )


def _address(tried: Tried, version: Version) -> str:
    return f"/tests/{tried.trial.name}/{version}.jpg"


def _embedded(tried: Tried, version: Version) -> str:
    return embedded(tried.trial.pictures[version])


def _rows(tried: Tried) -> list[Row]:
    if tried.change is None:
        return []
    look, old, new = tried.result.so_far, tried.result.so_far.old, tried.result.so_far.new

    def row(what: str, measure: Measure, write: Callable[[Group], str]) -> Row:
        decides = measure is tried.result.measure
        return Row(what, write(old), write(new), look.change(measure), decides)

    return [
        row(
            "Had something in the cart", Measure.CART, lambda group: words.percent(group.had_a_cart)
        ),
        row("Ordered", Measure.ORDER, lambda group: words.percent(group.bought, 2)),
        Row(
            "Spent by each who ordered",
            words.euros(old.average_order.value, 2),
            words.euros(new.average_order.value, 2),
            change_of(old.average_order, new.average_order),
            decides=False,
        ),
        row(
            "Taken in from each visitor",
            Measure.REVENUE,
            lambda group: words.euros(group.per_visitor(Measure.REVENUE).value, 2),
        ),
    ]


def _mondays(tried: Tried) -> list[Change | None]:
    """How the one change that counts looked after each week. The page kept it until the end."""
    if tried.change is None:
        return []
    return [look.change(tried.result.measure) for look in tried.result.mondays]


def _gain(tried: Tried) -> Gain | None:
    if tried.result.outcome is not Outcome.WON or tried.result.measure is not Measure.ORDER:
        return None
    return gain_from(tried.result.so_far, tried.sales, tried.plan.ran.weeks)
