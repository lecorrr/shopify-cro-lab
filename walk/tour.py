"""The whole walk, and everything it has found."""

from __future__ import annotations

from asyncio import TaskGroup
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from crolab.contracts import Device
from crolab.facts import Ends, Facts, Loading
from crolab.facts import Page as Place
from walk.arrival import HOME, MOMENTS, FirstVisit, arrive, load_slowly
from walk.checkout import Buyer, Way, go_to_pay
from walk.pages import LIST, Around, Offer, look_around, photograph_button, read_offers
from walk.shop import SCREENS, Shop

type Photographs = dict[str, bytes]


@dataclass(frozen=True, slots=True)
class Walked:
    first: dict[Device, FirstVisit]
    offers: list[Offer]
    loading: list[Loading]
    around: dict[Device, Around]
    way: Way


async def walk(
    shop: Shop, buyer: Buyer, *, axe: str | None, today: date
) -> tuple[Facts, Photographs]:
    """What there is, and photographs of it by their names."""
    async with TaskGroup() as group:
        visits = {device: group.create_task(arrive(shop, device)) for device in SCREENS}
    first = {device: visit.result() for device, visit in visits.items()}
    # From here on everybody has said no to cookies.
    before = first[Device.PHONE].leaves_with
    offers = await read_offers(shop, before)
    bought = _first(offers, opens_in_stock=True)
    if bought is None:
        raise LookupError(f"nothing in {shop.url}/{LIST} can be bought right away")
    closed = _first(offers, opens_in_stock=False)

    # Nothing else goes on meanwhile. It would take time from the shop, and show in the seconds.
    slowly = {Place.HOME: HOME, Place.COLLECTION: LIST, Place.PRODUCT: bought.path}
    async with TaskGroup() as group:
        loading = {
            place: group.create_task(load_slowly(shop, before, place, path))
            for place, path in slowly.items()
        }
    async with TaskGroup() as group:
        around = {
            device: group.create_task(look_around(shop, device, before, bought, axe))
            for device in SCREENS
        }
        sold_out = closed and group.create_task(photograph_button(shop, before, closed))
    # The last, because it may ask for a code, and nobody should type one in vain.
    way = await go_to_pay(shop, before, bought, buyer, axe)

    walked = Walked(
        first=first,
        offers=offers,
        loading=[task.result()[0] for task in loading.values()],
        around={device: task.result() for device, task in around.items()},
        way=way,
    )
    photographs = _photographs(walked)
    for moment, picture in zip(MOMENTS, loading[Place.PRODUCT].result()[1], strict=True):
        photographs[f"loading-{moment}"] = picture
    if sold_out:
        photographs["sold-out"] = sold_out.result()
    return _facts(shop, walked, today, has_axe=axe is not None), photographs


def _first(offers: Iterable[Offer], *, opens_in_stock: bool) -> Offer | None:
    in_stock = (each for each in offers if each.product.variants_in_stock)
    return next((each for each in in_stock if each.product.opens_in_stock is opens_in_stock), None)


def _facts(shop: Shop, walked: Walked, today: date, *, has_axe: bool) -> Facts:
    phone, computer = walked.around[Device.PHONE], walked.around[Device.COMPUTER]
    barriers = [*phone.barriers, *computer.barriers, *walked.way.barriers]
    return Facts(
        shop=shop.url,
        walked_on=today,
        loading=tuple(walked.loading),
        pictures=(*phone.pictures, *computer.pictures),
        way_to_products=Ends(phone=phone.way_to_products, computer=computer.way_to_products),
        price=Ends(phone=phone.price, computer=computer.price),
        button_to_buy=Ends(phone=phone.button_to_buy, computer=computer.button_to_buy),
        button_to_checkout=Ends(
            phone=phone.button_to_checkout, computer=computer.button_to_checkout
        ),
        barriers=tuple(barriers) if has_axe else None,
        cards=phone.cards,
        products=tuple(each.product for each in walked.offers),
        cookie_question=walked.first[Device.PHONE].question,
        pop_ups=tuple(each.pop_up for each in walked.first.values() if each.pop_up),
        asks_for_a_code=phone.asks_for_a_code,
        links=tuple(phone.links),
        checkout=walked.way.checkout,
    )


def _photographs(walked: Walked) -> Photographs:
    return {
        "first-visit": walked.first[Device.PHONE].picture,
        "product-on-a-computer": walked.around[Device.COMPUTER].photographs["product-1"],
        **walked.way.photographs,
        **walked.around[Device.PHONE].photographs,
    }
