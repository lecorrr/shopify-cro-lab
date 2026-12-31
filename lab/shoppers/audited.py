"""Holds what the audit says of the shop's mistakes against what each of them really costs."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from crolab.core.audit import Audit, Idea
from lab.shoppers.world import Mistake

RULE_AGAINST = {
    Mistake.HEAVY_PICTURES: "fitting-pictures",
    Mistake.BUTTON_BELOW_TEXT: "button-in-sight",
    Mistake.SIZES_WITHOUT_SCALE: "shown-to-scale",
    Mistake.SOLD_OUT_FIRST: "opens-in-stock",
    Mistake.ACCOUNT_REQUIRED: "no-account-needed",
    Mistake.DISCOUNT_BOX: "no-code-asked-for",
    Mistake.LATE_DELIVERY_COST: "delivery-told-early",
    Mistake.CARDS_ONLY: "usual-ways-to-pay",
}


@dataclass(frozen=True, slots=True)
class Found:
    """A mistake that the audit speaks of. More orders are a share of all orders."""

    mistake: Mistake
    # None if the audit says that nobody can know it before it was tried.
    said: float | None
    really: float
    # Which to mend first, by the orders it brings for a day of work: 1 is the best. What the audit
    # has no number for has no place either.
    place: int | None
    really_at: int


def find_mistakes(audit: Audit, really: Mapping[Mistake, float]) -> list[Found]:
    """In the order of the audit. What is not among them it has overlooked."""
    of_rule = {rule: idea for idea in audit.ideas for rule in idea.finding.rules}
    ideas = {mistake: of_rule[rule] for mistake, rule in RULE_AGAINST.items() if rule in of_rule}
    said = sorted(ideas, key=lambda mistake: audit.ideas.index(ideas[mistake]))
    best = sorted(ideas, key=lambda mistake: _for_a_day(really[mistake], ideas[mistake]))
    return [
        Found(
            mistake=mistake,
            said=worth.more_orders if (worth := ideas[mistake].worth) else None,
            really=really[mistake],
            place=place if worth else None,
            really_at=best.index(mistake) + 1,
        )
        for place, mistake in enumerate(said, start=1)
    ]


def _for_a_day(more_orders: float, idea: Idea) -> float:
    return -more_orders / float(idea.finding.days)
