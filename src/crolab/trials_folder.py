"""The folder of the A/B tests: for each one a plan, and a picture of both versions."""

from __future__ import annotations

import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from itertools import combinations, pairwise
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from crolab.contracts import TrialName, Version
from crolab.folders import FolderError, Picture, find_missing, parse_file, read_picture
from crolab.plans import Plan

PLAN = "plan.toml"
_NAME: TypeAdapter[str] = TypeAdapter(TrialName)


@dataclass(frozen=True, slots=True)
class PlannedTrial:
    # The theme tells it to the pixel, so it is in every hit of the test.
    name: str
    plan: Plan
    pictures: Mapping[Version, Picture]


def read_trials(folder: Path) -> list[PlannedTrial]:
    plans = read_plans(folder)
    paths = {
        name: {version: folder / name / f"{version}.jpg" for version in Version} for name in plans
    }
    if wrong := find_missing(path for both in paths.values() for path in both.values()):
        raise FolderError(*wrong)
    return [
        PlannedTrial(
            name, plan, {version: read_picture(path) for version, path in paths[name].items()}
        )
        for name, plan in plans.items()
    ]


def read_plans(folder: Path) -> dict[str, Plan]:
    """In the order in which they begin."""
    plans: dict[str, Plan] = {}
    wrong: list[str] = []
    for trial in sorted(folder.glob("*/")):
        try:
            plans[trial.name] = parse_file(trial / PLAN, _parse)
        except FolderError as error:
            wrong.extend(error.wrong)
    plans = dict(sorted(plans.items(), key=lambda item: item[1].begins))
    if wrong := [*wrong, *_contradictions(plans)]:
        raise FolderError(*wrong)
    if not plans:
        raise FolderError(f"{folder}: there is no folder with a {PLAN} in it")
    return plans


def _parse(text: str) -> Plan:
    return Plan.model_validate(tomllib.loads(text))


def _contradictions(plans: Mapping[str, Plan]) -> Iterator[str]:
    for name in plans:
        try:
            _NAME.validate_python(name)
        except ValidationError:
            yield f"{name}: small letters, digits and hyphens make the name of a test"
    for (earlier, one), (later, other) in pairwise(plans.items()):
        if other.begins in one.ran:
            yield f"{later} begins while {earlier} is running"
    for (name, plan), (another, other) in combinations(plans.items(), 2):
        # The same test may run again.
        if plan.draft.theme == other.draft.theme and plan.draft != other.draft:
            yield f"{name} and {another} have one theme, {plan.draft.theme}, with two settings"
