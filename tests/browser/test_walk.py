"""The walk through the shop of `make demo`, held against what the audit was written about."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx2
import pytest

from crolab.audit_folder import FACTS, PICTURES
from crolab.core.audit import answer_all
from crolab.facts import Facts
from tests.browser.conftest import DESK, SHOP

pytestmark = pytest.mark.browser

ROOT = Path(__file__).parents[2]
SIGN_IN = ("--email", "audit@example.com", "--code-at", ".note strong")
AXE = ("--axe", "node_modules/axe-core/axe.min.js")


def walk(shop: str, folder: Path) -> subprocess.CompletedProcess[str]:
    # The sandbox of a browser does not start everywhere, and this shop is ours.
    command = [sys.executable, "-m", "walk", shop, str(folder), *SIGN_IN, *AXE, "--no-sandbox"]
    return subprocess.run(  # noqa: S603
        command, cwd=ROOT, capture_output=True, text=True, timeout=150, check=False
    )


def leaves(value: Any, at: str = "") -> Iterator[tuple[str, Any]]:
    if not isinstance(value, dict | list | tuple):
        yield at, value
        return
    parts = value.items() if isinstance(value, dict) else enumerate(value)
    for name, part in parts:
        yield from leaves(part, f"{at}/{name}")


def found_in(folder: Path) -> dict[str, Any]:
    """Without what is another on every day and on every machine."""
    facts = Facts.model_validate_json((folder / FACTS).read_text())
    found = facts.model_dump(mode="json", exclude={"shop", "walked_on", "loading"})
    for window in found["pop_ups"]:
        del window["after"]
    return dict(leaves(found)) | {each.rule.key: each.seen.verdict for each in answer_all(facts)}


def pictures(folder: Path) -> set[str]:
    return {picture.name for picture in (folder / PICTURES).iterdir()}


def test_whoever_walks_again_finds_the_same_and_is_not_counted(tmp_path: Path) -> None:
    before = httpx2.get(f"{DESK}/live").text
    (tmp_path / PICTURES).mkdir()
    (tmp_path / PICTURES / "of-last-year.jpg").touch()
    done = walk(SHOP, tmp_path)
    assert done.returncode == 0, done.stderr
    assert found_in(tmp_path) == pytest.approx(found_in(ROOT / "audit"), abs=0.1)
    assert pictures(tmp_path) == pictures(ROOT / "audit") | {"of-last-year.jpg"}
    assert "of-last-year" in done.stderr
    assert "11 of 19 rules are broken" in done.stdout
    assert httpx2.get(f"{DESK}/live").text == before


def test_a_walk_that_cannot_go_on_leaves_the_folder_alone(tmp_path: Path) -> None:
    done = walk(f"{SHOP}/nl", tmp_path)
    assert (done.returncode, done.stderr) == (1, f"walk: {SHOP}/nl/ answers with 404\n")
    assert list(tmp_path.iterdir()) == []
