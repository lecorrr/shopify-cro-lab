from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from crolab.audit_folder import FACTS, FINDINGS, PICTURES, read_audit
from crolab.folders import FolderError, Picture
from tests.core.builders import facts

FINDING = """
[[findings]]
rules = ["no-code-asked-for"]
title = "The cart asks for a code"
photographs = [{ name = "cart", shows = "The cart" }]
why = "Some leave to look for one."
change = "Fold it away."
how = "do"
because = "Those who have one still find it."
days = 0.5
"""


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """One mistake, one finding that speaks of it, and one picture."""
    (tmp_path / FACTS).write_text(facts(asks_for_a_code=True).model_dump_json())
    (tmp_path / FINDINGS).write_text(FINDING)
    (tmp_path / PICTURES).mkdir()
    Image.new("RGB", (412, 839)).save(tmp_path / PICTURES / "cart.jpg")
    return tmp_path


def wrong_in(folder: Path) -> tuple[str, ...]:
    with pytest.raises(FolderError) as error:
        read_audit(folder)
    return error.value.wrong


def test_the_three_parts_are_read_together(folder: Path) -> None:
    audit = read_audit(folder)
    assert audit.facts.asks_for_a_code
    assert [finding.title for finding in audit.findings.findings] == ["The cart asks for a code"]
    assert audit.pictures["cart"].path == folder / PICTURES / "cart.jpg"


@pytest.mark.parametrize("progressive", [False, True])
def test_the_size_of_a_picture_comes_from_the_picture(folder: Path, progressive: bool) -> None:
    path = folder / PICTURES / "cart.jpg"
    Image.new("RGB", (1280, 720)).save(path, progressive=progressive, exif=b"Exif\0\0" + b"x" * 700)
    picture = read_audit(folder).pictures["cart"]
    assert (picture.width, picture.height, picture.is_wide) == (1280, 720, True)


def test_everything_that_is_wrong_is_told_at_once(folder: Path) -> None:
    (folder / FACTS).write_text(facts().model_dump_json())
    (folder / FINDINGS).write_text(FINDING + FINDING.replace("no-code-asked-for", "no-codes"))
    (folder / PICTURES / "cart.jpg").unlink()
    assert wrong_in(folder) == (
        "a finding speaks of no-codes, which is no rule",
        "a finding speaks of no-code-asked-for, which is not broken",
        f"{folder}/pictures/cart.jpg: there is no such picture",
    )


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        (FACTS, "{}", "facts.json: shop: Field required"),
        (FACTS, "{", "facts.json: Invalid JSON"),
        (FINDINGS, "[[findings]", "findings.toml: "),
        (FINDINGS, FINDING.replace("0.5", "-1"), "findings.toml: findings.0.days: Input should be"),
        (FINDINGS, FINDING.replace("days", "day"), "findings.toml: findings.0.days: Field require"),
        (FINDINGS, FINDING + FINDING, "findings.toml: Value error, two findings speak of no-code"),
    ],
)
def test_what_is_wrong_is_named_with_its_file_and_its_place(
    folder: Path, name: str, text: str, message: str
) -> None:
    (folder / name).write_text(text)
    wrong = wrong_in(folder)
    assert any(line.startswith(f"{folder}/{message}") for line in wrong), wrong


@pytest.mark.parametrize("name", [FACTS, FINDINGS])
def test_a_file_that_is_not_there_is_named(folder: Path, name: str) -> None:
    (folder / name).unlink()
    assert wrong_in(folder) == (f"{folder}/{name}: No such file or directory",)


def test_a_picture_has_to_be_one(folder: Path) -> None:
    (folder / PICTURES / "cart.jpg").write_text("<svg/>")
    assert wrong_in(folder) == (f"{folder}/pictures/cart.jpg: this is no JPEG",)


def test_a_picture_that_was_not_written_to_its_end_is_named(folder: Path) -> None:
    picture = folder / PICTURES / "cart.jpg"
    whole = picture.read_bytes()
    frame = whole.index(b"\xff\xc0")
    for written in (2, 3, 20, frame + 1, frame + 2, frame + 8, frame + 9, len(whole) - 1):
        picture.write_bytes(whole[:written])
        assert wrong_in(folder) == (f"{picture}: this JPEG is cut off",)
    # Some programs leave a note behind the end.
    picture.write_bytes(whole + b"made by hand")
    assert read_audit(folder).pictures["cart"] == Picture(picture, 412, 839)
