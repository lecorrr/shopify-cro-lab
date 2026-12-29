"""What Hangwell sells and what it charges for delivery."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

# Size, price of the print, and what a frame adds.
SIZES = (
    ("30 × 40 cm", Decimal("24.95"), Decimal("35.00")),
    ("50 × 70 cm", Decimal("39.95"), Decimal("49.00")),
    ("70 × 100 cm", Decimal("59.95"), Decimal("79.00")),
)
NO_FRAME = "No frame"
FRAMES = (NO_FRAME, "Oak", "Black")

FREE_DELIVERY_FROM = Decimal("99.00")
ROLLED = Decimal("5.95")
FRAMED = Decimal("12.95")

COLLECTIONS = {
    "best-sellers": "Best-sellers",
    "landscapes": "Landscapes",
    "shapes": "Shapes",
    "plants": "Plants",
}
# The smallest size of these two is what most people look for, and what is gone.
SOLD_OUT = {("low-tide", "30 × 40 cm", NO_FRAME), ("ridge-line", "30 × 40 cm", NO_FRAME)}


@dataclass(frozen=True, slots=True)
class Variant:
    id: int
    size: str
    frame: str
    price: Decimal
    is_available: bool

    @property
    def title(self) -> str:
        return f"{self.size} / {self.frame}"

    @property
    def is_framed(self) -> bool:
        return self.frame != NO_FRAME


@dataclass(frozen=True, slots=True)
class Product:
    id: int
    handle: str
    title: str
    collections: tuple[str, ...]
    wall: str
    story: str
    variants: tuple[Variant, ...]


def _variants(product: int, handle: str) -> tuple[Variant, ...]:
    kinds = [
        (size, frame, price if frame == NO_FRAME else price + framing)
        for size, price, framing in SIZES
        for frame in FRAMES
    ]
    return tuple(
        Variant(
            id=product * 100 + number,
            size=size,
            frame=frame,
            price=price,
            is_available=(handle, size, frame) not in SOLD_OUT,
        )
        for number, (size, frame, price) in enumerate(kinds, start=1)
    )


def _load() -> tuple[Product, ...]:
    entries = json.loads(Path(__file__).with_name("products.json").read_text(encoding="utf-8"))
    return tuple(
        Product(
            id=number,
            handle=entry["handle"],
            title=entry["title"],
            collections=tuple(entry["collections"]),
            wall=entry["wall"],
            story=entry["story"],
            variants=_variants(number, entry["handle"]),
        )
        for number, entry in enumerate(entries, start=8101)
    )


PRODUCTS = _load()
BY_HANDLE = {product.handle: product for product in PRODUCTS}
BY_VARIANT = {
    variant.id: (product, variant) for product in PRODUCTS for variant in product.variants
}


def delivery_cost(goods: Decimal, variants: Iterable[Variant]) -> Decimal:
    if goods >= FREE_DELIVERY_FROM:
        return Decimal("0.00")
    return FRAMED if any(variant.is_framed for variant in variants) else ROLLED
