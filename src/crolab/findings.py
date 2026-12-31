"""What somebody writes about the rules that a shop breaks, and what they propose.

No number stands here but the days of work. All the others are counted, and put beside the words.
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Written(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class How(StrEnum):
    DO = "do"
    TEST = "test"
    # Somebody at the shop has to answer something first.
    ASK = "ask"
    # The law wants it, whatever it brings.
    MUST = "must"


class Photograph(Written):
    """One that the walk has taken. `name` is that of its file, without the ending."""

    name: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]+$")]
    shows: Text


class Finding(Written):
    # Usually one. The first that the shop's own numbers know something about says what it is worth.
    rules: Annotated[tuple[str, ...], Field(min_length=1)]
    title: Text
    photographs: tuple[Photograph, ...] = ()
    why: Text
    change: Text
    how: How
    because: Text
    days: Annotated[Decimal, Field(gt=0)]
    # What a test is to show, and why we think that it will.
    expect: Text | None = None

    @model_validator(mode="after")
    def _expects_something_of_a_test(self) -> Self:
        if (self.how is How.TEST) is not (self.expect is not None):
            raise ValueError("a test expects something, and nothing else does")
        return self


class Findings(Written):
    # Whoever orders for so much pays nothing for the delivery.
    free_delivery_from: Annotated[Decimal, Field(gt=0)] | None = None
    findings: tuple[Finding, ...]
    # What was seen on the way, and what no rule asks for.
    also_seen: tuple[Text, ...] = ()

    @model_validator(mode="after")
    def _speaks_of_a_rule_once(self) -> Self:
        rules = [rule for finding in self.findings for rule in finding.rules]
        if twice := _twice(rules):
            raise ValueError(f"two findings speak of {', '.join(twice)}")
        return self


def _twice(rules: Iterable[str]) -> list[str]:
    every = list(rules)
    return sorted({rule for rule in every if every.count(rule) > 1})
