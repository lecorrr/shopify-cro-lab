"""The pages of the shop, rendered with the real theme."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from lab.shopify.catalogue import BY_HANDLE
from lab.shopify.front.files import files
from tests.shopify.customer import ECLIPSE_30, Customer

LOW_TIDE_SOLD_OUT = 810101


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("/", "Good walls start with one nail"),
        ("/collections/all", "Contour No. 9"),
        ("/collections/plants", "Single Stem"),
        ("/cart", "Your cart is empty."),
        ("/pages/delivery", "What delivery costs"),
        *((f"/products/{handle}", product.title) for handle, product in BY_HANDLE.items()),
    ],
)
def test_a_page_opens(customer: Customer, path: str, text: str) -> None:
    page = customer.open(path)
    assert page.status_code == 200
    assert text in page.text


@pytest.mark.parametrize(
    "path", ["/products/mona-lisa", "/collections/cats", "/pages/jobs", "/checkouts/none", "/x"]
)
def test_what_is_not_there_is_an_empty_wall(customer: Customer, path: str) -> None:
    page = customer.open(path)
    assert page.status_code == 404
    assert "This wall is empty" in page.text


def test_an_address_is_never_written_into_a_page_as_it_is(customer: Customer) -> None:
    assert '"><script>' not in customer.open('/x"><script>alert(1)</script>').text


def test_the_same_print_twice_is_one_line(customer: Customer) -> None:
    customer.add()
    customer.add()
    assert customer.page.text.count('class="line"') == 1
    assert customer.page.text.count("€49.90") == 2  # the line and the subtotal


def test_a_line_goes_when_its_quantity_is_nothing(customer: Customer) -> None:
    customer.add()
    customer.open("/cart/change?line=1&quantity=0")
    assert "Your cart is empty." in customer.page.text


def test_a_product_tells_a_script_what_it_costs_and_what_is_in_stock(customer: Customer) -> None:
    low_tide = customer.open("/products/low-tide.js").json()
    assert (low_tide["id"], low_tide["title"], len(low_tide["images"])) == (8101, "Low Tide", 1)
    first, second = low_tide["variants"][:2]
    # In cents, as Shopify does it.
    assert (first["id"], first["price"], first["available"]) == (LOW_TIDE_SOLD_OUT, 2495, False)
    assert second["available"]
    assert customer.open("/products/mona-lisa.js").status_code == 404


def test_a_cart_tells_a_script_what_its_goods_cost(customer: Customer) -> None:
    assert customer.open("/cart.js").json() == {"item_count": 0, "total_price": 0}
    customer.add()
    customer.add()
    assert customer.open("/cart.js").json() == {"item_count": 2, "total_price": 4990}


def test_what_is_sold_out_cannot_be_bought(customer: Customer) -> None:
    page = customer.open("/products/low-tide")
    assert 'name="add" disabled' in page.text
    assert customer.add(LOW_TIDE_SOLD_OUT).status_code == 422


def test_a_cart_that_another_window_has_changed_is_not_checked_out(customer: Customer) -> None:
    customer.add()
    customer.add(ECLIPSE_30 + 1)
    assert customer.check_out(1).status_code == 400


def test_the_pixel_hears_of_a_print_in_the_cart_once(customer: Customer) -> None:
    customer.add()
    assert customer.seen == ["page_viewed", "product_added_to_cart", "cart_viewed"]
    added = customer.events[1]["data"]["cartLine"]
    assert added["merchandise"]["id"] == str(ECLIPSE_30)
    customer.open("/cart")
    assert customer.seen == ["page_viewed", "cart_viewed"]


def test_a_picture_is_the_next_larger_one(client: TestClient) -> None:
    def width(wanted: int) -> str:
        return client.get(f"/cdn/shop/files/eclipse.jpg?width={wanted}").text

    assert [width(128), width(600), width(601), width(5000)] == ["600", "600", "1200", "3000"]


def test_only_files_of_the_folder_are_served(client: TestClient) -> None:
    assert client.get("/cdn/shop/t/1/assets/base.css").status_code == 200
    assert client.get("/cdn/shop/t/1/assets/..%2Flayout%2Ftheme.liquid").status_code == 404


def test_the_pixel_is_told_where_the_desk_is(tmp_path: Path) -> None:
    pixel = tmp_path / "pixel.js"
    pixel.write_text("const COLLECTOR = 'https://elsewhere.example';")
    with pytest.raises(ValueError, match="does not send to"):
        files(Path("theme"), tmp_path, pixel, "http://127.0.0.1:8941/collect")
