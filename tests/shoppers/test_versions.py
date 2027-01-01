"""What a version makes people do, worked out and held against a crowd that is played."""

from collections import Counter
from decimal import Decimal
from functools import cache

import pytest

from crolab.contracts import Version
from crolab.plans import Measure
from lab.shopify.catalogue import BY_HANDLE
from lab.shopify.store import Line
from lab.shoppers.baskets import Basket
from lab.shoppers.crowd import Visit
from lab.shoppers.mistakes import Customer, Wish
from lab.shoppers.storefront import EFFECTS, Seen, Storefront, Timetable
from lab.shoppers.versions import Expected, Looker, expect
from lab.shoppers.world import Reached
from tests.shoppers.people import MONDAY, four_weeks, some_people

OLD, NEW = Version.CONTROL, Version.TREATMENT
PEOPLE = 30_000


@cache
def played(trial: str) -> dict[Version, list[Visit]]:
    """The first visits of those who looked at a print while the test ran."""
    people = some_people(PEOPLE, plans=four_weeks(trial), since=MONDAY)
    looked = [visits[0] for visits in people if visits[0].reached >= Reached.PRODUCT]
    return {
        version: [visit for visit in looked if visit.seen == Seen(trial, version)]
        for version in Version
    }


def expected(trial: str, version: Version) -> Expected:
    """From what those wanted who saw the old one."""
    lookers = Counter(
        Looker(each.channel, each.customer, each.basket) for each in played(trial)[OLD]
    )
    return expect(lookers, Timetable(four_weeks(trial)).shop_on(MONDAY, Seen(trial, version)))


@pytest.mark.parametrize("trial", EFFECTS)
@pytest.mark.parametrize("version", Version)
def test_as_much_as_a_crowd_does_that_meets_the_version(trial: str, version: Version) -> None:
    visits, each = played(trial)[version], expected(trial, version)
    carts = sum(visit.reached >= Reached.CART for visit in visits)
    bought = [visit.basket.goods for visit in visits if visit.reached is Reached.ORDER]
    # By chance alone a number is off by its root, and by three times that once in 400 times.
    assert each[Measure.CART] * len(visits) == pytest.approx(carts, abs=3 * carts**0.5)
    orders = len(bought)
    assert each[Measure.ORDER] * len(visits) == pytest.approx(orders, abs=3 * orders**0.5)
    spread = float(sum(goods**2 for goods in bought)) ** 0.5
    assert each[Measure.REVENUE] * len(visits) == pytest.approx(float(sum(bought)), abs=3 * spread)


@pytest.mark.parametrize(
    ("trial", "carts"), [("button-below-price", 1 / 0.8), ("picture-to-scale", 1 / 0.96)]
)
def test_what_a_mistake_has_taken_comes_back_when_it_is_mended(trial: str, carts: float) -> None:
    old, new = expected(trial, OLD), expected(trial, NEW)
    on_phones = [visit.customer.device == "phone" for visit in played(trial)[OLD]]
    if trial == "button-below-price":
        assert 1 < new.carts / old.carts < carts
        assert 0.6 < sum(on_phones) / len(on_phones) < 0.8
    else:
        for measure in Measure:
            assert new[measure] / old[measure] == pytest.approx(carts)


def small_print(quantity: int = 1) -> Basket:
    return Basket((Line(BY_HANDLE["low-tide"].variants[0].id, quantity),))


def test_one_person_by_hand() -> None:
    """Somebody at a computer who wants a small print, in a shop that makes no mistakes."""
    customer = Customer("computer", "IE", has_account=False, wish=Wish.for_(small_print()))
    somebody = {Looker("Direct", customer, small_print()): 3}
    cart = 0.153 * 1.2
    order = cart * 0.72 * 0.79 * 0.930 * 0.945 * 0.945
    as_it_is = expect(somebody, Storefront(losses=()))
    assert as_it_is.carts == pytest.approx(cart)
    assert as_it_is.orders == {Decimal("24.95"): pytest.approx(order)}
    assert as_it_is[Measure.REVENUE] == pytest.approx(24.95 * order)
    # Every fourth keeps the largest size, which is chosen already.
    largest = expect(somebody, Storefront(losses=(), opens_with_largest=True))
    assert largest.orders == {
        Decimal("59.95"): pytest.approx(0.25 * order),
        Decimal("24.95"): pytest.approx(0.75 * order),
    }
    assert largest[Measure.ORDER] == pytest.approx(order)


def test_more_of_both_is_as_much_more_money() -> None:
    each = Expected(0.1, {Decimal(25): 0.02, Decimal(60): 0.01})
    more = each.more(carts=1.1, orders=1.2)
    assert [more[measure] for measure in Measure] == pytest.approx([0.11, 0.036, 1.2 * 1.1])
