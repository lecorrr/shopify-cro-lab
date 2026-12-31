"""Whether the audit has found what was hidden in the shop."""

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from crolab.audit_folder import read_audit
from crolab.contracts import Device
from crolab.core.audit import Audit, build_audit
from crolab.core.counts import DayOfOrders
from crolab.core.funnel import Step
from crolab.core.periods import Period
from crolab.core.rules import BY_KEY
from crolab.facts import Facts
from crolab.findings import Finding, Findings
from lab.shoppers.audited import RULE_AGAINST, Found, find_mistakes
from lab.shoppers.world import Mistake
from tests.core.builders import checkout, facts, finding, paths

EIGHT_WEEKS = Period(date(2026, 9, 7), 8)
VISITS = [paths(70, Step.CART), paths(30, Step.ORDER)]
ORDERS = [DayOfOrders(date(2026, 9, 9), 50, 30, Decimal(3500), Decimal(200))]
A_TENTH = dict.fromkeys(Mistake, 0.1)


def audit_of(seen: Facts, *findings: Finding) -> Audit:
    return build_audit(EIGHT_WEEKS, seen, Findings(findings=findings), VISITS, ORDERS)


def test_there_is_a_rule_against_every_mistake() -> None:
    assert set(RULE_AGAINST) == set(Mistake)
    assert set(RULE_AGAINST.values()) <= set(BY_KEY)


def test_the_audit_of_this_shop_has_found_every_mistake() -> None:
    folder = read_audit(Path(__file__).parents[2] / "audit")
    audit = build_audit(EIGHT_WEEKS, folder.facts, folder.findings, [], [])
    assert {each.mistake for each in find_mistakes(audit, A_TENTH)} == set(Mistake)


def test_the_visits_and_a_survey_know_something_of_every_mistake_but_two() -> None:
    folder = read_audit(Path(__file__).parents[2] / "audit")
    (sold_out, *_), (in_stock, *_) = (
        [int(each.id) for each in folder.facts.products if each.opens_in_stock is opens]
        for opens in (False, True)
    )
    on_a_computer: dict[str, Any] = {"device": Device.COMPUTER, "first_product": in_stock}
    with_a_paid_delivery = on_a_computer | {"goods": Decimal(50), "country": "NL"}
    counts = [
        paths(9000),
        paths(1000, Step.PRODUCT, first_product=sold_out),
        paths(1000, Step.CART, **on_a_computer),
        paths(1000, Step.DETAILS, **with_a_paid_delivery),
        paths(1000, Step.DELIVERY, **with_a_paid_delivery),
        paths(1000, Step.ORDER, goods=Decimal(150), country="FR", **on_a_computer),
    ]
    audit = build_audit(EIGHT_WEEKS, folder.facts, folder.findings, counts, ORDERS)
    found = find_mistakes(audit, A_TENTH)
    assert {each.mistake for each in found if each.said is None} == {
        Mistake.DISCOUNT_BOX,
        Mistake.SIZES_WITHOUT_SCALE,
    }
    assert [each.place for each in found] == [1, 2, 3, 4, 5, 6, None, None]


def test_what_the_audit_does_not_speak_of_is_not_found() -> None:
    audit = audit_of(facts(asks_for_a_code=True), finding("no-code-asked-for"))
    assert [each.mistake for each in find_mistakes(audit, A_TENTH)] == [Mistake.DISCOUNT_BOX]


def test_what_brings_most_for_a_day_of_work_is_really_first() -> None:
    wants_an_account = checkout(
        stops=[{"page": "sign-in", "amounts": []}, {"page": "payment", "amounts": ["29.00"]}]
    )
    audit = audit_of(
        facts(asks_for_a_code=True, checkout=wants_an_account),
        finding("no-code-asked-for", days=Decimal("0.5")),
        finding("no-account-needed", days=Decimal(4)),
    )
    really = A_TENTH | {Mistake.ACCOUNT_REQUIRED: 0.3, Mistake.DISCOUNT_BOX: 0.05}
    account, code = find_mistakes(audit, really)
    # 0.05 for half a day is more than 0.3 for four days.
    assert account == Found(Mistake.ACCOUNT_REQUIRED, account.said, 0.3, place=1, really_at=2)
    assert code == Found(Mistake.DISCOUNT_BOX, None, 0.05, place=None, really_at=1)
    assert account.said
