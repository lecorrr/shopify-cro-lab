"""What has happened stays as it was, whatever is decided later."""

from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

import pytest

from crolab.plans import After, Plan
from crolab.trials_folder import read_plans
from lab.shoppers.footsteps import Walk
from lab.shoppers.history import everybody
from lab.shoppers.storefront import Timetable
from lab.shoppers.world import FIRST_DAY, PIXEL_SINCE, REPORTED, TODAY

pytestmark = pytest.mark.usefixtures("quiet_shop")


def walks(plans: dict[str, Plan]) -> list[Walk]:
    return [walk for person in everybody(Timetable(plans)) for walk in person.walks]


def before(moment: datetime, walks: list[Walk]) -> list[Walk]:
    return [walk for walk in walks if walk.visit.at < moment]


@pytest.fixture(scope="module")
def plans() -> dict[str, Plan]:
    """As they were written, before anything was decided."""
    planned = read_plans(Path("trials"))
    return {name: plan.model_copy(update={"after": After()}) for name, plan in planned.items()}


@pytest.mark.parametrize(
    ("name", "after"),
    [
        ("button-below-price", After(live=date(2026, 9, 28))),
        ("largest-size-first", After(stopped=date(2026, 10, 5))),
    ],
)
def test_a_decision_changes_nothing_of_what_it_was_based_on(
    plans: dict[str, Plan], name: str, after: After
) -> None:
    as_planned = walks(plans)
    decided = walks(plans | {name: plans[name].model_copy(update={"after": after})})
    # On that Monday somebody looks at all days until then, and these end at midnight in Greenwich.
    monday = after.live or after.stopped
    assert monday
    midnight = datetime.combine(monday, time(), UTC)
    assert len(before(midnight, as_planned)) > 4_000
    assert before(midnight, as_planned) == before(midnight, decided)
    assert as_planned != decided


def test_what_was_reported_does_not_know_that_there_will_be_a_test(plans: dict[str, Plan]) -> None:
    tested, untouched = walks(plans), walks({})
    reported = before(REPORTED, tested)
    assert len(reported) > 2_500
    assert reported == before(REPORTED, untouched)
    assert all(
        walk.visit.seen is None for walk in before(datetime(2026, 8, 30, tzinfo=UTC), tested)
    )


def test_people_come_on_every_day_and_the_pixel_tells_of_it_since_it_is_there(
    plans: dict[str, Plan],
) -> None:
    walked = walks(plans)
    days = {walk.visit.at.date() for walk in walked if walk.visit.at.date() >= FIRST_DAY}
    assert len(days) == (TODAY.date() - FIRST_DAY).days
    told = [step.at for walk in walked for step in walk.footsteps]
    assert PIXEL_SINCE <= min(told) < max(told) < TODAY


def test_each_test_is_seen_in_its_own_weeks(plans: dict[str, Plan]) -> None:
    seen = [(walk.visit.seen.trial, walk.visit.at) for walk in walks(plans) if walk.visit.seen]
    for name, plan in plans.items():
        days = {at.date() for trial, at in seen if trial == name}
        # The clock in Amsterdam is two hours ahead, so the first came on a Sunday in Greenwich.
        assert min(days) >= plan.ran.monday - timedelta(days=1)
        assert max(days) == plan.ran.last_day
        assert len(days) >= 28
