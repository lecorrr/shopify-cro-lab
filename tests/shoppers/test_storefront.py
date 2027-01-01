"""Who meets which version of the shop, and what that does to them."""

from collections import Counter
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from random import Random

import pytest

from crolab.contracts import Version
from crolab.plans import Plan
from crolab.trials_folder import read_plans
from lab.shoppers.crowd import Visit
from lab.shoppers.mistakes import LOSSES
from lab.shoppers.storefront import EFFECTS, Seen, Storefront, Timetable
from lab.shoppers.world import EVERY_MISTAKE, Mistake, Reached
from tests.core.builders import plan
from tests.shoppers.people import MONDAY, four_weeks, some_people

OLD, NEW = Version.CONTROL, Version.TREATMENT
BUTTON = "button-below-price"
SUNDAY = MONDAY + timedelta(days=27)
AFTER = MONDAY + timedelta(weeks=4)


def meet(plans: dict[str, Plan], day: date, before: Seen | None = None) -> Counter[Seen | None]:
    timetable, random = Timetable(plans), Random(1)
    return Counter(timetable.meet(random, day, before).seen for _ in range(4_000))


def test_chance_gives_everybody_one_of_the_two_versions() -> None:
    for day in (MONDAY, SUNDAY):
        seen = meet(four_weeks(BUTTON), day)
        assert set(seen) == {Seen(BUTTON, OLD), Seen(BUTTON, NEW)}
        assert seen[Seen(BUTTON, NEW)] == pytest.approx(2_000, abs=100)


@pytest.mark.parametrize("day", [MONDAY - timedelta(days=1), AFTER])
def test_while_no_test_runs_everybody_meets_the_same_shop(day: date) -> None:
    assert meet(four_weeks(BUTTON), day, Seen(BUTTON, NEW)) == {None: 4_000}


@pytest.mark.parametrize("version", Version)
def test_whoever_comes_back_sees_the_same_version_unless_the_cookie_is_gone(
    version: Version,
) -> None:
    seen = meet(four_weeks(BUTTON), SUNDAY, Seen(BUTTON, version))
    # Of six in a hundred who have lost it, half get the same one again.
    assert seen[Seen(BUTTON, version)] / 4_000 == pytest.approx(0.97, abs=0.01)


def test_the_version_of_an_earlier_test_says_nothing_about_the_next_one() -> None:
    seen = meet(four_weeks(BUTTON), MONDAY, Seen("largest-size-first", NEW))
    assert seen[Seen(BUTTON, NEW)] == pytest.approx(2_000, abs=100)


def test_only_the_new_version_changes_something_and_later_it_does_so_for_everybody() -> None:
    as_ever = Storefront(tuple(LOSSES.values()))
    without = tuple(
        loss for mistake, loss in LOSSES.items() if mistake is not Mistake.BUTTON_BELOW_TEXT
    )
    shop = Timetable(four_weeks(BUTTON, after={"live": AFTER}))
    assert shop.shop_on(MONDAY, Seen(BUTTON, OLD)).losses == as_ever.losses
    assert shop.shop_on(MONDAY, Seen(BUTTON, NEW)).losses == without
    assert shop.shop_on(AFTER) == as_ever
    assert shop.shop_on(AFTER + timedelta(days=1)) == Storefront(without)


def test_the_next_test_is_about_the_shop_as_the_one_before_has_left_it() -> None:
    largest = plan(written=MONDAY, begins=AFTER, weeks=4, draft={"theme": 2, "settings": {"b": 1}})
    shop = Timetable(four_weeks(BUTTON, after={"live": AFTER}) | {"largest-size-first": largest})
    tuesday = AFTER + timedelta(days=1)
    old, new = (shop.shop_on(tuesday, Seen("largest-size-first", version)) for version in Version)
    button, sold_out = LOSSES[Mistake.BUTTON_BELOW_TEXT], LOSSES[Mistake.SOLD_OUT_FIRST]
    assert button not in {*old.losses, *new.losses}
    assert sold_out in old.losses
    assert sold_out not in new.losses
    assert (old.opens_with_largest, new.opens_with_largest) == (False, True)


def test_from_the_day_after_a_test_is_stopped_nobody_sees_it() -> None:
    stopped = MONDAY + timedelta(weeks=2)
    plans = four_weeks(BUTTON, after={"stopped": stopped})
    assert None not in meet(plans, stopped)
    assert meet(plans, stopped + timedelta(days=1)) == {None: 4_000}


def on_phones(people: Iterator[list[Visit]], trial: str) -> dict[Version, list[Visit]]:
    """The first visits of those who looked at a print."""
    looked = [
        visits[0]
        for visits in people
        if visits[0].reached >= Reached.PRODUCT and visits[0].visitor.device == "phone"
    ]
    return {
        version: [visit for visit in looked if visit.seen == Seen(trial, version)]
        for version in Version
    }


@pytest.mark.parametrize(
    ("trial", "times"),
    [
        (BUTTON, 1 / 0.8),
        ("picture-to-scale", 1 / 0.96),
        # Of ten people three want one of the two prints that open sold out.
        ("largest-size-first", 0.8 / (1 - 0.3 * 0.2)),
    ],
)
def test_the_new_version_puts_so_many_more_into_the_cart(trial: str, times: float) -> None:
    seen = on_phones(some_people(30_000, plans=four_weeks(trial), since=MONDAY), trial)
    old, new = (
        sum(visit.reached >= Reached.CART for visit in visits) / len(visits)
        for visits in seen.values()
    )
    # Three times what chance makes of about 600 carts in each group.
    assert new / old == pytest.approx(times, abs=0.19)


def test_what_people_take_is_larger_where_the_largest_size_is_chosen_already() -> None:
    people = some_people(10_000, plans=four_weeks("largest-size-first"), since=MONDAY)
    seen = on_phones(people, "largest-size-first")
    old, new = (
        float(sum(visit.basket.goods for visit in visits)) / len(visits) for visits in seen.values()
    )
    assert 1.1 < new / old < 1.3


def test_somebody_has_said_what_each_of_the_planned_versions_does() -> None:
    assert set(read_plans(Path("trials"))) == set(EFFECTS)
    assert all(effect.mends <= EVERY_MISTAKE for effect in EFFECTS.values())
    unknown = Timetable(four_weeks("a-wild-guess"))
    with pytest.raises(KeyError, match="a-wild-guess: nobody has said what its new version"):
        unknown.shop_on(MONDAY, Seen("a-wild-guess", NEW))
