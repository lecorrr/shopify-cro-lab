"""Whole weeks, because a weekend is not like a Tuesday."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta


@dataclass(frozen=True, slots=True)
class Period:
    """Its days begin at midnight UTC, which is also where Shopify cuts a session in two."""

    monday: date
    weeks: int

    def __post_init__(self) -> None:
        if self.monday.weekday() != 0:
            raise ValueError(f"{self.monday} is a {self.monday:%A}, and a week begins on a Monday")
        if self.weeks < 1:
            raise ValueError(f"a period of {self.weeks} weeks")

    @property
    def start(self) -> datetime:
        return datetime.combine(self.monday, time.min, UTC)

    @property
    def end(self) -> datetime:
        """The first moment that is no longer in it."""
        return self.start + timedelta(weeks=self.weeks)

    @property
    def last_day(self) -> date:
        return self.monday + timedelta(weeks=self.weeks, days=-1)

    def __contains__(self, day: date) -> bool:
        return self.monday <= day <= self.last_day

    def each_day(self) -> list[date]:
        return [self.monday + timedelta(days=n) for n in range(7 * self.weeks)]

    def each_week(self) -> list[Period]:
        return [Period(self.monday + timedelta(weeks=n), 1) for n in range(self.weeks)]

    def halves(self) -> tuple[Period, Period]:
        """What came first, and what it is compared with."""
        if self.weeks % 2:
            raise ValueError(f"{self.weeks} weeks have no halves of whole weeks")
        half = self.weeks // 2
        return Period(self.monday, half), Period(self.monday + timedelta(weeks=half), half)
