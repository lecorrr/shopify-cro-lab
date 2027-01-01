"""The plan of an A/B test. It is written before the test begins, and says what each result means.

What has happened since then is in `after`, so that nobody can take the one for the other.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Annotated, Self

from pydantic import Field, model_validator

from crolab.contracts import Device
from crolab.core.periods import Period
from crolab.core.trials import FEWEST_WEEKS, MOST_WEEKS
from crolab.findings import Text, Written


class Measure(StrEnum):
    """What is counted for every visitor. One of them decides the test."""

    CART = "cart"
    ORDER = "order"
    REVENUE = "revenue"


class Then(Written):
    """What we do after each result, agreed while nobody knows it."""

    won: Text
    lost: Text
    undecided: Text


class Draft(Written):
    """The new version. It is the theme of the shop, with some of its settings changed."""

    # Its number in Shopify, to look at it with ?preview_theme_id=
    theme: Annotated[int, Field(gt=0)]
    settings: Annotated[dict[str, str | bool], Field(min_length=1)]


class After(Written):
    # On this Monday, because it did harm.
    stopped: date | None = None
    # On this day everybody has got the new version.
    live: date | None = None
    # What else was done about a result that nobody had expected.
    note: Text | None = None


class Plan(Written):
    title: Text
    written: date
    begins: date
    weeks: Annotated[int, Field(ge=FEWEST_WEEKS, le=MOST_WEEKS)]
    # Where the versions differ. Nobody else is counted.
    device: Device | None = None
    decides: Measure
    why: Text
    change: Text
    expect: Text
    then: Then
    draft: Draft
    after: After = After()

    @property
    def planned(self) -> Period:
        return Period(self.begins, self.weeks)

    @property
    def ran(self) -> Period:
        """Until it was stopped, if it was."""
        if self.after.stopped is None:
            return self.planned
        return Period(self.begins, (self.after.stopped - self.begins).days // 7)

    @model_validator(mode="after")
    def _comes_before_its_test(self) -> Self:
        if self.written >= self.planned.monday:
            raise ValueError("a plan is written before its test begins")
        return self

    @model_validator(mode="after")
    def _ends_before_the_new_version_goes_live(self) -> Self:
        stopped, live = self.after.stopped, self.after.live
        mondays = [week.monday for week in self.planned.each_week()]
        if stopped and stopped not in mondays[1:]:
            raise ValueError("a test is stopped on one of its Mondays, and not on the first")
        if live and live <= self.ran.last_day:
            raise ValueError("the new version is live only after its test")
        return self
