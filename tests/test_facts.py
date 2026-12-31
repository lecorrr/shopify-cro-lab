import pytest

from crolab.facts import Page
from tests.core.builders import checkout, facts, product


def test_a_checkout_that_was_not_walked_to_its_end_is_no_fact() -> None:
    for pages in ([], [Page.CART, Page.DELIVERY]):
        halfway = [{"page": page, "amounts": []} for page in pages]
        with pytest.raises(ValueError, match="the last stop of a checkout is the payment"):
            facts(checkout=checkout(stops=halfway))


def test_what_a_shop_writes_gives_no_orders_to_a_terminal() -> None:
    found = facts(products=[product(title="Low\x1b[31m Tide\x9b1A\n")])
    assert found.products[0].title == "Low [31m Tide 1A"
