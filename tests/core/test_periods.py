from datetime import UTC, date, datetime, timedelta
from itertools import pairwise

import pytest

from crolab.core.periods import Period

AUTUMN = Period(date(2026, 9, 7), 8)


def test_it_ends_before_the_first_moment_after_it() -> None:
    assert AUTUMN.start == datetime(2026, 9, 7, tzinfo=UTC)
    assert AUTUMN.end == datetime(2026, 11, 2, tzinfo=UTC)
    assert AUTUMN.last_day == date(2026, 11, 1)


def test_a_day_is_in_it_or_not() -> None:
    before, after = AUTUMN.monday - timedelta(days=1), AUTUMN.last_day + timedelta(days=1)
    assert [day in AUTUMN for day in (before, AUTUMN.monday, AUTUMN.last_day, after)] == [
        False,
        True,
        True,
        False,
    ]


def test_each_day_is_in_it_once() -> None:
    days = AUTUMN.each_day()
    assert days == sorted(set(days))
    assert (days[0], days[-1], len(days)) == (AUTUMN.monday, AUTUMN.last_day, 7 * AUTUMN.weeks)


def test_its_weeks_follow_each_other_without_a_gap() -> None:
    weeks = AUTUMN.each_week()
    assert len(weeks) == 8
    assert weeks[0].start == AUTUMN.start
    assert weeks[-1].end == AUTUMN.end
    assert all(week.end == following.start for week, following in pairwise(weeks))


def test_its_halves_are_compared() -> None:
    assert AUTUMN.halves() == (Period(date(2026, 9, 7), 4), Period(date(2026, 10, 5), 4))
    with pytest.raises(ValueError, match="3 weeks have no halves of whole weeks"):
        Period(date(2026, 9, 7), 3).halves()


@pytest.mark.parametrize(
    ("monday", "weeks", "message"),
    [
        (date(2026, 9, 8), 8, "2026-09-08 is a Tuesday"),
        (date(2026, 9, 7), 0, "a period of 0 weeks"),
    ],
)
def test_it_is_made_of_whole_weeks(monday: date, weeks: int, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Period(monday, weeks)
