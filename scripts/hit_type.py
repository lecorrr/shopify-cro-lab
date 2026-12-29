"""Writes the contract for a hit down for the pixel, as a type that its type check knows."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from crolab.contracts import Hit

TARGET = Path(__file__).parents[1] / "pixel" / "hit.d.ts"
_NAMES = {"string": "string", "integer": "number", "number": "number", "null": "null"}


def declaration() -> str:
    schema = Hit.model_json_schema()
    lines = [
        f"  {name}{'' if name in schema['required'] else '?'}: {_type(each, schema['$defs'])};"
        for name, each in schema["properties"].items()
    ]
    head = "// Made by scripts/hit_type.py out of src/crolab/contracts.py."
    return "\n".join([head, "export interface Hit {", *lines, "}", ""])


def _type(schema: dict[str, Any], known: dict[str, Any]) -> str:
    if "$ref" in schema:
        values = known[schema["$ref"].rsplit("/", 1)[-1]]["enum"]
        return " | ".join(f"'{value}'" for value in values)
    if "anyOf" in schema:
        return " | ".join(dict.fromkeys(_type(each, known) for each in schema["anyOf"]))
    return _NAMES[schema["type"]]


if __name__ == "__main__":
    TARGET.write_text(declaration(), encoding="utf-8")
