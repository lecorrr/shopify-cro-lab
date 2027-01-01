from decimal import Decimal

import pytest

from crolab.contracts import HitName
from crolab.core.funnel import NOBODY, Funnel, Step, add_up, step_reached

# Of 100 visits 40 saw no product, 35 only looked, and so on; 5 bought.
SHOP = Funnel((40, 35, 9, 4, 3, 2, 2, 5), Decimal("310.00"))


def test_every_event_says_how_far_the_visit_got() -> None:
    assert {name: step_reached(name, 1) for name in HitName} == {
        HitName.PAGE_VIEWED: Step.VISIT,
        HitName.COLLECTION_VIEWED: Step.VISIT,
        HitName.PRODUCT_VIEWED: Step.PRODUCT,
        HitName.PRODUCT_ADDED_TO_CART: Step.CART,
        HitName.CART_VIEWED: Step.CART,
        HitName.CHECKOUT_STARTED: Step.CHECKOUT,
        HitName.CHECKOUT_CONTACT_INFO_SUBMITTED: Step.CHECKOUT,
        HitName.CHECKOUT_ADDRESS_INFO_SUBMITTED: Step.DETAILS,
        HitName.CHECKOUT_SHIPPING_INFO_SUBMITTED: Step.DELIVERY,
        HitName.PAYMENT_INFO_SUBMITTED: Step.PAYMENT,
        HitName.CHECKOUT_COMPLETED: Step.ORDER,
        HitName.TRIAL_SEEN: Step.VISIT,
    }


@pytest.mark.parametrize("quantity", [0, None])
def test_an_empty_cart_is_only_a_page(quantity: int | None) -> None:
    assert step_reached(HitName.CART_VIEWED, quantity) is Step.VISIT


def test_whoever_bought_has_passed_every_step() -> None:
    assert [SHOP.reached(step) for step in Step] == [100, 60, 25, 16, 12, 9, 7, 5]
    assert SHOP.visits == 100


def test_the_rates_of_a_shop() -> None:
    assert SHOP.conversion.value == 0.05
    assert SHOP.cart_abandonment.value == 0.8
    assert SHOP.checkout_abandonment.value == 1 - 5 / 16
    assert SHOP.share(Step.CART).value == 0.25
    assert SHOP.revenue_per_visit == Decimal("3.10")


def test_a_step_is_measured_against_the_one_before() -> None:
    assert SHOP.went_on(Step.CART).value == 25 / 60
    with pytest.raises(ValueError, match="nothing comes before the visit"):
        SHOP.went_on(Step.VISIT)


def test_sums_are_made_of_counts() -> None:
    other = Funnel((900, 0, 0, 0, 0, 0, 0, 0), Decimal("0.10"))
    both = add_up([SHOP, other])
    assert both.conversion.value == 0.005
    assert both.revenue == Decimal("310.10")


def test_a_day_without_visitors_has_no_rates() -> None:
    assert add_up([]) == NOBODY
    assert NOBODY.conversion.value is None
    assert NOBODY.revenue_per_visit is None


def test_a_step_cannot_get_lost() -> None:
    with pytest.raises(ValueError, match="a funnel has 8 steps, not 3"):
        Funnel((1, 2, 3))
