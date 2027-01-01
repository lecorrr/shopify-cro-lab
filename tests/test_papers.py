"""What the papers point at is there."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
PAPERS = {
    str(paper.relative_to(ROOT)): paper.read_text()
    for paper in [*ROOT.glob("*.md"), *ROOT.glob("docs/**/*.md")]
}
FOLDERS = [
    "src",
    "lab",
    "walk",
    "audit",
    "trials",
    "pixel",
    "theme",
    "tests",
    "scripts",
    "deploy",
    ".github",
]


def anchors_in(paper: str) -> set[str]:
    """As GitHub makes them from the headings."""
    headings = re.findall(r"^#+ (.+)$", paper, flags=re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings}


@pytest.mark.parametrize("name", PAPERS)
def test_every_link_leads_somewhere(name: str) -> None:
    links = re.findall(r'(?:\]\(|src="|srcset=")([^)"]+)', PAPERS[name])
    lost = []
    for link in links:
        path, _, anchor = link.partition("#")
        if "://" in link:
            continue
        there = not path or (ROOT / name).parent.joinpath(path).exists()
        if not there or (anchor and not path and anchor not in anchors_in(PAPERS[name])):
            lost.append(link)
    assert lost == []


@pytest.mark.parametrize("name", PAPERS)
def test_every_command_exists(name: str) -> None:
    makefile = (ROOT / "Makefile").read_text().replace("\\\n", " ")
    (targets,) = re.findall(r"^\.PHONY: (.+)$", makefile, flags=re.MULTILINE)
    named = re.findall(r"(?:`|^)make ([a-z-]+)", PAPERS[name], flags=re.MULTILINE)
    assert set(named) - set(targets.split()) == set()


@pytest.mark.parametrize("name", PAPERS)
def test_every_file_that_is_named_exists(name: str) -> None:
    named = set(re.findall(r"`(?:[\w./-]+/)?([\w-]+\.(?:py|js|yaml|sh))`", PAPERS[name]))
    there = {file.name for folder in FOLDERS for file in (ROOT / folder).rglob("*")}
    assert named - there - {file.name for file in ROOT.iterdir()} == set()
