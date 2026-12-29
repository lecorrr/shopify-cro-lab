"""A customer without a browser: opens pages, fills in forms, and sees what the pixel is told."""

from __future__ import annotations

import json
import re
from typing import Any

from fastapi.testclient import TestClient
from httpx2 import Response

ECLIPSE_30 = 811001
_TOLD = re.compile(r'<script type="application/json" id="shopify-page">(.*?)</script>', re.DOTALL)


class Customer:
    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.open("/")

    @property
    def path(self) -> str:
        return self.page.url.path

    @property
    def events(self) -> list[dict[str, Any]]:
        """What the page tells the pixel. A page without a pixel tells nothing."""
        told = _TOLD.search(self.page.text)
        events: list[dict[str, Any]] = json.loads(told[1])["events"] if told else []
        return events

    @property
    def seen(self) -> list[str]:
        return [event["name"] for event in self.events]

    def open(self, path: str) -> Response:
        self.page = self.client.get(path)
        return self.page

    def send(self, path: str, data: dict[str, str]) -> Response:
        """Sends a form, and lands wherever the shop leads."""
        self.page = self.client.post(path, data=data)
        return self.page

    def add(self, variant: int = ECLIPSE_30) -> Response:
        return self.send("/cart/add", {"id": str(variant), "quantity": "1"})
