"""The folder of an audit: what the walk has seen, what somebody has written about it, pictures.

It is read once, and as a whole. Whoever reads the audit cannot know that something is missing.
"""

from __future__ import annotations

import struct
import tomllib
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, ValidationError

from crolab.core.audit import find_contradictions
from crolab.facts import Facts
from crolab.findings import Findings

FACTS, FINDINGS, PICTURES = "facts.json", "findings.toml", "pictures"


class AuditError(Exception):
    """With everything that is wrong, so that nobody has to mend one thing to learn of the next."""

    def __init__(self, *wrong: str) -> None:
        super().__init__("; ".join(wrong))
        self.wrong = wrong


@dataclass(frozen=True, slots=True)
class Picture:
    path: Path
    width: int
    height: int

    @property
    def is_wide(self) -> bool:
        return self.width > self.height


@dataclass(frozen=True, slots=True)
class AuditFolder:
    facts: Facts
    findings: Findings
    pictures: Mapping[str, Picture]


def read_audit(folder: Path) -> AuditFolder:
    facts = _parse(folder / FACTS, Facts.model_validate_json)
    findings = _parse(folder / FINDINGS, _parse_findings)
    names = dict.fromkeys(
        photograph.name for finding in findings.findings for photograph in finding.photographs
    )
    paths = {name: folder / PICTURES / f"{name}.jpg" for name in names}
    missing = [f"{path}: there is no such picture" for path in paths.values() if not path.is_file()]
    if wrong := [*find_contradictions(facts, findings), *missing]:
        raise AuditError(*wrong)
    return AuditFolder(
        facts, findings, {name: Picture(path, *_size_of(path)) for name, path in paths.items()}
    )


def _parse_findings(text: str) -> Findings:
    return Findings.model_validate(tomllib.loads(text, parse_float=Decimal))


def _parse[Parsed: BaseModel](path: Path, parse: Callable[[str], Parsed]) -> Parsed:
    try:
        return parse(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise AuditError(f"{path}: {error.strerror}") from None
    except ValidationError as error:
        raise AuditError(*(f"{path}: {problem}" for problem in _problems(error))) from None
    except ValueError as error:
        raise AuditError(f"{path}: {error}") from None


def _problems(error: ValidationError) -> Iterator[str]:
    for problem in error.errors(include_input=False):
        place = ".".join(map(str, problem["loc"]))
        yield f"{place}: {problem['msg']}" if place else problem["msg"]


def _size_of(jpeg: Path) -> tuple[int, int]:
    """Width and height, so that a page can keep the place of a picture that is still loading."""
    raw = jpeg.read_bytes()
    if raw[:2] != b"\xff\xd8":
        raise AuditError(f"{jpeg}: this is no JPEG")
    # Segments follow one another, each with its kind and its length. The size is in the frame.
    at = 2
    try:
        while raw[at + 1] not in {0xC0, 0xC1, 0xC2}:
            at += 2 + int.from_bytes(raw[at + 2 : at + 4])
        height, width = struct.unpack_from(">HH", raw, at + 5)
    except (IndexError, struct.error):
        raise AuditError(f"{jpeg}: this JPEG is cut off") from None
    return width, height
