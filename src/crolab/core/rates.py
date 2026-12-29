"""A share of something, which still knows how many it was made of."""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

# For 95 %.
_Z = 1.959963984540054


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
