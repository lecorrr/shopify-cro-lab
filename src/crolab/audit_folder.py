"""The folder of an audit: what the walk has seen, what somebody has written about it, pictures."""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from crolab.core.audit import find_contradictions
from crolab.facts import Facts
from crolab.findings import Findings
from crolab.folders import FolderError, Picture, find_missing, parse_file, read_picture

FACTS, FINDINGS, PICTURES = "facts.json", "findings.toml", "pictures"


@dataclass(frozen=True, slots=True)
class AuditFolder:
    facts: Facts
    findings: Findings
    pictures: Mapping[str, Picture]


def read_audit(folder: Path) -> AuditFolder:
    facts = parse_file(folder / FACTS, Facts.model_validate_json)
    findings = parse_file(folder / FINDINGS, _parse_findings)
    names = dict.fromkeys(
        photograph.name for finding in findings.findings for photograph in finding.photographs
    )
    paths = {name: folder / PICTURES / f"{name}.jpg" for name in names}
    if wrong := [*find_contradictions(facts, findings), *find_missing(paths.values())]:
        raise FolderError(*wrong)
    return AuditFolder(facts, findings, {name: read_picture(path) for name, path in paths.items()})


def _parse_findings(text: str) -> Findings:
    return Findings.model_validate(tomllib.loads(text, parse_float=Decimal))
