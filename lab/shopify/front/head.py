"""What Shopify puts into the head of every page, the checkout included."""

from __future__ import annotations

import json

from lab.shopify.front.events import Event

# With it a theme tells the pixels of something that Shopify does not know. The script behind it
# comes last, so until then everything is kept.
_PUBLISH = (
    "window.Shopify = { analytics: { unheard: [], "
    "publish(name, customData) { this.unheard.push({ name, customData }); } } };"
)


def head(seen: list[Event]) -> str:
    """The server knows what a page shows. The browser tells it to the pixel."""
    told = {
        "pixel": "/web-pixels/custom.js",
        "events": [{"name": event.name, "data": event.data} for event in seen],
    }
    written = json.dumps(told, ensure_ascii=False).replace("</", "<\\/")
    return (
        '<link rel="stylesheet" href="/cdn/shopifycloud/runtime.css">'
        f'<script type="application/json" id="shopify-page">{written}</script>'
        f"<script>{_PUBLISH}</script>"
        '<script src="/cdn/shopifycloud/runtime.js" type="module"></script>'
    )
