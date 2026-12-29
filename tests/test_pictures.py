from pathlib import Path

import pytest
from PIL import Image

from lab.pictures.__main__ import WIDTHS, write
from lab.pictures.prints import PRINTS, draw


@pytest.mark.parametrize("handle", PRINTS)
def test_a_print_is_the_same_every_time_it_is_drawn(handle: str) -> None:
    assert draw(handle) == draw(handle)


def test_a_print_is_written_in_three_widths(tmp_path: Path) -> None:
    write("eclipse", tmp_path)
    for width in WIDTHS:
        with Image.open(tmp_path / f"eclipse-{width}.jpg") as picture:
            assert picture.size == (width, width * 7 // 5)
