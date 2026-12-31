"""The first minute: what opens by itself, what is asked, and how long everything takes."""

from __future__ import annotations

from base64 import b64decode
from dataclasses import dataclass

from playwright.async_api import Page, StorageState
from playwright.async_api import TimeoutError as TookTooLong

from crolab.contracts import Device
from crolab.facts import PATIENCE, WATCHED_FOR, CookieQuestion, Loading, PopUp
from crolab.facts import Page as Place
from walk.shop import SLOW_4G, Shop, go, snap

HOME = "./"
# Seconds after which a page that is still loading is photographed.
MOMENTS = (1, 3, 6, 9, 12)


@dataclass(frozen=True, slots=True)
class FirstVisit:
    question: CookieQuestion | None
    pop_up: PopUp | None
    picture: bytes
    # Whoever comes back with this has said no to cookies and closed the window.
    leaves_with: StorageState


async def arrive(shop: Shop, device: Device) -> FirstVisit:
    async with shop.visit(device) as page:
        # A window may open while the pictures are still on their way.
        await go(page, HOME, until="domcontentloaded")
        opened = await page.evaluate("seconds => crolab.whatOpens(seconds)", WATCHED_FOR)
        asked = await page.evaluate("crolab.cookieQuestion()")
        question = CookieQuestion.model_validate(asked) if asked else None
        picture = await snap(page)
        if opened:
            await page.keyboard.press("Escape")
        if question and question.refuse:
            await _say_no(page, question.refuse.says)
        # A shop remembers both a moment later.
        await page.wait_for_timeout(500)
        return FirstVisit(
            question=question,
            pop_up=PopUp(
                device=device, after=round(opened["after"], 1), covers=round(opened["covers"], 2)
            )
            if opened
            else None,
            picture=picture,
            leaves_with=await page.context.storage_state(),
        )


async def _say_no(page: Page, by: str) -> None:
    await page.evaluate("crolab.sayNo()")
    try:
        await page.wait_for_function("crolab.cookieQuestion() === null", timeout=5_000)
    except TookTooLong as error:
        raise LookupError(f"{page.url} asks about cookies again after “{by}”") from error


async def load_slowly(
    shop: Shop, before: StorageState, place: Place, path: str
) -> tuple[Loading, list[bytes]]:
    """Measured, and photographed at every one of MOMENTS."""
    async with shop.visit(Device.PHONE, before) as page:
        wire = await page.context.new_cdp_session(page)
        await wire.send("Network.emulateNetworkConditions", SLOW_4G)
        await go(page, path, until="commit")
        pictures = []
        screen = {"x": 0, "y": 0, "scale": 1, **(page.viewport_size or {})}
        for moment in MOMENTS:
            await _wait_until(page, moment)
            # Playwright's own picture would wait for the fonts, and they are on their way as well.
            shot = await wire.send(
                "Page.captureScreenshot", {"format": "jpeg", "quality": 80, "clip": screen}
            )
            pictures.append(b64decode(shot["data"]))
        await _wait_until(page, PATIENCE)
        measured = await page.evaluate("crolab.arrival()")
    late = measured["largest_after"]
    return Loading(
        page=place,
        largest_after=None if late is None else round(late, 1),
        shift=round(measured["shift"], 2),
    ), pictures


async def _wait_until(page: Page, second: float) -> None:
    await page.wait_for_timeout(max(0, 1000 * second - await page.evaluate("performance.now()")))
