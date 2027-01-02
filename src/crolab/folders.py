"""Reads what somebody has written into a folder, and the pictures beside it.

A folder is read once, and as a whole. Whoever reads the page that is made of it cannot know that
something is missing.
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ValidationError


class FolderError(Exception):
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


def parse_file[Parsed: BaseModel](path: Path, parse: Callable[[str], Parsed]) -> Parsed:
    try:
        return parse(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise FolderError(f"{path}: {error.strerror}") from None
    except ValidationError as error:
        raise FolderError(*(f"{path}: {problem}" for problem in _problems(error))) from None
    except ValueError as error:
        raise FolderError(f"{path}: {error}") from None


def find_missing(pictures: Iterable[Path]) -> list[str]:
    return [f"{path}: there is no such picture" for path in pictures if not path.is_file()]


def read_picture(jpeg: Path) -> Picture:
    """With its size, so that a page can keep the place of a picture that is still loading."""
    raw = jpeg.read_bytes()
    if raw[:2] != b"\xff\xd8":
        raise FolderError(f"{jpeg}: this is no JPEG")
    # Segments follow one another, each with its kind and its length. The size is in the frame.
    at = 2
    try:
        while raw[at + 1] not in {0xC0, 0xC1, 0xC2}:
            at += 2 + int.from_bytes(raw[at + 2 : at + 4])
        height, width = struct.unpack_from(">HH", raw, at + 5)
        # The mark of its end, which stands nowhere else from here on.
        raw.index(b"\xff\xd9", at)
    except (IndexError, ValueError, struct.error):
        raise FolderError(f"{jpeg}: this JPEG is cut off") from None
    return Picture(jpeg, width, height)


def _problems(error: ValidationError) -> Iterator[str]:
    for problem in error.errors(include_input=False):
        place = ".".join(map(str, problem["loc"]))
        yield f"{place}: {problem['msg']}" if place else problem["msg"]
