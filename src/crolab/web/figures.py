"""Where the marks of a figure stand.

Along a line in percent of its width, so that a figure fits every screen. In height in pixels.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import ceil, floor
from typing import Protocol

from crolab.core.baseline import Results
from crolab.core.rates import Rate


class Measured(Protocol):
    """Found in some people, and true of all of them only within an interval."""

    @property
    def value(self) -> float | None: ...
    @property
    def interval(self) -> tuple[float, float] | None: ...


@dataclass(frozen=True, slots=True)
class Dot:
    """What was measured, and the line on which its true value lies 95 times out of 100."""

    at: str
    low: str
    high: str


@dataclass(frozen=True, slots=True)
class Scale:
    low: float
    high: float

    def place(self, value: float) -> str:
        return f"{100 * (value - self.low) / (self.high - self.low):.2f}%"

    def dot(self, measured: Measured) -> Dot | None:
        if measured.value is None or measured.interval is None:
            return None
        return Dot(self.place(measured.value), *map(self.place, measured.interval))


def scale_for(every: Iterable[Measured], step: float) -> Scale:
    """Begins and ends at a multiple of `step`, with each of them and its interval inside."""
    ends = [end for each in every if each.interval for end in each.interval]
    if not ends:
        return Scale(0, step)
    return Scale(step * floor(min(ends) / step), step * ceil(max(ends) / step))


def scale_around_nothing(changes: Iterable[Measured], step: float) -> Scale:
    """With nothing in its middle, so that more is always on the right and less on the left."""
    scale = scale_for(changes, step)
    reach = max(-scale.low, scale.high)
    return Scale(-reach, reach)


@dataclass(frozen=True, slots=True)
class WeekMarks:
    results: Results
    x: str
    # None in a week without visits.
    y: float | None
    y_low: float
    y_high: float
    bar_y: float
    bar_height: float


@dataclass(frozen=True, slots=True)
class Tick:
    label: str
    y: float


@dataclass(frozen=True, slots=True)
class WeeksFigure:
    """Conversion above, visits below. Two figures over the same weeks, each with its own scale."""

    weeks: Sequence[WeekMarks]
    lines: Sequence[tuple[WeekMarks, WeekMarks]]
    ticks: Sequence[Tick]
    average: float | None
    lowest: WeekMarks | None
    highest: WeekMarks | None
    busiest: WeekMarks | None

    RATE_HEIGHT = 210
    BAR_HEIGHT = 84


def weeks_figure(weeks: Sequence[Results], average: Rate) -> WeeksFigure:
    scale = _rate_scale(weeks)
    most = max((week.funnel.visits for week in weeks), default=0) or 1

    def y(value: float) -> float:
        return round(WeeksFigure.RATE_HEIGHT * (1 - value / scale.high), 1)

    def marks(number: int, week: Results) -> WeekMarks:
        rate = week.funnel.conversion
        low, high = rate.interval or (0.0, 0.0)
        bar = round(WeeksFigure.BAR_HEIGHT * week.funnel.visits / most, 1)
        return WeekMarks(
            results=week,
            x=f"{100 * (number + 0.5) / len(weeks):.2f}%",
            y=None if rate.value is None else y(rate.value),
            y_low=y(low),
            y_high=y(high),
            bar_y=WeeksFigure.BAR_HEIGHT - bar,
            bar_height=bar,
        )

    every = [marks(number, week) for number, week in enumerate(weeks)]
    known = [each for each in every if each.y is not None]
    return WeeksFigure(
        weeks=every,
        lines=[(one, next_) for one, next_ in pairwise(every) if None not in {one.y, next_.y}],
        ticks=[Tick(f"{share:.0%}", y(share)) for share in _whole_percents(scale)],
        average=None if average.value is None else y(average.value),
        lowest=max(known, key=lambda each: each.y or 0, default=None),
        highest=min(known, key=lambda each: each.y or 0, default=None),
        busiest=max(known, key=lambda each: each.bar_height, default=None),
    )


def _rate_scale(weeks: Sequence[Results]) -> Scale:
    return Scale(0, scale_for([week.funnel.conversion for week in weeks], step=0.01).high)


def _whole_percents(scale: Scale) -> list[float]:
    """From nothing up, in at most five steps."""
    highest = round(scale.high * 100)
    step = ceil(highest / 5)
    return [percent / 100 for percent in range(0, highest + 1, step)]
