"""What an audit has to say: which rules a shop breaks, what that costs, and what to do first."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import IntEnum

from crolab.core.checks import Seen, Verdict
from crolab.core.counts import DayOfOrders, PathCount, Sales, funnel_of, sales_of
from crolab.core.funnel import Funnel, Step
from crolab.core.periods import Period
from crolab.core.rules import BY_KEY, RULES, Rule
from crolab.core.trials import Trial, plan_trial
from crolab.core.worth import Evidence, Worth, find_worth
from crolab.facts import Facts
from crolab.findings import Finding, Findings, How

DAYS_IN_A_MONTH = 365.25 / 12


@dataclass(frozen=True, slots=True)
class Answer:
    rule: Rule
    seen: Seen

    @property
    def is_broken(self) -> bool:
        return self.seen.verdict is Verdict.BROKEN


@dataclass(frozen=True, slots=True)
class Gain:
    """In a month like those that were counted."""

    orders: float
    revenue: Decimal
    # The true number of orders lies between these two, 95 times out of 100, if nothing but chance
    # has moved it. None if only a survey knows it.
    likely: tuple[float, float] | None


class Group(IntEnum):
    COUNTED = 1
    # By law, whatever it brings.
    REQUIRED = 2
    UNCOUNTED = 3


@dataclass(frozen=True, slots=True)
class Idea:
    finding: Finding
    answers: tuple[Answer, ...]
    # Both None if nobody can say it before it was tried.
    worth: Worth | None
    gain: Gain | None
    trial: Trial | None

    @property
    def group(self) -> Group:
        if self.finding.how is How.MUST:
            return Group.REQUIRED
        return Group.COUNTED if self.worth else Group.UNCOUNTED

    @property
    def score(self) -> float:
        """Orders a month that we count on, for every day of work."""
        if self.worth is None or self.gain is None:
            return 0
        return self.gain.orders * self.worth.doubt.confidence / float(self.finding.days)


@dataclass(frozen=True, slots=True)
class Audit:
    facts: Facts
    period: Period
    answers: tuple[Answer, ...]
    # Group by group, and in each of them what brings most for a day of work comes first.
    ideas: tuple[Idea, ...]
    also_seen: tuple[str, ...]
    # Of the whole shop at once. None if nobody has ordered.
    trial: Trial | None

    @property
    def kept(self) -> list[Answer]:
        return [answer for answer in self.answers if answer.seen.verdict is Verdict.HOLDS]

    @property
    def unseen(self) -> list[Answer]:
        return [answer for answer in self.answers if answer.seen.verdict is Verdict.UNSEEN]


def answer_all(facts: Facts) -> tuple[Answer, ...]:
    return tuple(Answer(rule, rule.check(facts)) for rule in RULES)


def find_contradictions(facts: Facts, findings: Findings) -> list[str]:
    """Between what the walk has seen and what somebody has written about it."""
    broken = {answer.rule.key for answer in answer_all(facts) if answer.is_broken}
    spoken_of = {rule for finding in findings.findings for rule in finding.rules}
    known = {rule.key for rule in RULES}
    return [
        *(f"no finding speaks of {rule}, which is broken" for rule in sorted(broken - spoken_of)),
        *(f"a finding speaks of {rule}, which is no rule" for rule in sorted(spoken_of - known)),
        *(
            f"a finding speaks of {rule}, which is not broken"
            for rule in sorted(spoken_of & known - broken)
        ),
    ]


def build_audit(
    period: Period,
    facts: Facts,
    findings: Findings,
    paths: Sequence[PathCount],
    days: Iterable[DayOfOrders],
) -> Audit:
    sales, whole = sales_of(days), funnel_of(paths)
    answers = answer_all(facts)
    evidence = Evidence(facts, paths, findings.free_delivery_from)

    def idea(finding: Finding) -> Idea:
        # As long as nobody has read an order, a share of all orders says nothing.
        worth = find_worth(finding.rules, evidence) if sales.orders else None
        return Idea(
            finding=finding,
            answers=tuple(answer for answer in answers if answer.rule.key in finding.rules),
            worth=worth,
            gain=_gain(worth, sales, period) if worth else None,
            trial=_plan(finding, worth, whole, period) if finding.how is How.TEST else None,
        )

    ideas = sorted(map(idea, findings.findings), key=lambda each: (each.group, -each.score))
    return Audit(
        facts=facts,
        period=period,
        answers=answers,
        ideas=tuple(ideas),
        also_seen=findings.also_seen,
        trial=plan_trial(whole, Step.VISIT, None, period.weeks),
    )


def _gain(worth: Worth, sales: Sales, period: Period) -> Gain:
    a_month = sales.orders * DAYS_IN_A_MONTH / (7 * period.weeks)
    orders, likely = worth.more_orders * a_month, worth.likely
    return Gain(
        orders=orders,
        revenue=Decimal(orders) * _average_order(worth, sales),
        likely=(likely[0] * a_month, likely[1] * a_month) if likely else None,
    )


def _average_order(worth: Worth, sales: Sales) -> Decimal:
    """Of those who meet the mistake. Whoever pays for the delivery, say, buys for less."""
    met = worth.gap.met if worth.gap else None
    if met and (ordered := met.reached(Step.ORDER)):
        return met.revenue / ordered
    return sales.average_order or Decimal(0)


def _plan(finding: Finding, worth: Worth | None, whole: Funnel, period: Period) -> Trial | None:
    if worth is None:
        return plan_trial(whole, BY_KEY[finding.rules[0]].step, None, period.weeks)
    if worth.gap is None:
        more = worth.more_orders * whole.reached(Step.ORDER)
        return plan_trial(whole, worth.step, more, period.weeks)
    return plan_trial(worth.gap.met, worth.step, worth.gap.more_orders, period.weeks)
