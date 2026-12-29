from decimal import Decimal

import pytest

from lab.pictures.prints import PRINTS
from lab.shopify.catalogue import BY_HANDLE, BY_VARIANT, COLLECTIONS, PRODUCTS, delivery_cost


def test_every_print_that_is_sold_has_a_picture() -> None:
    assert set(PRINTS) == set(BY_HANDLE)


def test_every_print_comes_in_three_sizes_with_and_without_a_frame() -> None:
    assert {len(product.variants) for product in PRODUCTS} == {9}
    assert len(BY_VARIANT) == 108


def test_every_print_stands_in_a_collection_that_exists() -> None:
    assert {name for product in PRODUCTS for name in product.collections} == set(COLLECTIONS)


@pytest.mark.parametrize(
    ("chosen", "cost"),
    [
        (["30 × 40 cm / No frame"], "5.95"),
        (["30 × 40 cm / Oak"], "12.95"),
        (["30 × 40 cm / No frame", "30 × 40 cm / Oak"], "12.95"),
        (["70 × 100 cm / Oak"], "0.00"),
        (["70 × 100 cm / No frame", "50 × 70 cm / No frame"], "0.00"),
    ],
)
def test_delivery_costs_what_the_parcel_needs_and_nothing_from_99_euros(
    chosen: list[str], cost: str
) -> None:
    by_title = {variant.title: variant for variant in BY_HANDLE["eclipse"].variants}
    variants = [by_title[title] for title in chosen]
    goods = sum((variant.price for variant in variants), Decimal())
    assert delivery_cost(goods, variants) == Decimal(cost)
