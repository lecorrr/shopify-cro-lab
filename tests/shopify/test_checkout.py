"""From the cart to an order, and what the pixel hears on the way."""

from datetime import UTC, datetime

import httpx2
import pytest
from fastapi.testclient import TestClient

from crolab.shopify.admin import AdminApi
from tests.shopify.conftest import TOKEN
from tests.shopify.customer import ADDRESS, CARD, Customer

MONDAY = datetime(2026, 9, 7, tzinfo=UTC)


def test_a_customer_signs_in_before_anything_else(customer: Customer) -> None:
    customer.add()
    customer.check_out()
    assert customer.path.endswith("/sign-in")
    assert customer.seen == []


def test_a_wrong_code_does_not_sign_anybody_in(customer: Customer) -> None:
    customer.add()
    customer.check_out()
    customer.send(f"{customer.checkout}/sign-in", {"email": "mila@example.com"})
    customer.send(f"{customer.checkout}/code", {"code": "no"})
    assert "That is not the code." in customer.page.text
    assert customer.open(f"{customer.checkout}/payment").url.path.endswith("/sign-in")


@pytest.mark.parametrize("step", ["shipping", "payment", "thank-you"])
def test_no_step_can_be_left_out(customer: Customer, step: str) -> None:
    customer.add()
    customer.check_out()
    customer.sign_in()
    assert customer.open(f"{customer.checkout}/{step}").url.path.endswith("/information")


def test_nobody_pays_before_the_address_is_known(customer: Customer) -> None:
    customer.add()
    customer.check_out()
    customer.sign_in()
    customer.pay()
    assert customer.path.endswith("/information")


def test_what_delivery_costs_is_told_after_the_address(customer: Customer) -> None:
    customer.add()
    assert "Delivery is calculated at checkout" in customer.page.text
    customer.check_out()
    customer.sign_in()
    assert "€5.95" not in customer.page.text
    customer.send(f"{customer.checkout}/information", ADDRESS)
    assert "€5.95" in customer.page.text


def test_every_step_is_told_once(customer: Customer) -> None:
    customer.add()
    customer.check_out()
    customer.sign_in()
    assert customer.seen == ["page_viewed", "checkout_started"]
    customer.send(f"{customer.checkout}/information", ADDRESS)
    assert customer.seen == [
        "page_viewed",
        "checkout_contact_info_submitted",
        "checkout_address_info_submitted",
    ]
    customer.send(f"{customer.checkout}/shipping", {"option": "standard"})
    assert customer.seen == ["page_viewed", "checkout_shipping_info_submitted"]
    customer.pay()
    assert customer.seen == ["page_viewed", "payment_info_submitted", "checkout_completed"]
    customer.open(customer.path)
    assert customer.seen == ["page_viewed"]


def test_a_card_that_is_declined_places_no_order(customer: Customer) -> None:
    customer.come_to_payment()
    customer.pay("2")
    assert "Your card was declined." in customer.page.text
    assert customer.seen == ["page_viewed", "payment_info_submitted"]
    customer.pay("1")
    assert "Your order #1001 is confirmed." in customer.page.text


def test_whoever_pays_twice_has_one_order(customer: Customer) -> None:
    customer.come_to_payment()
    paid_at = customer.path
    customer.pay()
    customer.send(paid_at, CARD)
    assert "Your order #1001 is confirmed." in customer.page.text
    assert customer.seen == ["page_viewed"]


def test_the_order_reaches_the_admin_api_as_a_test(customer: Customer, client: TestClient) -> None:
    customer.come_to_payment()
    customer.pay()
    token = customer.checkout.rsplit("/", 1)[1]
    client.headers["X-Shopify-Access-Token"] = TOKEN
    assert isinstance(client, httpx2.Client)
    [[order]] = list(AdminApi(client).orders_changed_since(MONDAY))
    assert (order.checkout, order.is_test) == (token, True)
    assert (str(order.subtotal), str(order.delivery)) == ("24.95", "5.95")


def test_only_who_has_the_token_can_hand_in_orders(client: TestClient) -> None:
    assert client.post("/lab/orders", json=[]).status_code == 401
    headers = {"X-Shopify-Access-Token": TOKEN}
    assert client.post("/lab/orders", json=[], headers=headers).status_code == 204
