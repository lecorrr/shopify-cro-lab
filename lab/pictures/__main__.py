"""Writes every print as a JPEG in three widths: `python -m lab.pictures <directory>`.

The largest is what a photographer would deliver, grain included, and weighs about two megabytes.
"""

from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
from pathlib import Path

import numpy as np
import resvg_py
from PIL import Image

from lab.pictures.prints import PRINTS, draw

ORIGINAL = 3000
WIDTHS = (600, 1200, ORIGINAL)


def write(handle: str, directory: Path) -> None:
    for width in WIDTHS:
        png = resvg_py.svg_to_bytes(svg_string=draw(handle), width=width, skip_system_fonts=True)
        plain = np.asarray(Image.open(BytesIO(bytes(png))).convert("RGB"), dtype=np.int16)
        coarse = 5 if width == ORIGINAL else 3
        grain = np.random.default_rng(1).normal(0, coarse, plain.shape[:2]).astype(np.int16)
        printed = np.clip(plain + grain[..., None], 0, 255).astype(np.uint8)
        Image.fromarray(printed).save(directory / f"{handle}-{width}.jpg", quality=84)


def main() -> None:
    directory = Path(sys.argv[1])
    directory.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor() as workers:
        list(workers.map(write, PRINTS, [directory] * len(PRINTS)))


if __name__ == "__main__":
    main()
