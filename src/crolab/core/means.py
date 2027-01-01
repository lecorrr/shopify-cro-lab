"""So much for each of so many, such as what visitors spend, and by how much a change moves it."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from math import exp, sqrt

from crolab.core.rates import Z_95, Rate

# Fewer people than these do not tell how far apart people are.
FEWEST_PEOPLE = 30
# A difference that is there is overlooked once in five times.
_Z_80 = 0.8416212335729143


@dataclass(frozen=True, slots=True)
class Mean:
    people: int
    total: Decimal
    # What each of them has, squared and added up.
    squares: Decimal

    @classmethod
    def of(cls, rate: Rate) -> Mean:
        """Everybody counts for one or for nothing, and one squared is one."""
        return cls(rate.whole, Decimal(rate.part), Decimal(rate.part))

    @property
    def value(self) -> Decimal | None:
        """None if there was nobody."""
        return self.total / self.people if self.people else None

    @property
    def spread(self) -> float:
        """Its variance, as a part of its square. It has none as long as it is nothing."""
        # If all have the same, rounding could leave a hair less than nothing.
        return max(0.0, float(self.squares / self.total**2) - 1 / self.people)


@dataclass(frozen=True, slots=True)
class Change:
    """From an old mean to a new one. Every number is a share of the old one."""

    value: float
    # The true change lies between these two, 95 times out of 100.
    low: float
    high: float
    # A rise as large as this one is found in four tests of five, and a smaller one less often.
    seen_from: float

    @property
    def interval(self) -> tuple[float, float]:
        return self.low, self.high


def change_of(old: Mean, new: Mean) -> Change | None:
    """None if nobody can say, because there was nothing or there were too few people."""
    if not (old.total and new.total) or min(old.people, new.people) < FEWEST_PEOPLE:
        return None
    ratio = float(new.total / new.people / (old.total / old.people))
    off = wide_of_the_mark(old, new)
    return Change(ratio - 1, ratio / off - 1, ratio * off - 1, off ** (1 + _Z_80 / Z_95) - 1)


def wide_of_the_mark(some: Mean, others: Mean) -> float:
    """How many times too large or too small `others` ÷ `some` may be, 95 times out of 100.

    Of two rates this is Katz's formula. It has no answer where one of the two is 0.
    """
    return exp(Z_95 * sqrt(some.spread + others.spread))
