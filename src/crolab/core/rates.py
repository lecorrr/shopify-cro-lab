"""A share of something, which still knows how many it was made of."""

from __future__ import annotations

from dataclasses import dataclass
from math import exp, lgamma, sqrt

# For 95 %.
_Z = 1.959963984540054
# A report compares some 25 pairs of rates. At 95 % one of them would differ by chance alone, so it
# speaks only of a difference that chance makes once in a thousand times, to one side or the other.
RARE = 0.001
# The same in standard errors.
BEYOND_CHANCE = 3.29


@dataclass(frozen=True, slots=True)
class Rate:
    part: int
    whole: int

    def __post_init__(self) -> None:
        if not 0 <= self.part <= self.whole:
            raise ValueError(f"{self.part} of {self.whole} is not a share")

    @property
    def value(self) -> float | None:
        """None if there was nobody to ask."""
        return self.part / self.whole if self.whole else None

    @property
    def others(self) -> Rate:
        return Rate(self.whole - self.part, self.whole)

    @property
    def interval(self) -> tuple[float, float] | None:
        """Where the true rate is, 95 times out of 100, by Wilson's formula.

        The usual p ± 1.96 se says "exactly 0" when none of 30 visits bought. This one does not.
        """
        if not self.whole:
            return None
        share, z2 = self.part / self.whole, _Z * _Z
        middle = (share + z2 / (2 * self.whole)) / (1 + z2 / self.whole)
        spread = share * (1 - share) / self.whole + z2 / (4 * self.whole * self.whole)
        reach = _Z * sqrt(spread) / (1 + z2 / self.whole)
        # At 0 and at 1 the formula ends there, and floating point a hair beside it.
        low = 0.0 if self.part == 0 else middle - reach
        high = 1.0 if self.part == self.whole else middle + reach
        return low, high


def is_lower(some: Rate, others: Rate) -> bool:
    """By more than chance."""
    return 2 * chance_of_so_few(some, others) < RARE


def wide_of_the_mark(some: Rate, others: Rate) -> float:
    """How many times too large or too small `others` ÷ `some` may be, 95 times out of 100.

    This is Katz's formula. It has no answer where one of the two is 0.
    """
    spread = 1 / some.part - 1 / some.whole + 1 / others.part - 1 / others.whole
    return exp(_Z * sqrt(spread))


def chance_of_so_few(some: Rate, others: Rate) -> float:
    """How often `some` would be so few or fewer, if only chance told them from the others.

    This is Fisher's exact test. The usual one, with standard errors, needs many visits: it calls
    one of four too few where nine of ten go on, and that happens once in 270 times.
    """
    both = some.part + others.part
    all_ways = _log_ways(some.whole + others.whole, both)
    total = 0.0
    for few in range(some.part, max(0, both - others.whole) - 1, -1):
        chance = exp(_log_ways(some.whole, few) + _log_ways(others.whole, both - few) - all_ways)
        total += chance
        if chance < total * 1e-12:
            break  # From the most likely number down, every chance is smaller than the last one.
    return total


def _log_ways(whole: int, part: int) -> float:
    """To choose so many of them."""
    return lgamma(whole + 1) - lgamma(part + 1) - lgamma(whole - part + 1)
