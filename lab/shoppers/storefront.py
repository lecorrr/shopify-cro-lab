"""The shop as one visitor meets it: with a version of a test, and with what was decided by then."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from random import Random

from crolab.contracts import Version
from crolab.plans import Plan
from lab.shoppers.mistakes import Loss, losses_to
from lab.shoppers.world import EVERY_MISTAKE, LOSE_THE_COOKIE, Mistake, Reached

_VERSIONS = tuple(Version)


@dataclass(frozen=True, slots=True)
class Effect:
    """What a new version really does to people. No shop can know it."""

    mends: frozenset[Mistake]
    costs: tuple[Loss, ...] = ()
    opens_with_largest: bool = False


# Written down before the first of these tests was played, and not changed since.
EFFECTS = {
    "button-below-price": Effect(mends=frozenset({Mistake.BUTTON_BELOW_TEXT})),
    # The first price that people see is more than twice as high. But no print opens sold out.
    "largest-size-first": Effect(
        mends=frozenset({Mistake.SOLD_OUT_FIRST}),
        costs=(Loss(Reached.CART, lambda _: 0.20),),
        opens_with_largest=True,
    ),
    "picture-to-scale": Effect(mends=frozenset({Mistake.SIZES_WITHOUT_SCALE})),
}


@dataclass(frozen=True, slots=True)
class Seen:
    """What the page of a print tells the pixel while a test runs."""

    trial: str
    version: Version


@dataclass(frozen=True, slots=True)
class Storefront:
    losses: tuple[Loss, ...]
    opens_with_largest: bool = False
    seen: Seen | None = None


class Timetable:
    """Which test runs on which day, and which new versions everybody sees by then."""

    def __init__(
        self, plans: Mapping[str, Plan], mistakes: frozenset[Mistake] = EVERY_MISTAKE
    ) -> None:
        self._plans, self._mistakes = plans, mistakes
        self._running = {day: name for name, plan in plans.items() for day in _days_of(plan)}
        self._built: dict[tuple[date, Seen | None], Storefront] = {}

    def meet(self, random: Random, day: date, before: Seen | None = None) -> Storefront:
        """Whoever has seen a version of the test sees the same again, unless the cookie is gone."""
        running = self._running.get(day)
        if running is None:
            return self.shop_on(day)
        if before and before.trial == running and random.random() >= LOSE_THE_COOKIE:
            return self.shop_on(day, before)
        return self.shop_on(day, Seen(running, random.choice(_VERSIONS)))

    def shop_on(self, day: date, seen: Seen | None = None) -> Storefront:
        if (day, seen) not in self._built:
            self._built[day, seen] = self._build(day, seen)
        return self._built[day, seen]

    def _build(self, day: date, seen: Seen | None) -> Storefront:
        new = [name for name, plan in self._plans.items() if _is_live(plan, day)]
        if seen and seen.version is Version.TREATMENT:
            new.append(seen.trial)
        effects = [_effect_of(name) for name in new]
        mended = frozenset(mistake for effect in effects for mistake in effect.mends)
        return Storefront(
            losses=losses_to(self._mistakes - mended)
            + tuple(loss for effect in effects for loss in effect.costs),
            opens_with_largest=any(effect.opens_with_largest for effect in effects),
            seen=seen,
        )


# Whatever is decided on a Monday is done in the course of that day, and nobody meets it before
# Tuesday. Otherwise it would change the last two hours that it was based on: in Amsterdam the
# Monday begins while the desk still counts the Sunday.
def _days_of(plan: Plan) -> Iterator[date]:
    yield from plan.ran.each_day()
    if plan.after.stopped:
        yield plan.after.stopped


def _is_live(plan: Plan, day: date) -> bool:
    return plan.after.live is not None and plan.after.live < day


def _effect_of(trial: str) -> Effect:
    if trial not in EFFECTS:
        raise KeyError(f"{trial}: nobody has said what its new version really does to people")
    return EFFECTS[trial]
