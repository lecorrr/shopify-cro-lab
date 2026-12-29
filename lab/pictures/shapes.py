"""Pieces of SVG."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from math import cos, pi, sin
from random import Random

WIDTH, HEIGHT = 500, 700
TURN = 2 * pi

type Point = tuple[float, float]


def mix(one: str, other: str, share: float) -> str:
    """A colour between two, both written as #rrggbb."""
    pairs = zip(_channels(one), _channels(other), strict=True)
    return "#" + "".join(f"{round(a + (b - a) * share):02x}" for a, b in pairs)


def _channels(colour: str) -> list[int]:
    return [int(colour[at : at + 2], 16) for at in (1, 3, 5)]


def paper(colour: str) -> str:
    return rect((0, 0), WIDTH, HEIGHT, colour)


def rect(corner: Point, width: float, height: float, fill: str) -> str:
    x, y = corner
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" fill="{fill}"/>'
    )


def disc(centre: Point, radius: float, fill: str) -> str:
    return f'<circle cx="{centre[0]:.1f}" cy="{centre[1]:.1f}" r="{radius:.1f}" fill="{fill}"/>'


def ring(centre: Point, radius: float, stroke: str) -> str:
    x, y = centre
    return (
        f'<circle cx="{x}" cy="{y}" r="{radius}" fill="none" stroke="{stroke}"'
        ' stroke-width="1.3" stroke-opacity=".8"/>'
    )


def area(points: Sequence[Point], fill: str, stroke: str = "none", width: float = 1.4) -> str:
    return f'<path d="{_through(points)}Z" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>'


def line(points: Sequence[Point], stroke: str, width: float, opacity: float = 1) -> str:
    return (
        f'<path d="{_through(points)}" fill="none" stroke="{stroke}" stroke-width="{width:.1f}"'
        f' stroke-opacity="{opacity:.2f}" stroke-linecap="round"/>'
    )


def _through(points: Sequence[Point]) -> str:
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def down_to_the_edge(points: Sequence[Point], fill: str) -> str:
    """Everything below a line, with a little more on each side, so that no gap can show."""
    return area([*points, (WIDTH + 10, HEIGHT + 60), (-10, HEIGHT + 60)], fill)


def around(centre: Point, radius: float, turn: float) -> Point:
    return centre[0] + radius * cos(turn), centre[1] + radius * sin(turn)


def wave(rng: Random, y: float, swell: float) -> list[Point]:
    parts = [
        (rng.uniform(0.6, 1.4) * swell / n, rng.uniform(0.8, 1.3) * often, rng.uniform(0, TURN))
        for n, often in ((1, 1), (2, 2.3))
    ]
    return [
        (x, y + sum(high * sin(TURN * often * x / WIDTH + phase) for high, often, phase in parts))
        for x in range(-10, WIDTH + 11, 5)
    ]


def ridge(rng: Random, y: float, height: float) -> list[Point]:
    """Halves a line again and again and moves every new middle, by less each time."""
    points = [
        (-10.0, y + rng.uniform(-1, 1) * height),
        (WIDTH + 10.0, y + rng.uniform(-1, 1) * height),
    ]
    for _ in range(7):
        halved = [points[0]]
        for (x1, y1), (x2, y2) in pairwise(points):
            halved += [((x1 + x2) / 2, (y1 + y2) / 2 + rng.uniform(-1, 1) * height), (x2, y2)]
        points = halved
        height *= 0.52
    return points
