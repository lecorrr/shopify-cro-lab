"""Puts a page together out of a layout, a template and the sections that the template lists."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from copy import copy
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

from liquid import Template

from lab.shopify.catalogue import BY_HANDLE
from lab.shopify.front.drops import ROUTES, SHOP, Drop, collection_drop, menu_drop, product_drop
from lab.shopify.front.liquid import GROUPS, environment

_SCHEMA = re.compile(r"{%-?\s*schema\s*-?%}(.*?){%-?\s*endschema\s*-?%}", re.DOTALL)


@dataclass(frozen=True, slots=True)
class Page:
    """`objects` is what this kind of page has and others do not: a product, a collection."""

    template: str
    title: str
    objects: Drop = field(default_factory=dict)


class Theme:
    def __init__(self, root: Path) -> None:
        self._root = root
        self.versions = {
            asset.name: hashlib.sha256(asset.read_bytes()).hexdigest()[:12]
            for asset in (root / "assets").iterdir()
        }
        self._env = environment(root, self.versions)
        self._published: Drop = self._json("config/settings_data.json")["current"]
        self._settings = self._checked(self._published)

    def set_otherwise(self, changes: Drop) -> Theme:
        """A copy of it with other settings, which is what a draft of the same theme is."""
        draft = copy(self)
        draft._settings = self._checked(self._published | changes)
        return draft

    def _checked(self, given: Drop) -> Drop:
        groups = self._json("config/settings_schema.json")
        known = [setting for group in groups for setting in group.get("settings", [])]
        return _settings({"name": "The theme", "settings": known}, given, "/")

    def render(self, page: Page, path: str, cart: Drop, header: str) -> str:
        objects = {
            "shop": SHOP,
            "routes": ROUTES,
            "settings": self._settings,
            "cart": cart,
            "request": {"locale": {"iso_code": "en"}, "path": path},
            "page_title": page.title,
            "page_description": None,
            "canonical_url": f"{SHOP['url']}{path}",
            "content_for_header": header,
            **page.objects,
        }

        def sections(file: str) -> str:
            listed = self._json(file)
            return "".join(
                self._section(name, listed["sections"][name], objects) for name in listed["order"]
            )

        groups: Callable[[str], str] = lambda name: sections(f"sections/{name}.json")  # noqa: E731
        main = sections(f"templates/{page.template}.json")
        layout, _ = self._template("layout/theme.liquid")
        return layout.render(objects | {GROUPS: groups, "content_for_layout": main})

    def _section(self, name: str, entry: Drop, objects: Drop) -> str:
        template, schema = self._template(f"sections/{entry['type']}.liquid")
        path = objects["request"]["path"]
        kinds = {block["type"]: block for block in schema.get("blocks", [])}
        section = {
            "id": name,
            "settings": _settings(schema, entry.get("settings", {}), path),
            "blocks": [
                {
                    "id": number,
                    "type": block["type"],
                    "settings": _settings(kinds[block["type"]], block.get("settings", {}), path),
                    "shopify_attributes": "",
                }
                for number in entry.get("block_order", [])
                for block in [entry["blocks"][number]]
            ],
        }
        body = template.render(objects | {"section": section})
        return f'<div id="shopify-section-{name}" class="shopify-section">{body}</div>'

    @cache  # noqa: B019 - a theme lives as long as the program
    def _template(self, file: str) -> tuple[Template, Drop]:
        text = (self._root / file).read_text(encoding="utf-8")
        schema = _SCHEMA.search(text)
        template = self._env.parse(_SCHEMA.sub("", text), name=file)
        return template, json.loads(schema[1]) if schema else {}

    def _json(self, file: str) -> Any:
        return json.loads((self._root / file).read_text(encoding="utf-8"))


def _settings(schema: Drop, given: Drop, path: str) -> Drop:
    known = {setting["id"]: setting for setting in schema.get("settings", [])}
    if unknown := given.keys() - known.keys():
        raise ValueError(f"{schema['name']} has no setting {', '.join(sorted(unknown))}")
    for name, value in given.items():
        choices = [option["value"] for option in known[name].get("options", [])]
        if choices and value not in choices:
            raise ValueError(f"{name} is {' or '.join(choices)}, and not {value}")
    return {
        name: _resolved(setting["type"], given.get(name, setting.get("default")), path)
        for name, setting in known.items()
    }


def _resolved(kind: str, value: Any, path: str) -> Any:
    """A setting holds the handle of a thing, and the theme gets the thing."""
    if value is None:
        return None
    match kind:
        case "product":
            return product_drop(BY_HANDLE[value])
        case "collection":
            return collection_drop(value)
        case "link_list":
            return menu_drop(value, path)
        case "url":
            return value.replace("shopify://", "/")
        case _:
            return value
