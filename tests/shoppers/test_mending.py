"""What it would bring to mend a mistake, worked out and held against a crowd that is played."""

from collections import Counter
from decimal import Decimal
from itertools import islice
from random import Random

import pytest

from lab.shoppers.crowd import Crowd
from lab.shoppers.mending import Newcomer, expected_orders, what_mending_brings
from lab.shoppers.mistakes import Customer, Wish
from lab.shoppers.world import EVERY_MISTAKE, Mistake, Reached

PEOPLE = 30_000


def played(mistakes: frozenset[Mistake]) -> tuple[Counter[Newcomer], int]:
    newcomers: Counter[Newcomer] = Counter()
    orders = 0
    for visits in islice(Crowd(Random(3), mistakes).people(), PEOPLE):
        newcomers[Newcomer.of(visits[0])] += 1
        orders += sum(visit.reached is Reached.ORDER for visit in visits)
    return newcomers, orders


@pytest.fixture(scope="module")
def newcomers() -> Counter[Newcomer]:
    return played(EVERY_MISTAKE)[0]


@pytest.mark.parametrize(
    "mistakes",
    [EVERY_MISTAKE, EVERY_MISTAKE - {Mistake.ACCOUNT_REQUIRED}, frozenset[Mistake]()],
)
def test_as_many_orders_as_a_crowd_places_that_is_sent_through_the_shop(
    mistakes: frozenset[Mistake],
) -> None:
    people, orders = played(mistakes)
    # By chance alone the number is off by its root, and by three times that once in 400 times.
    assert expected_orders(people, mistakes) == pytest.approx(orders, abs=3 * orders**0.5)


def test_one_person_by_hand() -> None:
    """Somebody on a phone, in a shop that makes one mistake: it wants an account."""
    wish = Wish(opens_sold_out=False, delivery=Decimal(0))
    somebody = Newcomer("Direct", Customer("phone", "NL", has_account=False, wish=wish))
    # From the cart to the checkout go 66%, but without an account 16% of them leave, and 5% of
    # those who have forgotten their password.
    new, known = 0.66 * 0.84, 0.66 * 0.95
    pay = 0.74 * 0.92 * 0.93 * 0.93
    cart = 0.55 * 0.136 * 1.2
    order = cart * new * pay
    # Whoever left a cart comes back to it, 34 of 100. In the checkout they have made an account.
    left_in_cart, left_in_checkout = cart * (1 - new), cart * new - order
    finish = 0.34 * (left_in_cart * new + left_in_checkout * known) * pay
    # The others begin again, half of them directly and the rest by search, by mail and by an ad.
    way = 0.5 * 1.2 + 0.2 * 1.02 * 1.1 + 0.18 * 1.15 * 1.5 + 0.12 * 1.08 * 1.35
    begin = 0.55 * 0.136 * way
    again = (0.04 * 0.45 + 0.15 * (0.55 - cart)) * begin * new * pay
    once_more = 0.08 * order * begin * known * pay
    assert expected_orders({somebody: 1}, frozenset({Mistake.ACCOUNT_REQUIRED})) == pytest.approx(
        order + finish + again + once_more
    )


def test_what_keeps_one_of_25_from_everything_brings_one_of_24(
    newcomers: Counter[Newcomer],
) -> None:
    brings = what_mending_brings(newcomers)
    assert brings[Mistake.SIZES_WITHOUT_SCALE] == pytest.approx(1 / 24, abs=0.002)


def test_no_mistake_alone_costs_as_much_as_all_of_them(newcomers: Counter[Newcomer]) -> None:
    brings = what_mending_brings(newcomers)
    assert set(brings) == set(Mistake)
    now = expected_orders(newcomers, EVERY_MISTAKE)
    without_any = expected_orders(newcomers, frozenset()) / now - 1
    assert 0 < min(brings.values()) < max(brings.values()) < sum(brings.values()) < without_any
