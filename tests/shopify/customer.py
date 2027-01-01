"""A customer without a browser: opens pages, fills in forms, and sees what the pixel is told."""

from __future__ import annotations

import json
import re
from typing import Any

from fastapi.testclient import TestClient
from httpx2 import Response

ECLIPSE_30 = 811001
ADDRESS = {
    "country": "NL",
    "first_name": "Mila",
    "last_name": "Jansen",
    "street": "Museumstraat 1",
    "postal_code": "1071 XX",
    "city": "Amsterdam",
}
CARD = {"number": "1", "name": "M Jansen", "expiry": "12 / 29", "security_code": "123"}

_TOLD = re.compile(r'<script type="application/json" id="shopify-page">(.*?)</script>', re.DOTALL)
_PUBLISHED = re.compile(r"Shopify\.analytics\.publish\('([\w:]+)', {(.*?)}\);", re.DOTALL)
_FIELD = re.compile(r'(\w+): ("[^"]*")')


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
        for name, fields in _PUBLISHED.findall(self.page.text):
            data = {field: json.loads(value) for field, value in _FIELD.findall(fields)}
            events.append({"name": name, "customData": data})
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

    def change(self, line: int, quantity: int) -> Response:
        return self.open(f"/cart/change?line={line}&quantity={quantity}")

    def check_out(self, *quantities: int) -> Response:
        """Presses the button in the cart, whose name the browser sends without a value."""
        updates = [("updates[]", str(quantity)) for quantity in quantities or (1,)]
        content = "&".join(f"{name}={value}" for name, value in [*updates, ("checkout", "")])
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        self.page = self.client.post("/cart", content=content, headers=headers)
        return self.page

    @property
    def checkout(self) -> str:
        return "/".join(self.path.split("/")[:3])

    def sign_in(self) -> Response:
        self.send(f"{self.checkout}/sign-in", {"email": "mila@example.com"})
        code = re.search(r"<strong>(\d{6})</strong>", self.page.text)
        assert code is not None
        return self.send(f"{self.checkout}/code", {"code": code[1]})

    def come_to_payment(self) -> None:
        self.add()
        self.check_out()
        self.sign_in()
        self.send(f"{self.checkout}/information", ADDRESS)
        self.send(f"{self.checkout}/shipping", {"option": "standard"})

    def pay(self, card: str = "1") -> Response:
        return self.send(f"{self.checkout}/payment", CARD | {"number": card})
