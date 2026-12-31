from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from crolab.core.audit import Audit, Group, build_audit, find_contradictions
from crolab.core.counts import DayOfOrders, PathCount
from crolab.core.funnel import Step
from crolab.core.lags import likely_lost
from crolab.core.periods import Period
from crolab.core.trials import Trial, smallest_seen
from crolab.facts import Facts
from crolab.findings import Finding, Findings, How
from tests.core.builders import checkout, facts, finding, paths, product

FOUR_WEEKS = Period(date(2026, 9, 7), 4)
WANTS_AN_ACCOUNT = checkout(
    total="29.00", stops=[{"page": page, "amounts": []} for page in ("sign-in", "payment")]
)
# Whoever begins with the first product pays €50, and with the second one €80.
A_SHOP = (
    paths(6000, Step.PRODUCT, first_product=8101),
    paths(400, Step.CART, first_product=8101),
    paths(200, Step.ORDER, first_product=8101, revenue=Decimal(10_000)),
    paths(5000, Step.PRODUCT, first_product=8102),
    paths(700, Step.CART, first_product=8102),
    paths(300, Step.ORDER, first_product=8102, revenue=Decimal(24_000)),
)
SOLD_OUT_AT_FIRST: dict[str, Any] = {
    "products": [product(opens_in_stock=False), product(id="8102", title="Ridge Line")]
}
# Shopify knows more orders than the pixel has seen, of €70 each.
ORDERS = DayOfOrders(date(2026, 9, 9), 1000, 500, Decimal(70_000), Decimal(3000))
# Four weeks are 28 days, and a month has 30.4.
A_MONTH = 30.4375 / 28


def audit_of(*findings: Finding, counts: tuple[PathCount, ...] = A_SHOP, **found: Any) -> Audit:
    return build_audit(
        FOUR_WEEKS, facts(**found), Findings(findings=findings), list(counts), [ORDERS]
    )


def test_what_a_mistake_costs_is_told_for_a_month_of_all_orders() -> None:
    (idea,) = audit_of(finding("opens-in-stock"), **SOLD_OUT_AT_FIRST).ideas
    assert idea.worth
    assert idea.gain
    # 600 carts of 6,600 visits would be 1,100, and so 366.7 orders instead of 200, of 500 in all.
    assert idea.worth.more_orders == pytest.approx((200 * 1100 / 600 - 200) / 500)
    assert idea.gain.orders == pytest.approx(1000 / 3 * A_MONTH)
    assert idea.score == pytest.approx(1000 / 3 * A_MONTH * 0.8)
    # What chance does to 167 more orders of 500, it does to 333 of 1,000.
    likely = likely_lost(500 / 3, idea.worth.gap.lag, idea.worth.gap.met) if idea.worth.gap else ()
    assert likely
    assert idea.gain.likely == pytest.approx([2 * orders * A_MONTH for orders in likely])


def test_whoever_is_won_pays_what_those_pay_who_meet_the_mistake() -> None:
    (sold_out,) = audit_of(finding("opens-in-stock"), **SOLD_OUT_AT_FIRST).ideas
    (account,) = audit_of(finding("no-account-needed"), checkout=WANTS_AN_ACCOUNT).ideas
    assert sold_out.gain
    assert account.gain
    assert float(sold_out.gain.revenue) == pytest.approx(50 * sold_out.gain.orders)
    # Everybody meets this one. So it is what an order brings on average.
    assert float(account.gain.revenue) == pytest.approx(70 * account.gain.orders)
    assert account.gain.likely is None


def test_as_long_as_no_order_was_read_nobody_can_say_what_a_mistake_costs() -> None:
    findings = Findings(findings=(finding("opens-in-stock", how=How.TEST, expect="More carts."),))
    seen = facts(**SOLD_OUT_AT_FIRST)
    (idea,) = build_audit(FOUR_WEEKS, seen, findings, list(A_SHOP), []).ideas
    assert (idea.worth, idea.gain, idea.score, idea.group) == (None, None, 0, Group.UNCOUNTED)
    assert idea.trial


def test_the_most_for_a_day_of_work_comes_first_and_then_the_law_and_the_uncounted() -> None:
    audit = audit_of(
        finding("shown-to-scale"),
        finding("opens-in-stock", days=8),
        finding("says-who-runs-it", how=How.MUST),
        finding("no-account-needed", days=2),
        checkout=WANTS_AN_ACCOUNT,
        **SOLD_OUT_AT_FIRST,
    )
    assert [(idea.finding.rules[0], idea.group) for idea in audit.ideas] == [
        ("no-account-needed", Group.COUNTED),
        ("opens-in-stock", Group.COUNTED),
        ("says-who-runs-it", Group.REQUIRED),
        ("shown-to-scale", Group.UNCOUNTED),
    ]
    assert [idea.score for idea in audit.ideas[2:]] == [0, 0]


def test_half_a_day_counts_twice_as_much_as_a_day() -> None:
    whole, half = (
        audit_of(finding("no-account-needed", days=days), checkout=WANTS_AN_ACCOUNT).ideas[0]
        for days in (1, 0.5)
    )
    assert half.score == pytest.approx(2 * whole.score)


def test_only_what_is_tested_has_a_test() -> None:
    audit = audit_of(
        finding("opens-in-stock", how=How.TEST, expect="More carts."),
        finding("shown-to-scale", how=How.TEST, expect="More carts."),
        finding("no-code-asked-for", how=How.DO),
        **SOLD_OUT_AT_FIRST,
    )
    known, unknown, done = (idea.trial for idea in audit.ideas)
    assert known
    assert unknown
    assert done is None
    # With the visits that meet the mistake, if some do not, and otherwise with all of them.
    assert (known.counts, known.now.whole) == (Step.ORDER, 6600)
    assert (unknown.counts, unknown.now.whole) == (Step.CART, 12_600)


def test_a_test_counts_at_the_step_that_the_mistake_is_about() -> None:
    def trial_of(*rules: str, counts: tuple[PathCount, ...] = A_SHOP, **found: Any) -> Trial:
        tested = finding(*rules, how=How.TEST, expect="More orders.")
        (idea,) = audit_of(tested, counts=counts, **found).ideas
        assert idea.trial
        return idea.trial

    # The first of them that anybody knows something about, and if there is none, the first.
    gap = trial_of("no-code-asked-for", "opens-in-stock", **SOLD_OUT_AT_FIRST)
    assert (gap.begins, gap.now.whole, gap.is_hoped_for) == (Step.PRODUCT, 6600, True)
    assert trial_of("shown-to-scale", "in-time").counts is Step.CART
    # A survey says how much to hope for as well: half of its share, on top of the 6,000 orders.
    carts = (paths(14_000, Step.CART), paths(6000, Step.ORDER))
    survey = trial_of(
        "shown-to-scale", "no-account-needed", counts=carts, checkout=WANTS_AN_ACCOUNT
    )
    assert (survey.begins, survey.is_hoped_for) == (Step.CART, True)
    share = 14_000 * 0.58 * 0.18 / 6000
    assert survey.then == pytest.approx((6000 + 6000 * share / 2) / 20_000)
    everybody = trial_of("says-who-runs-it")
    assert (everybody.begins, everybody.counts, everybody.weeks) == (Step.VISIT, Step.ORDER, 8)


def test_every_answer_is_in_one_of_three_lists() -> None:
    audit = audit_of(asks_for_a_code=True, barriers=None)
    assert [answer.rule.key for answer in audit.unseen] == ["shown-to-scale", "nobody-kept-out"]
    broken = [answer.rule.key for answer in audit.answers if answer.is_broken]
    assert broken == ["no-code-asked-for"]
    assert len(audit.kept) + len(audit.unseen) + len(broken) == len(audit.answers) == 19


def test_an_idea_carries_the_answers_to_its_rules() -> None:
    (idea,) = audit_of(finding("no-code-asked-for", "in-time"), asks_for_a_code=True).ideas
    assert [answer.rule.key for answer in idea.answers] == ["in-time", "no-code-asked-for"]


def test_what_somebody_has_noted_beside_the_findings_goes_into_the_audit() -> None:
    counts = [
        paths(500, Step.DETAILS, goods=Decimal(98)),
        paths(500, Step.ORDER, goods=Decimal(98)),
        paths(100, Step.DETAILS, goods=Decimal(99)),
        paths(900, Step.ORDER, goods=Decimal(99)),
    ]
    findings = Findings(
        findings=(finding("delivery-told-early"),),
        free_delivery_from=Decimal(99),
        also_seen=("Every print recommends the same four.",),
    )
    seen = facts()
    audit = build_audit(FOUR_WEEKS, seen, findings, counts, [ORDERS])
    (idea,) = audit.ideas
    assert idea.worth
    assert idea.worth.gap
    assert idea.worth.gap.who == "Goods for less than €99"
    assert audit.also_seen == ("Every print recommends the same four.",)
    assert (audit.facts, audit.period) == (seen, FOUR_WEEKS)


def test_a_change_of_all_orders_has_to_be_so_large_to_be_seen() -> None:
    # 12,600 visits in four weeks are 12,600 in each half of eight weeks.
    now = 500 / 12_600
    trial = audit_of().trial
    assert trial
    assert trial.rise == pytest.approx(smallest_seen(now, 12_600) / now - 1)
    assert audit_of(counts=()).trial is None


def test_findings_and_facts_must_not_contradict_each_other() -> None:
    def contradictions(*findings: Finding, **found: Any) -> list[str]:
        seen: Facts = facts(**found)
        return find_contradictions(seen, Findings(findings=findings))

    code = finding("no-code-asked-for")
    assert contradictions(code, asks_for_a_code=True) == []
    assert contradictions(asks_for_a_code=True) == [
        "no finding speaks of no-code-asked-for, which is broken"
    ]
    assert contradictions(code) == ["a finding speaks of no-code-asked-for, which is not broken"]
    assert contradictions(finding("no-codes")) == ["a finding speaks of no-codes, which is no rule"]
