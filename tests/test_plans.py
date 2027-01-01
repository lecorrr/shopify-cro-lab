from datetime import date

import pytest
from pydantic import ValidationError

from crolab.core.periods import Period
from tests.core.builders import MONDAY, plan

SECOND_MONDAY, AFTER_IT = date(2026, 9, 14), date(2026, 10, 5)


def test_a_test_runs_as_long_as_it_was_planned() -> None:
    assert plan().ran == plan().planned == Period(MONDAY, 4)
    assert plan(after={"live": AFTER_IT}).ran == Period(MONDAY, 4)


def test_a_test_that_was_stopped_ends_on_the_sunday_before() -> None:
    stopped = plan(after={"stopped": SECOND_MONDAY})
    assert stopped.planned == Period(MONDAY, 4)
    assert stopped.ran == Period(MONDAY, 1)
    # What the old version lost by then, nobody has to wait for.
    assert plan(after={"stopped": SECOND_MONDAY, "live": SECOND_MONDAY}).after.live


@pytest.mark.parametrize(
    ("changes", "wrong"),
    [
        ({"written": MONDAY}, "a plan is written before its test begins"),
        ({"begins": date(2026, 9, 8)}, "a week begins on a Monday"),
        ({"weeks": 1}, "greater than or equal to 2"),
        ({"weeks": 9}, "less than or equal to 8"),
        ({"after": {"stopped": MONDAY}}, "and not on the first"),
        ({"after": {"stopped": date(2026, 9, 15)}}, "stopped on one of its Mondays"),
        ({"after": {"stopped": AFTER_IT}}, "stopped on one of its Mondays"),
        ({"after": {"live": date(2026, 10, 4)}}, "live only after its test"),
        ({"decides": "clicks"}, "'cart', 'order' or 'revenue'"),
        ({"draft": {"theme": 101, "settings": {}}}, "at least 1 item"),
        ({"hunch": "It will work."}, "Extra inputs are not permitted"),
    ],
)
def test_what_cannot_be_is_refused(changes: dict[str, object], wrong: str) -> None:
    with pytest.raises(ValidationError, match=wrong):
        plan(**changes)
