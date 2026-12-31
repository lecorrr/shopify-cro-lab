from datetime import date
from decimal import Decimal

import pytest

from crolab.contracts import Device
from crolab.core.funnel import Step
from crolab.core.periods import Period
from crolab.core.rates import Rate
from crolab.web import words


def test_numbers_are_written_as_people_write_them() -> None:
    assert words.number(89493) == "89,493"
    assert words.percent(Rate(1888, 89493), 2) == "2.11%"
    assert words.percent(0.325, 0) == "32%"
    assert words.of_a_thousand(Rate(1888, 89493)) == "21"
    assert words.euros(Decimal("205643.25")) == "€205,643"
    assert words.euros(Decimal("68.662"), 2) == "€68.66"


@pytest.mark.parametrize(
    ("value", "text"),
    [(0.4, "0"), (7.6, "8"), (79.4, "79"), (102.8, "100"), (145, "140"), (9976, "10,000")],
)
def test_an_estimate_has_no_more_digits_than_it_deserves(value: float, text: str) -> None:
    assert words.roughly(value) == text


def test_what_stands_between_backticks_is_code() -> None:
    assert words.code("In `a<b` & `c`") == "In <code>a&lt;b</code> &amp; <code>c</code>"
    assert words.code("nothing") == "nothing"


def test_a_difference_has_a_sign_and_a_real_minus() -> None:
    assert words.points(0.000377) == "+0.04"
    assert words.points(-0.00167) == "−0.17"
    assert words.points(-0.000001) == "+0.00"


def test_what_nobody_knows_is_not_written_as_zero() -> None:
    nobody = Rate(0, 0)
    assert {
        words.percent(nobody),
        words.likely(nobody),
        words.of_a_thousand(nobody),
        words.euros(None),
    } == {"n/a"}


def test_a_rate_is_likely_between_two_others() -> None:
    assert words.likely(Rate(389, 17578)) == "2.0 to 2.4%"


@pytest.mark.parametrize(
    ("monday", "weeks", "text"),
    [
        (date(2026, 9, 7), 8, "7 September to 1 November 2026"),
        (date(2026, 12, 7), 6, "7 December 2026 to 17 January 2027"),
    ],
)
def test_a_period_names_a_year_twice_only_if_there_are_two(
    monday: date, weeks: int, text: str
) -> None:
    assert words.span(Period(monday, weeks)) == text


def test_groups_have_names_and_an_unknown_country_keeps_its_code() -> None:
    assert [words.group(name) for name in (Device.PHONE, "NL", "XK")] == [
        "Phones",
        "Netherlands",
        "XK",
    ]


def test_every_step_has_its_words() -> None:
    assert list(words.GOT_THIS_FAR) == list(Step)
    assert list(words.DOING) == list(Step)[1:]
