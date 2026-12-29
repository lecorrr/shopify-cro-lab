"""The twelve prints. A fixed seed makes every one the same each time."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from math import cos, sin
from random import Random

from lab.pictures.shapes import (
    HEIGHT,
    TURN,
    WIDTH,
    Point,
    area,
    around,
    disc,
    down_to_the_edge,
    line,
    mix,
    paper,
    rect,
    ridge,
    ring,
    wave,
)


def sea(
    seed: int, colours: Sequence[str], waves: int, horizon: float, sun: tuple[Point, float]
) -> str:
    sky, light, near, far, foam = colours
    rng = Random(seed)
    parts = [paper(sky), disc(*sun, light)]
    for number in range(waves):
        share = number / (waves - 1)
        crest = wave(rng, horizon + (HEIGHT - horizon) * share**1.45, 3 + 17 * share)
        parts.append(down_to_the_edge(crest, mix(far, near, share)))
        parts.append(line(crest, foam, 0.8 + 2.2 * share, 0.35 + 0.4 * share))
    return "".join(parts)


def hills(seed: int, colours: Sequence[str], ridges: int, moon: tuple[Point, float]) -> str:
    sky, glow, far, near, light = colours
    rng = Random(seed)
    parts = [
        '<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">',
        f'<stop offset="0" stop-color="{sky}"/><stop offset=".62" stop-color="{glow}"/>',
        "</linearGradient></defs>",
        paper("url(#sky)"),
        disc(*moon, light),
    ]
    for number in range(ridges):
        share = number / (ridges - 1)
        crest = ridge(rng, 285 + 330 * share**0.9, 62 - 18 * share)
        parts.append(down_to_the_edge(crest, mix(far, near, share)))
    return "".join(parts)


def contour(seed: int, colours: Sequence[str], centre: Point) -> str:
    ground, low, high, ink = colours
    rng = Random(seed)
    bumps = [(rng.uniform(0.05, 0.16) / n**0.6, n, rng.uniform(0, TURN)) for n in range(2, 7)]
    towards = rng.uniform(0, TURN)
    parts = [paper(ground)]
    for number in range(17):
        share = number / 16
        x, y = around(centre, 95 * share, towards)
        size = 520 * (1 - share) ** 1.12 + 9
        height_line = []
        for turn in (TURN * n / 180 for n in range(180)):
            bump = 1 + sum(high * cos(n * turn + phase + share) for high, n, phase in bumps)
            height_line.append((x + 0.82 * size * bump * cos(turn), y + size * bump * sin(turn)))
        parts.append(area(height_line, mix(low, high, share), ink))
    return "".join(parts)


def arches(colours: Sequence[str]) -> str:
    ground, red, blue, yellow, ink = colours
    large = [
        _arch((60 + 24 * n, 180 + 24 * n), 250 - 48 * n, fill)
        for n, fill in enumerate((red, ground, red, ground, ink))
    ]
    small = [
        _arch((250 + 20 * n, 360 + 20 * n), 200 - 40 * n, fill)
        for n, fill in enumerate((blue, ground, blue, yellow))
    ]
    street = rect((40, 640), 420, 9, ink)
    return "".join([paper(ground), disc((362, 168), 82, yellow), *large, *small, street])


def _arch(corner: Point, width: float, fill: str) -> str:
    (x, y), half = corner, width / 2
    return f'<path d="M{x} 640V{y + half}a{half} {half} 0 0 1 {width} 0V640Z" fill="{fill}"/>'


def tiles(colours: Sequence[str]) -> str:
    ground, green, yellow, red, ink = colours
    side = 140
    plan = [
        [("quarter", green, yellow, 0), ("lamp", red, ground, 0), ("quarter", yellow, green, 1)],
        [("stripes", ground, ink, 0), ("quarter", green, ink, 2), ("halves", ground, red, 0)],
        [("halves", yellow, green, 2), ("stripes", red, ground, 1), ("quarter", ink, yellow, 3)],
        [("quarter", red, ink, 1), ("lamp", ground, green, 0), ("quarter", yellow, red, 0)],
    ]
    shapes = {
        "quarter": f"M0 0h{side}a{side} {side} 0 0 1-{side} {side}Z",
        "halves": "".join(f"M0 {y}h{side}a{side / 2} {side / 2} 0 0 1-{side} 0Z" for y in (0, 70)),
        "lamp": "M20 70a50 50 0 0 1 100 0a50 50 0 0 1-100 0Z",
        "stripes": "".join(f"M0 {20 * n}h{side}v10h-{side}Z" for n in range(7)),
    }
    parts = [paper(ground)]
    for row, tiles_of_row in enumerate(plan):
        for column, (shape, under, over, quarters) in enumerate(tiles_of_row):
            place = f"translate({40 + column * side} {70 + row * side})"
            turned = f"{place} rotate({quarters * 90} {side / 2} {side / 2})"
            parts.append(
                f'<path d="M0 0h{side}v{side}h-{side}Z" fill="{under}" transform="{place}"/>'
            )
            parts.append(f'<path d="{shapes[shape]}" fill="{over}" transform="{turned}"/>')
    return "".join(parts)


def orbit(seed: int, colours: Sequence[str]) -> str:
    night, light, yellow, red, blue, white = colours
    rng = Random(seed)
    sun = (250.0, 372.0)
    stars = [
        disc((rng.uniform(10, 490), rng.uniform(10, 690)), rng.choice((0.8, 0.8, 1.4)), light)
        for _ in range(70)
    ]
    rings = [ring(sun, radius, light) for radius in (74, 112, 150, 196, 250, 312, 380)]
    bodies = [
        (112, 0.5, 9, red),
        (150, 3.7, 17, blue),
        (196, 5.35, 12, white),
        (250, 4.35, 34, red),
        (312, 2.2, 15, blue),
        (380, 5.2, 22, yellow),
    ]
    planets = [disc(around(sun, far, turn), size, fill) for far, turn, size, fill in bodies]
    return "".join([paper(night), *stars, *rings, disc(sun, 40, yellow), *planets])


def eclipse(colours: Sequence[str]) -> str:
    ground, sun, dark, ray = colours
    centre = (250.0, 318.0)
    rays = []
    for number in range(72):
        turn = TURN * number / 72
        reach = 268 + 34 * (number % 2) + 26 * (number % 6 == 0)
        rays.append(line([around(centre, 176, turn), around(centre, reach, turn)], ray, 2.6))
    sea_at_the_bottom = [rect((0, 628), WIDTH, 72, dark), disc((250, 628), 34, sun)]
    return "".join(
        [
            paper(ground),
            *rays,
            disc(centre, 158, sun),
            disc((276, 336), 146, dark),
            *sea_at_the_bottom,
        ]
    )


def stem(seed: int, colours: Sequence[str]) -> str:
    ground, table, clay, vein, *greens = colours
    rng = Random(seed)

    def along(share: float) -> Point:
        return 250 + 46 * sin(share * 2.1), 505 - 410 * share

    parts = [paper(ground), rect((0, 560), WIDTH, 140, table)]
    parts.append(line([along(n / 40) for n in range(41)], greens[0], 4.5))
    for number in range(11):
        share = 0.2 + 0.78 * number / 10
        lean = 28 + 26 * share
        length = 158 * (1 - 0.55 * share) * rng.uniform(0.88, 1.08)
        turn = -lean if number % 2 else 180 + lean
        parts.append(_leaf(along(share), turn, length, (greens[number % 3], vein)))
    parts.append(_leaf(along(1), -84, 78, (greens[1], vein)))
    pot = "M205 492h90c-2 26 26 44 26 92 0 40-30 62-71 62s-71-22-71-62c0-48 28-66 26-92Z"
    parts.append(f'<path d="{pot}" fill="{clay}"/>')
    parts.append(f'<ellipse cx="250" cy="492" rx="45" ry="8" fill="{mix(clay, "#000000", 0.35)}"/>')
    return "".join(parts)


def _leaf(at: Point, turn: float, length: float, colours: tuple[str, str]) -> str:
    quarter, wide = length / 4, length * 0.27
    outline = (
        f"M0 0C{quarter:.1f} {-wide:.1f} {3 * quarter:.1f} {-0.9 * wide:.1f} {length:.1f} 0"
        f"C{3 * quarter:.1f} {0.75 * wide:.1f} {quarter:.1f} {0.7 * wide:.1f} 0 0Z"
    )
    return (
        f'<g transform="translate({at[0]:.1f} {at[1]:.1f}) rotate({turn:.1f})">'
        f'<path d="{outline}" fill="{colours[0]}"/>'
        f"{line([(4, 0), (length * 0.86, 0)], colours[1], 1.3)}</g>"
    )


def grass(seed: int, colours: Sequence[str]) -> str:
    ground, sun, far, near = colours
    rng = Random(seed)
    parts = [paper(ground), disc((168, 214), 92, sun)]
    for number in range(120):
        depth = number / 119
        foot = rng.uniform(-30, 530)
        tall = rng.uniform(210, 470) * (0.72 + 0.4 * depth)
        lean = rng.gauss(34, 42)
        fill = mix(far, near, min(1, max(0, depth + rng.uniform(-0.18, 0.18))))
        wide = 3.2 + 3.4 * depth
        parts.append(
            f'<path d="M{foot - wide:.1f} 710Q{foot + lean * 0.12:.1f} {710 - tall * 0.55:.1f}'
            f" {foot + lean:.1f} {710 - tall:.1f}Q{foot + lean * 0.2 + wide:.1f}"
            f' {710 - tall * 0.5:.1f} {foot + wide:.1f} 710Z" fill="{fill}"/>'
        )
        if number % 5 == 0:
            parts += [_seed((foot, lean, tall), n, fill) for n in range(7)]
    return "".join(parts)


def _seed(blade: tuple[float, float, float], number: int, fill: str) -> str:
    foot, lean, tall = blade
    share, side = 1 - number * 0.042, 1 if number % 2 else -1
    x, y = foot + lean * share**1.8, 710 - tall * share
    return (
        f'<ellipse cx="{x + 3.4 * side:.1f}" cy="{y:.1f}" rx="2.7" ry="7.4" fill="{fill}"'
        f' transform="rotate({28 * side} {x:.1f} {y:.1f})"/>'
    )


PRINTS: dict[str, Callable[[], str]] = {
    "low-tide": lambda: sea(
        3, ("#f3e3cb", "#ea6a47", "#143d4c", "#9cc3bd", "#fdf6e8"), 13, 250, ((330, 170), 74)
    ),
    "spring-tide": lambda: sea(
        11, ("#e9b44c", "#fbf3df", "#12203f", "#3f6c9b", "#f8ead0"), 11, 300, ((158, 196), 58)
    ),
    "ridge-line": lambda: hills(
        8, ("#f4d9b8", "#ef9d6c", "#d9775a", "#3a1f3d", "#fff1d6"), 7, ((352, 214), 48)
    ),
    "far-side": lambda: hills(
        21, ("#0f2a38", "#4f8a8b", "#6fa79b", "#0b1d23", "#f3efe0"), 6, ((136, 156), 42)
    ),
    "contour-four": lambda: contour(4, ("#efe6d2", "#dfe3c8", "#2f5d4a", "#23382f"), (270, 330)),
    "contour-nine": lambda: contour(9, ("#f7d9c9", "#f3bfa9", "#8a2f3b", "#5a1c2b"), (230, 370)),
    "two-arches": lambda: arches(("#f5efe3", "#d9512c", "#2b5d8a", "#f0b429", "#1f2a37")),
    "corner-shop": lambda: tiles(("#f4eddf", "#1f4e4a", "#e8a33d", "#e4694a", "#22252b")),
    "slow-orbit": lambda: orbit(
        5, ("#1b1f3b", "#e9e3d0", "#f2b134", "#ed553b", "#7fb7be", "#f4f1e8")
    ),
    "eclipse": lambda: eclipse(("#f3ead7", "#f0a51e", "#22212b", "#e0572f")),
    "single-stem": lambda: stem(
        7, ("#f1e9da", "#e2c9a6", "#c65d3b", "#e6e2c8", "#2f5b45", "#4c7a57", "#79995f")
    ),
    "long-grass": lambda: grass(13, ("#f2dfc4", "#e9713f", "#b9a24f", "#29402b")),
}


def draw(handle: str) -> str:
    shapes = PRINTS[handle]()
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}">{shapes}</svg>'
