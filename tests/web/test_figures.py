import pytest
from hypothesis import given
from hypothesis import strategies as st

from crolab.core.funnel import Step
from crolab.core.rates import Rate
from crolab.web.figures import Dot, Scale, WeeksFigure, scale_for, weeks_figure
from tests.core.builders import build, visits

rates = st.lists(
    st.integers(0, 5000).flatmap(
        lambda whole: st.builds(Rate, st.integers(0, whole), st.just(whole))
    )
)


def test_marks_stand_in_percent_of_the_width() -> None:
    scale = Scale(0.7, 1.0)
    assert [scale.place(value) for value in (0.7, 0.85, 1.0)] == ["0.00%", "50.00%", "100.00%"]
    assert Scale(0, 1).dot(Rate(50, 100)) == Dot(at="50.00%", low="40.38%", high="59.62%")
    assert Scale(0, 1).dot(Rate(0, 0)) is None


@given(rates)
def test_every_rate_has_its_place_on_the_scale(some: list[Rate]) -> None:
    scale = scale_for(some, step=0.1)
    assert scale.low < scale.high
    for rate in some:
        if rate.interval:
            low, high = rate.interval
            assert scale.low <= low + 1e-9
            assert high - 1e-9 <= scale.high


def figure_of(*shares: tuple[int, int]) -> WeeksFigure:
    """Visits and orders of every week."""
    counts = [
        count
        for week, (others, ordered) in enumerate(shares, 1)
        for count in (visits(others, week=week), visits(ordered, Step.ORDER, week=week))
        if count.visits
    ]
    baseline = build(*counts)
    return weeks_figure(baseline.weeks, baseline.whole.funnel.conversion)


def test_the_best_week_stands_highest_and_the_busiest_has_the_longest_bar() -> None:
    figure = figure_of((980, 20), (970, 30), (1980, 20), (980, 20))
    assert [week.x for week in figure.weeks] == ["12.50%", "37.50%", "62.50%", "87.50%"]
    assert (figure.highest, figure.lowest) == (figure.weeks[1], figure.weeks[2])
    assert figure.busiest is figure.weeks[2]
    assert [week.bar_height for week in figure.weeks] == [42, 42, 84, 42]
    assert all(week.bar_y + week.bar_height == 84 for week in figure.weeks)
    assert figure.average is not None
    assert figure.weeks[1].y is not None
    assert figure.weeks[2].y is not None
    assert figure.weeks[1].y < figure.average < figure.weeks[2].y


def test_a_week_without_visits_leaves_a_hole_and_not_a_zero() -> None:
    figure = figure_of((980, 20), (0, 0), (980, 20), (970, 30))
    assert figure.weeks[1].y is None
    assert figure.lines == [(figure.weeks[2], figure.weeks[3])]


def test_nothing_can_be_drawn_of_nothing() -> None:
    figure = figure_of((0, 0), (0, 0))
    assert (figure.highest, figure.lowest, figure.busiest, figure.average) == (None,) * 4
    assert figure.lines == []


@pytest.mark.parametrize(
    ("ordered", "labels"),
    [
        (0, ["0%", "1%"]),
        (30, ["0%", "1%", "2%", "3%", "4%", "5%"]),
        (100, ["0%", "3%", "6%", "9%", "12%"]),
        (800, ["0%", "17%", "34%", "51%", "68%"]),
    ],
)
def test_the_scale_has_few_and_whole_numbers(ordered: int, labels: list[str]) -> None:
    figure = figure_of((1000 - ordered, ordered))
    assert [tick.label for tick in figure.ticks] == labels
    assert figure.ticks[0].y == WeeksFigure.RATE_HEIGHT
