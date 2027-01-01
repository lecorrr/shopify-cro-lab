"""The live hits of the desk, in a window beside the shop."""

from __future__ import annotations

from time import monotonic

from playwright.sync_api import BrowserContext, Locator

from tests.browser.conftest import DESK, SHOP


class LiveView:
    def __init__(self, window: BrowserContext, customer: BrowserContext) -> None:
        self._page, self._customer = window.new_page(), customer

    def shows(self, what: str, times: int = 1) -> Locator:
        """Waits for it, because no customer leaves a page as fast as this robot would."""
        give_up = monotonic() + 10
        while True:
            self._page.goto(f"{DESK}/live")
            of_this_browser = self._page.get_by_role("row").filter(has_text=self._visitor())
            rows = of_this_browser.filter(has_text=what)
            if (count := rows.count()) == times:
                return rows
            assert monotonic() < give_up, f"{what} is there {count} times, and not {times}"

    def _visitor(self) -> str:
        """The number of this browser, which it has from the moment its owner agreed."""
        cookies = self._customer.cookies(SHOP)
        names = [cookie["value"] for cookie in cookies if cookie["name"] == "_client_id"]
        return names[0][:8] if names else "nobody yet"
