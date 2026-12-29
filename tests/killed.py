"""Stops a run half-way, as a power cut would."""

from __future__ import annotations

from collections.abc import Iterator


class Killed(BaseException):
    """Not an Exception, so that no handler takes it for a failed call."""


def killed_after[Item](items: Iterator[Item], count: int) -> Iterator[Item]:
    for number, item in enumerate(items, start=1):
        yield item
        if number == count:
            raise Killed
