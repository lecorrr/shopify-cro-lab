"""What Shopify puts into the head of every page, the checkout included."""

from __future__ import annotations

import json

from lab.shopify.front.events import Event


def head(seen: list[Event]) -> str:
    """The server knows what a page shows. The browser tells it to the pixel, if it may."""
    told = {
        "pixel": "/web-pixels/custom.js",
        "events": [{"name": event.name, "data": event.data} for event in seen],
    }
    written = json.dumps(told, ensure_ascii=False).replace("</", "<\\/")
    return (
        '<link rel="stylesheet" href="/cdn/shopifycloud/runtime.css">'
        f'<script type="application/json" id="shopify-page">{written}</script>'
        '<script src="/cdn/shopifycloud/runtime.js" defer></script>'
    )
