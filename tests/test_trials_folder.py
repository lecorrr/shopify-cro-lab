from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from crolab.contracts import Version
from crolab.folders import FolderError
from crolab.trials_folder import PLAN, read_plans, read_trials

WRITTEN = """
title = "A button that is higher up"
written = 2026-09-03
begins = 2026-09-07
weeks = 4
decides = "order"
why = "It is far down."
change = "Move it up."
expect = "More orders."
then = { won = "Keep it.", lost = "Drop it.", undecided = "Drop it too." }
draft = { theme = 101, settings = { button = "high" } }
"""
NEXT = WRITTEN.replace("2026-09-07", "2026-10-05").replace("101", "102")


def write(folder: Path, name: str, text: str) -> None:
    (folder / name).mkdir()
    (folder / name / PLAN).write_text(text)
    for version in Version:
        Image.new("RGB", (390, 844)).save(folder / name / f"{version}.jpg")


def wrong_in(folder: Path) -> tuple[str, ...]:
    with pytest.raises(FolderError) as error:
        read_trials(folder)
    return error.value.wrong


def test_plans_come_in_the_order_in_which_the_tests_begin(tmp_path: Path) -> None:
    write(tmp_path, "a-room", NEXT)
    write(tmp_path, "low-button", WRITTEN)
    first, second = read_trials(tmp_path)
    assert (first.name, second.name) == ("low-button", "a-room")
    assert first.plan.title == "A button that is higher up"
    assert first.pictures[Version.TREATMENT].path == tmp_path / "low-button" / "treatment.jpg"
    assert first.pictures[Version.CONTROL].height == 844


def test_a_plan_can_be_read_before_there_are_pictures_of_it(tmp_path: Path) -> None:
    write(tmp_path, "low-button", WRITTEN)
    (tmp_path / "low-button" / "treatment.jpg").unlink()
    assert list(read_plans(tmp_path)) == ["low-button"]
    assert wrong_in(tmp_path) == (f"{tmp_path}/low-button/treatment.jpg: there is no such picture",)


def test_everything_that_is_wrong_is_told_at_once(tmp_path: Path) -> None:
    write(tmp_path, "Low button", WRITTEN)
    write(tmp_path, "a-room", WRITTEN.replace("2026-09-07", "2026-09-28"))
    write(tmp_path, "b-side", WRITTEN.replace("weeks = 4", "weeks = 0"))
    write(tmp_path, "c-major", WRITTEN + "hunch = 1")
    assert wrong_in(tmp_path) == (
        f"{tmp_path}/b-side/plan.toml: weeks: Input should be greater than or equal to 2",
        f"{tmp_path}/c-major/plan.toml: hunch: Extra inputs are not permitted",
        "Low button: small letters, digits and hyphens make the name of a test",
        "a-room begins while Low button is running",
    )


def test_the_next_test_can_begin_as_soon_as_one_was_stopped(tmp_path: Path) -> None:
    write(tmp_path, "low-button", WRITTEN + "after = { stopped = 2026-09-21 }")
    write(tmp_path, "a-room", NEXT.replace("2026-10-05", "2026-09-21"))
    assert list(read_plans(tmp_path)) == ["low-button", "a-room"]


def test_a_test_can_run_again_with_the_same_draft(tmp_path: Path) -> None:
    write(tmp_path, "low-button", WRITTEN)
    write(tmp_path, "low-button-again", NEXT.replace("102", "101"))
    assert list(read_plans(tmp_path)) == ["low-button", "low-button-again"]


def test_one_theme_cannot_be_two_versions(tmp_path: Path) -> None:
    write(tmp_path, "low-button", WRITTEN)
    write(tmp_path, "a-room", NEXT.replace("102", "101").replace('"high"', '"low"'))
    assert wrong_in(tmp_path) == ("low-button and a-room have one theme, 101, with two settings",)


def test_a_plan_with_another_name_is_not_passed_over(tmp_path: Path) -> None:
    write(tmp_path, "low-button", WRITTEN)
    write(tmp_path, "a-room", NEXT)
    (tmp_path / "a-room" / PLAN).rename(tmp_path / "a-room" / "Plan.toml")
    (tmp_path / "notes.txt").write_text("Files beside the folders are nobody's plan.")
    assert wrong_in(tmp_path) == (f"{tmp_path}/a-room/plan.toml: No such file or directory",)


@pytest.mark.parametrize("name", [".", "no-such-folder"])
def test_a_folder_without_tests_is_the_wrong_folder(tmp_path: Path, name: str) -> None:
    folder = tmp_path / name
    assert wrong_in(folder) == (f"{folder}: there is no folder with a plan.toml in it",)
