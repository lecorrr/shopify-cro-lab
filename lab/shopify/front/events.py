"""What a pixel is told, in the shapes that Shopify publishes for its standard events."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from lab.shopify.catalogue import BY_VARIANT, Product, Variant
from lab.shopify.store import Line

CURRENCY = "EUR"

type Data = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Event:
    name: str
    data: Data


def page_viewed() -> Event:
    return Event("page_viewed", {})


def collection_viewed(title: str, products: Iterable[Product]) -> Event:
    first_of_each = [_variant(product, product.variants[0]) for product in products]
    collection = {"id": "", "title": title, "productVariants": first_of_each}
    return Event("collection_viewed", {"collection": collection})


def product_viewed(product: Product, variant: Variant) -> Event:
    return Event("product_viewed", {"productVariant": _variant(product, variant)})


def product_added_to_cart(line: Line) -> Event:
    return Event("product_added_to_cart", {"cartLine": _cart_line(line)})


def cart_viewed(token: str | None, lines: list[Line]) -> Event:
    cart = {
        "id": token,
        "attributes": [],
        "cost": {"totalAmount": _money(sum((_total(line) for line in lines), Decimal()))},
        "lines": [_cart_line(line) for line in lines],
        "totalQuantity": sum(line.quantity for line in lines),
    }
    return Event("cart_viewed", {"cart": cart})


def _money(amount: Decimal) -> Data:
    return {"amount": float(amount), "currencyCode": CURRENCY}


def _total(line: Line) -> Decimal:
    return BY_VARIANT[line.variant][1].price * line.quantity


def _variant(product: Product, variant: Variant) -> Data:
    return {
        "id": str(variant.id),
        "image": {"src": f"/cdn/shop/files/{product.handle}.jpg"},
        "price": _money(variant.price),
        "product": {
            "id": str(product.id),
            "title": product.title,
            "type": "Art print",
            "untranslatedTitle": product.title,
            "url": f"/products/{product.handle}",
            "vendor": "Hangwell",
        },
        "sku": f"{product.handle}-{variant.id % 100}",
        "title": variant.title,
        "untranslatedTitle": variant.title,
    }


def _cart_line(line: Line) -> Data:
    return {
        "cost": {"totalAmount": _money(_total(line))},
        "merchandise": _variant(*BY_VARIANT[line.variant]),
        "quantity": line.quantity,
    }
