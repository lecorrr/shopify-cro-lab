"""What becomes of a basket where the largest size is chosen already."""

from collections import Counter
from random import Random

import pytest

from lab.shopify.catalogue import BY_HANDLE
from lab.shopify.store import Line
from lab.shoppers.baskets import Basket, keep_what_is_chosen, what_is_kept


def test_everything_that_can_happen_happens_as_often_as_it_is_likely() -> None:
    small, large = BY_HANDLE["low-tide"].variants[0], BY_HANDLE["eclipse"].variants[-1]
    wanted = Basket((Line(small.id, 2), Line(large.id, 1)))
    random = Random(7)
    played = Counter(keep_what_is_chosen(random, wanted) for _ in range(4_000))
    likely: Counter[Basket] = Counter()
    for chance, basket in what_is_kept(wanted):
        likely[basket] += chance  # type: ignore[assignment]
    assert sum(likely.values()) == pytest.approx(1)
    # Whoever wants the largest one anyway takes the same, whether they keep it or not.
    assert set(played) == set(likely)
    assert len(likely) == 2
    for basket, chance in likely.items():
        assert played[basket] / 4_000 == pytest.approx(chance, abs=0.025)
        assert [line.quantity for line in basket.lines] == [2, 1]
        assert basket.variants[0].frame == small.frame
