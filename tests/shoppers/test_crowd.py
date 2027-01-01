"""Who comes, and what keeps them from buying."""

from collections import Counter
from datetime import timedelta
from decimal import Decimal
from random import Random

import pytest

from lab.shopify.catalogue import BY_VARIANT
from lab.shopify.store import Line
from lab.shoppers.baskets import POPULAR, Basket, keep_what_is_chosen, some_basket
from lab.shoppers.crowd import Visit
from lab.shoppers.mistakes import LOSSES, Customer, Wish
from lab.shoppers.world import (
    COUNTRIES,
    EVERY_MISTAKE,
    GO_ON,
    SOURCES,
    SOURCES_OF_RETURNS,
    Mistake,
    Reached,
)
from tests.shoppers.people import some_people

PLAIN = Basket((Line(811001, 1),))
FRAMED = Basket((Line(811002, 1),))
MANY = Basket((Line(811007, 2),))
OF_A_SOLD_OUT_PRINT = Basket((Line(810104, 1),))


def some_visits(mistakes: frozenset[Mistake] = EVERY_MISTAKE, people: int = 12_000) -> list[Visit]:
    return [visit for visits in some_people(people, mistakes=mistakes) for visit in visits]


def conversion(visits: list[Visit]) -> float:
    return sum(visit.reached is Reached.ORDER for visit in visits) / len(visits)


def test_shares_add_up_to_everybody() -> None:
    assert sum(source.share for source in SOURCES) == pytest.approx(1)
    assert sum(country.share for country in COUNTRIES.values()) == pytest.approx(1)
    assert sum(SOURCES_OF_RETURNS.values()) == pytest.approx(1)
    assert {len(chances) for chances in GO_ON.values()} == {len(Reached) - 1}


def test_the_same_seed_brings_the_same_people() -> None:
    assert some_visits(people=300) == some_visits(people=300)


def test_people_come_as_the_world_says() -> None:
    visits = some_visits()
    of_all = len(visits)
    countries = Counter(visit.visitor.country for visit in visits)
    assert countries["NL"] / of_all == pytest.approx(0.38, abs=0.02)
    assert 0.6 < sum(visit.visitor.is_counted for visit in visits) / of_all < 0.68
    assert 0.65 < sum(visit.visitor.device == "phone" for visit in visits) / of_all < 0.75


def test_whoever_left_a_full_cart_finds_it_again() -> None:
    people = [each for each in some_people(12_000) if len(each) == 2]
    came_back = [(first, second) for first, second in people if second.has_old_basket]
    assert came_back
    for first, second in came_back:
        assert second.basket == first.basket
        assert second.reached >= Reached.CART
        assert second.at > first.at + timedelta(minutes=1)


def test_the_shop_loses_half_of_its_orders_to_its_mistakes() -> None:
    assert conversion(some_visits()) == pytest.approx(0.022, abs=0.004)
    assert conversion(some_visits(mistakes=frozenset())) == pytest.approx(0.042, abs=0.006)


def customer(
    device: str = "computer",
    country: str = "DE",
    basket: Basket = PLAIN,
    has_account: bool = False,
) -> Customer:
    return Customer(device, country, has_account, Wish.for_(basket))


@pytest.mark.parametrize(
    ("mistake", "harmed", "spared"),
    [
        (Mistake.HEAVY_PICTURES, customer("phone"), customer("computer")),
        (Mistake.BUTTON_BELOW_TEXT, customer("phone"), customer("tablet")),
        (Mistake.SOLD_OUT_FIRST, customer(basket=OF_A_SOLD_OUT_PRINT), customer()),
        (Mistake.ACCOUNT_REQUIRED, customer(), customer(has_account=True)),
        (Mistake.LATE_DELIVERY_COST, customer(basket=FRAMED), customer()),
        (Mistake.LATE_DELIVERY_COST, customer(), customer(basket=MANY)),
        (Mistake.CARDS_ONLY, customer(country="NL"), customer(country="IE")),
    ],
)
def test_a_mistake_costs_most_where_it_is_met(
    mistake: Mistake, harmed: Customer, spared: Customer
) -> None:
    loss = LOSSES[mistake]
    assert 1 > loss.share(harmed) > loss.share(spared) >= 0


def test_every_mistake_costs_something() -> None:
    assert list(LOSSES) == list(Mistake)


def test_nobody_can_put_a_sold_out_print_into_the_cart() -> None:
    random = Random(5)
    wanted = {line.variant for _ in range(3_000) for line in some_basket(random).lines}
    assert all(BY_VARIANT[variant][1].is_available for variant in wanted)
    assert {BY_VARIANT[variant][0].handle for variant in wanted} == set(POPULAR)


def test_every_fourth_keeps_the_largest_size_with_the_frame_that_they_wanted() -> None:
    random = Random(5)
    small_in_oak = Basket((Line(811002, 2),))
    kept = Counter(keep_what_is_chosen(random, small_in_oak) for _ in range(4_000))
    large_in_oak = Basket((Line(811008, 2),))
    assert set(kept) == {small_in_oak, large_in_oak}
    assert kept[large_in_oak] / 4_000 == pytest.approx(0.25, abs=0.03)
    assert keep_what_is_chosen(random, large_in_oak) == large_in_oak


def test_a_basket_knows_what_it_costs() -> None:
    basket = Basket((Line(811005, 1), Line(810301, 2)))
    assert (basket.goods, basket.quantity, basket.delivery) == (Decimal("138.85"), 3, Decimal(0))
