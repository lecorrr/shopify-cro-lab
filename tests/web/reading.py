"""Reads a page as people and browsers do."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser


@dataclass
class Page(HTMLParser):
    """What a reader reads, and what a browser has to load."""

    words: list[str] = field(default_factory=list)
    loads: list[str] = field(default_factory=list)
    inside: list[str] = field(default_factory=list)
    # Of every row of every table the texts of its cells.
    rows: list[list[str]] = field(default_factory=list)
    in_cell: bool = False

    def __post_init__(self) -> None:
        super().__init__()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.inside.append(tag)
        if tag == "tr":
            self.rows.append([])
        if tag in {"th", "td"}:
            self.rows[-1].append("")
            self.in_cell = True
        self.loads += [value or "" for name, value in attrs if name in {"href", "src", "style"}]

    def handle_endtag(self, tag: str) -> None:
        if tag in {"th", "td"}:
            self.in_cell = False

    def handle_data(self, data: str) -> None:
        if self.inside[-1:] == ["style"]:
            self.loads += re.findall(r"url\('(.{0,29})", data)
            self.inside.pop()
        else:
            self.words.append(data)
            if self.in_cell:
                self.rows[-1][-1] = " ".join(f"{self.rows[-1][-1]} {data}".split())

    def rows_of(self, name: str) -> list[list[str]]:
        return [row for row in self.rows if row[0] == name]

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.words).split())


def read(html: str) -> Page:
    page = Page()
    page.feed(html)
    return page
