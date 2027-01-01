"""Photographs both versions of every A/B test, and puts the pictures beside its plan."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Playwright, ViewportSize, sync_playwright

from crolab.contracts import Device, Version
from crolab.plans import Plan
from crolab.trials_folder import read_plans
from scripts.docs import CHROMIUM, SHOP, open_page

TRIALS = Path(__file__).parents[1] / "trials"
PRINT = f"{SHOP}/products/eclipse"
PHONE, COMPUTER = ViewportSize(width=390, height=844), ViewportSize(width=1280, height=650)


def photograph(playwright: Playwright, browser: Browser, plan: Plan, version: Version) -> bytes:
    """From the name of the print on. What is above it or beside it is the same in both."""
    on_a_phone = plan.device is Device.PHONE
    device = playwright.devices["iPhone 13"] if on_a_phone else {}
    screen = PHONE if on_a_phone else COMPUTER
    draft = f"?preview_theme_id={plan.draft.theme}" if version is Version.TREATMENT else ""
    page = open_page(
        browser, PRINT + draft, **(device | {"viewport": screen, "device_scale_factor": 1})
    )
    if not draft and "publish('crolab:trial_seen'" in page.content():
        raise SystemExit("A test is running, so chance decides which version this browser sees.")
    page.evaluate("scrollTo(0, document.querySelector('.product__about').offsetTop)")
    left = page.locator(".product__about").evaluate("(box) => box.getBoundingClientRect().left")
    picture = page.screenshot(
        type="jpeg",
        quality=82,
        clip={"x": left, "y": 0, "width": screen["width"] - left, "height": screen["height"]},
    )
    page.context.close()
    return picture


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=CHROMIUM)
        for name, plan in read_plans(TRIALS).items():
            both = {version: photograph(playwright, browser, plan, version) for version in Version}
            if both[Version.CONTROL] == both[Version.TREATMENT]:
                raise SystemExit(
                    f"{name}: both versions look the same. The shop reads the plans when it "
                    "starts. Was this one there by then?"
                )
            for version, picture in both.items():
                (TRIALS / name / f"{version}.jpg").write_bytes(picture)


if __name__ == "__main__":
    main()
