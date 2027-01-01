"""How likely somebody goes on to the next step, and how likely they come back another day."""

from __future__ import annotations

from collections.abc import Iterable

from lab.shoppers.mistakes import Customer, Loss
from lab.shoppers.world import COME_BACK_AFTER, COME_BACK_WITH_A_CART, GO_ON, Reached, Source


def chance_of(step: Reached, customer: Customer, source: Source, losses: Iterable[Loss]) -> float:
    """For somebody who has got as far as the step before it."""
    chance = GO_ON[customer.device][step - 2]
    if step is Reached.PRODUCT:
        chance *= source.curiosity
    if step is Reached.CART:
        chance *= source.desire
    for loss in losses:
        if loss.before is step:
            chance *= 1 - loss.share(customer)
    return chance


def how_it_ends(
    customer: Customer, source: Source, losses: Iterable[Loss], begin: Reached = Reached.SHOP
) -> dict[Reached, float]:
    """How likely a visit gets to each step and no further."""
    ends = {}
    gets_here = 1.0
    for step in range(begin, Reached.ORDER):
        goes_on = chance_of(Reached(step + 1), customer, source, losses)
        ends[Reached(step)] = gets_here * (1 - goes_on)
        gets_here *= goes_on
    return ends | {Reached.ORDER: gets_here}


def chance_to_come_back(reached: Reached) -> float:
    return COME_BACK_AFTER.get(reached, COME_BACK_WITH_A_CART)


def leaves_a_full_cart(reached: Reached) -> bool:
    """And finds it again as they left it."""
    return Reached.CART <= reached < Reached.ORDER


def has_made_an_account(reached: Reached) -> bool:
    return reached >= Reached.CHECKOUT
