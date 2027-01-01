"""What it would really bring to mend a mistake.

Nobody is sent through the shop for this. The same crowd buys a different number of prints every
time it comes, by chance alone, and a mistake that costs one order in a hundred is lost in that. So
this adds up the chances themselves, for the people who did come.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

from lab.shoppers.chances import (
    chance_to_come_back,
    has_made_an_account,
    how_it_ends,
    leaves_a_full_cart,
)
from lab.shoppers.crowd import BY_CHANNEL
from lab.shoppers.mistakes import Customer, Loss, Wish, losses_to
from lab.shoppers.world import EVERY_MISTAKE, SOURCES_OF_RETURNS, Mistake, Reached


@dataclass(frozen=True, slots=True)
class Newcomer:
    """Somebody on their first visit."""

    channel: str
    customer: Customer


def what_mending_brings(newcomers: Mapping[Newcomer, int]) -> dict[Mistake, float]:
    """How many more orders there would be, as a share of all, if this one alone were mended."""
    now = expected_orders(newcomers, EVERY_MISTAKE)
    return {
        mistake: expected_orders(newcomers, EVERY_MISTAKE - {mistake}) / now - 1
        for mistake in Mistake
    }


def expected_orders(newcomers: Mapping[Newcomer, int], mistakes: frozenset[Mistake]) -> float:
    """From all of them together, on their first visit and on the second."""
    losses = losses_to(mistakes)
    orders = 0.0
    begin_again: defaultdict[Customer, float] = defaultdict(float)
    for newcomer, people in newcomers.items():
        source = BY_CHANNEL[newcomer.channel]
        for reached, share in how_it_ends(newcomer.customer, source, losses).items():
            orders += people * share if reached is Reached.ORDER else 0
            come_back = people * share * chance_to_come_back(reached)
            customer = replace(newcomer.customer, has_account=has_made_an_account(reached))
            if leaves_a_full_cart(reached):
                from_the_cart = how_it_ends(customer, source, losses, Reached.CART)
                orders += come_back * from_the_cart[Reached.ORDER]
            else:
                begin_again[customer] += come_back
    wishes = _wishes(newcomers)
    return orders + sum(
        people * _orders_of_a_return(customer, wishes, losses)
        for customer, people in begin_again.items()
    )


def _wishes(newcomers: Mapping[Newcomer, int]) -> dict[Wish, float]:
    counted: Counter[Wish] = Counter()
    for newcomer, people in newcomers.items():
        counted[newcomer.customer.wish] += people
    return {wish: count / counted.total() for wish, count in counted.items()}


def _orders_of_a_return(
    customer: Customer, wishes: Mapping[Wish, float], losses: Iterable[Loss]
) -> float:
    """Whoever begins again wants something new, and may have found another way to the shop."""
    return sum(
        by_channel
        * by_wish
        * how_it_ends(replace(customer, wish=wish), BY_CHANNEL[channel], losses)[Reached.ORDER]
        for channel, by_channel in SOURCES_OF_RETURNS.items()
        for wish, by_wish in wishes.items()
    )
