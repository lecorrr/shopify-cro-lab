"""The objects a theme can use, with the names that they have in Shopify. Prices are in cents."""

from __future__ import annotations

from decimal import Decimal
from html import escape
from typing import Any

from lab.shopify.catalogue import (
    BY_VARIANT,
    COLLECTIONS,
    FRAMED,
    FRAMES,
    FREE_DELIVERY_FROM,
    PRODUCTS,
    ROLLED,
    SIZES,
    Product,
    Variant,
)
from lab.shopify.front.liquid import CDN
from lab.shopify.store import Line

type Drop = dict[str, Any]

SHOP: Drop = {"name": "Hangwell", "url": "https://hangwell.example"}
ROUTES: Drop = {
    "root_url": "/",
    "cart_url": "/cart",
    "all_products_collection_url": "/collections/all",
}
ALL = "all"

PAGES = {
    "delivery": {
        "title": "Delivery and returns",
        "content": (
            "<p>We print to order and hand the parcel over within two working days. From then on it"
            " takes one to three days in the Netherlands, Belgium and Germany, and two to five in"
            " Austria, France and Ireland.</p><h2>What delivery costs</h2><table>"
            f"<tr><td>Prints without a frame</td><td>€{ROLLED}</td></tr>"
            f"<tr><td>Prints in a frame</td><td>€{FRAMED}</td></tr>"
            f"<tr><td>Orders from €{FREE_DELIVERY_FROM}</td><td>free</td></tr></table>"
            "<h2>Sending something back</h2><p>You have thirty days. The label is in the box, and"
            " we pay for the way back.</p>"
        ),
    },
    "about": {
        "title": "About Hangwell",
        "content": (
            "<p>We are four people, two printers and a saw in Haarlem. We draw the prints, print"
            " them and build the frames.</p><p>Hangwell is also an invention: it was made to show"
            " how a shop is measured and improved. Nothing here can be bought.</p>"
        ),
    },
}


def in_cents(amount: Decimal) -> int:
    return int(amount * 100)


def variant_drop(product: Product, variant: Variant) -> Drop:
    return {
        "id": variant.id,
        "title": variant.title,
        "options": [variant.size, variant.frame],
        "option1": variant.size,
        "option2": variant.frame,
        "price": in_cents(variant.price),
        "available": variant.is_available,
        "url": f"/products/{product.handle}?variant={variant.id}",
    }


def product_drop(product: Product, selected: int | None = None) -> Drop:
    variants = [variant_drop(product, variant) for variant in product.variants]
    return {
        "id": product.id,
        "handle": product.handle,
        "title": product.title,
        "description": f"<p>{escape(product.story)}</p>",
        "url": f"/products/{product.handle}",
        "featured_image": {
            "src": f"{CDN}/files/{product.handle}.jpg",
            "width": 3000,
            "height": 4200,
            "alt": f"{product.title}, art print",
        },
        "price_min": min(variant["price"] for variant in variants),
        "variants": variants,
        "selected_variant": next((each for each in variants if each["id"] == selected), None),
        "options_with_values": [
            {"name": "Size", "values": [size for size, _, _ in SIZES]},
            {"name": "Frame", "values": list(FRAMES)},
        ],
        "metafields": {"hangwell": {"wall": product.wall}},
    }


def collection_drop(handle: str) -> Drop | None:
    if handle != ALL and handle not in COLLECTIONS:
        return None
    return {
        "handle": handle,
        "title": "All prints" if handle == ALL else COLLECTIONS[handle],
        "url": f"/collections/{handle}",
        "products": [
            product_drop(product)
            for product in PRODUCTS
            if handle == ALL or handle in product.collections
        ],
    }


def cart_drop(lines: list[Line]) -> Drop:
    items = []
    for number, line in enumerate(lines, start=1):
        product, variant = BY_VARIANT[line.variant]
        shown = product_drop(product)
        price = in_cents(variant.price)
        items.append(
            {
                "product": shown,
                "variant": variant_drop(product, variant),
                "quantity": line.quantity,
                "image": shown["featured_image"],
                "url": f"/products/{product.handle}?variant={variant.id}",
                "url_to_remove": f"/cart/change?line={number}&quantity=0",
                "final_price": price,
                "final_line_price": price * line.quantity,
            }
        )
    return {
        "items": items,
        "item_count": sum(line.quantity for line in lines),
        "total_price": sum(item["final_line_price"] for item in items),
    }


def menu_drop(handle: str, path: str) -> Drop:
    titles = {"main-menu": "Prints", "footer": "Help"}
    links = {
        "main-menu": [
            ("All prints", "/collections/all"),
            *((title, f"/collections/{handle}") for handle, title in list(COLLECTIONS.items())[1:]),
        ],
        "footer": [(page["title"], f"/pages/{name}") for name, page in PAGES.items()],
    }
    return {
        "title": titles[handle],
        "links": [
            {"title": title, "url": url, "active": url == path} for title, url in links[handle]
        ],
    }
