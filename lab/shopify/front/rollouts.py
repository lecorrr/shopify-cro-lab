"""Shopify's Rollouts, as far as an A/B test of the theme needs them.

While a test runs, one half of the visitors get the theme of the shop and the other half the draft.
Chance decides, and a cookie keeps it, so whoever comes back sees the same version again. The cookie
is necessary for the shop to work, so nobody is asked for it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from random import choice

from fastapi import Request

from crolab.contracts import Version
from crolab.plans import Plan
from lab.shopify.front.drops import Drop
from lab.shopify.front.theme import Theme

COOKIE = "_rollout"
PREVIEW = "preview_theme_id"
YEAR = 365 * 24 * 60 * 60


@dataclass(frozen=True, slots=True)
class Shown:
    theme: Theme
    # Has to be kept in the cookie, if this visitor is new to the test.
    version: str | None = None


class Rollouts:
    def __init__(self, theme: Theme, plans: Mapping[str, Plan], today: Callable[[], date]) -> None:
        self._theme, self._plans, self._today = theme, plans, today
        self._versions = {
            name: {
                version: theme.set_otherwise(_settings_of(name, plan, version))
                for version in Version
            }
            for name, plan in plans.items()
        }
        self._drafts = {
            str(plan.draft.theme): self._versions[name][Version.TREATMENT]
            for name, plan in plans.items()
        }

    def choose(self, request: Request) -> Shown:
        """A draft that somebody wants to look at comes first. It changes nothing for later."""
        draft = self._drafts.get(request.query_params.get(PREVIEW, ""))
        running = self._find_running()
        if draft or running is None:
            return Shown(draft or self._theme)
        kept = request.cookies.get(COOKIE)
        for version, theme in self._versions[running].items():
            if kept == f"{running}.{version}":
                return Shown(theme)
        version = choice(list(Version))
        return Shown(self._versions[running][version], f"{running}.{version}")

    def _find_running(self) -> str | None:
        today = self._today()
        return next((name for name, plan in self._plans.items() if today in plan.ran), None)


def _settings_of(name: str, plan: Plan, version: Version) -> Drop:
    label: Drop = {"trial": name, "trial_version": version.value}
    return plan.draft.settings | label if version is Version.TREATMENT else label
