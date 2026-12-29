"""A real browser, and the shop and the desk of `make demo`."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator

import pytest
from playwright.sync_api import Browser, BrowserContext, Playwright, sync_playwright

SHOP = os.environ.get("SHOP_URL", "http://localhost:8940")
DESK = os.environ.get("DESK_URL", "http://localhost:8941")
SECONDS = 1000

type NewContext = Callable[..., BrowserContext]


@pytest.fixture(scope="session")
def playwright() -> Iterator[Playwright]:
    with sync_playwright() as playwright:
        yield playwright


@pytest.fixture(scope="session")
def browser(playwright: Playwright) -> Iterator[Browser]:
    browser = playwright.chromium.launch(
        executable_path=os.environ.get("CHROMIUM"),
        # Otherwise the pixel's frame is a process of its own, and on a busy machine Playwright
        # comes too late to some of them: it neither notes nor stops what they send.
        args=["--disable-site-isolation-trials"],
    )
    yield browser
    browser.close()


@pytest.fixture
def visitor(browser: Browser) -> Iterator[NewContext]:
    """Opens the browser of somebody who was never here before."""
    contexts: list[BrowserContext] = []

    def arrive(**device: object) -> BrowserContext:
        context = browser.new_context(**device)  # type: ignore[arg-type]
        context.set_default_timeout(10 * SECONDS)
        contexts.append(context)
        return context

    yield arrive
    for context in contexts:
        context.close()
