"""A shop, opened in a browser as its visitors have it: on a phone and on a computer."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Literal

from playwright.async_api import (
    APIResponse,
    Browser,
    ElementHandle,
    Page,
    Playwright,
    Response,
    StorageState,
)
from pydantic import BaseModel, ValidationError

from crolab.contracts import Device
from walk import LOOK

# By the names that Playwright has for them. Both are a Chrome, because the browser is one too.
SCREENS = {Device.PHONE: "Pixel 7", Device.COMPUTER: "Desktop Chrome"}
# What Lighthouse calls “slow 4G”: 150 ms for a round trip, 1.6 Mbit/s down and 750 kbit/s up. When
# Lighthouse slows down a real browser, it asks for 562 ms. Chrome takes that for 3G, fetches more
# pictures ahead and is slower still. We take the milder one, so that nobody has to doubt it.
SLOW_4G = {
    "offline": False,
    "latency": 150,
    "downloadThroughput": 1.6 * 1024 * 1024 / 8,
    "uploadThroughput": 750 * 1024 / 8,
}


@dataclass(frozen=True, slots=True)
class Shop:
    """Paths have no slash in front, because a language of a shop may live in a folder of it."""

    browser: Browser
    devices: Mapping[Device, Mapping[str, Any]]
    url: str

    @asynccontextmanager
    async def visit(
        self, device: Device = Device.PHONE, before: StorageState | None = None
    ) -> AsyncIterator[Page]:
        """By somebody who was never here, or who has left with what is given as `before`."""
        context = await self.browser.new_context(
            base_url=f"{self.url}/", storage_state=before, **self.devices[device]
        )
        try:
            await context.add_init_script(path=LOOK)
            yield await context.new_page()
        finally:
            await context.close()


def shop_at(url: str, playwright: Playwright, browser: Browser) -> Shop:
    devices = {device: dict(playwright.devices[name]) for device, name in SCREENS.items()}
    for device in devices.values():
        del device["default_browser_type"]
    return Shop(browser, devices, url)


async def go(
    page: Page, path: str, until: Literal["commit", "domcontentloaded", "load"] = "load"
) -> None:
    answer = await page.goto(path, wait_until=until)
    if answer:
        stop_at_an_error(answer)


async def read[Told: BaseModel](page: Page, path: str, shape: type[Told]) -> Told:
    """What a shop on Shopify tells its scripts."""
    answer = await page.request.get(path)
    stop_at_an_error(answer)
    try:
        return shape.model_validate_json(await answer.body())
    except ValidationError as error:
        raise LookupError(f"{answer.url} does not answer as Shopify does") from error


def stop_at_an_error(answer: Response | APIResponse) -> None:
    """Such as that these were too many requests."""
    if answer.status >= 400:
        raise LookupError(f"{answer.url} answers with {answer.status}")


async def find(page: Page, thing: str) -> ElementHandle:
    """What is pressed is what has been measured, because the same script finds both."""
    found = (await page.evaluate_handle("thing => crolab.find(thing)", thing)).as_element()
    if found is None:
        raise LookupError(f"{page.url} has no {thing}")
    return found


async def snap(page: Page) -> bytes:
    """What is on the screen, one point of the picture for each of the page."""
    return await page.screenshot(type="jpeg", quality=80, scale="css", animations="disabled")
