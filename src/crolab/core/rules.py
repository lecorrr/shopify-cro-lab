"""What a shop should do, and who says so. Whether it does is looked up in the facts."""

from __future__ import annotations

from dataclasses import dataclass

from crolab.core import checks
from crolab.core.funnel import Step


@dataclass(frozen=True, slots=True)
class Source:
    name: str
    url: str


@dataclass(frozen=True, slots=True)
class Rule:
    key: str
    # The first that fewer visits reach if it is broken. The visit itself stands for all of them.
    step: Step
    demands: str
    because: str
    sources: tuple[Source, ...]
    check: checks.Check


_ON_COMPUTERS = "That was counted on computers, and we know of no such count for phones."
_FIRST_SCREEN = f"People spend 57% of their time on a page without scrolling. {_ON_COMPUTERS}"

_NNG = Source("NN/g, 2018", "https://www.nngroup.com/articles/scrolling-and-attention/")

RULES = (
    Rule(
        key="way-to-products",
        step=Step.PRODUCT,
        demands="The way to the products is on the first screen of the shop",
        because=_FIRST_SCREEN,
        sources=(_NNG,),
        check=checks.way_is_in_sight,
    ),
    Rule(
        key="in-time",
        step=Step.PRODUCT,
        demands="On slow 4G the largest thing on the screen is there within 2.5 seconds",
        because=(
            "Google wants no more than 2.5 seconds for three of four visits. Slow 4G stands for "
            "the slowest quarter of all connections by 4G."
        ),
        sources=(
            Source("web.dev", "https://web.dev/articles/lcp"),
            Source(
                "Lighthouse",
                "https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md",
            ),
        ),
        check=checks.comes_in_time,
    ),
    Rule(
        key="fitting-pictures",
        step=Step.PRODUCT,
        demands="No picture is sent more than twice as wide as the screen shows it",
        because=(
            "Shopify asks a theme to offer every picture in several widths. Otherwise a phone "
            "loads what was made for a computer."
        ),
        sources=(
            Source(
                "Shopify",
                "https://shopify.dev/docs/storefronts/themes/best-practices/performance/use-responsive-images",
            ),
        ),
        check=checks.pictures_fit,
    ),
    Rule(
        key="nothing-moves",
        step=Step.PRODUCT,
        demands="Nothing moves while a page loads",
        because=(
            "Where something moves, people press what they did not mean to. Google has a measure "
            "for it, and wants no more than 0.1."
        ),
        sources=(Source("web.dev", "https://web.dev/articles/vitals"),),
        check=checks.nothing_moves,
    ),
    Rule(
        key="nothing-opens",
        step=Step.PRODUCT,
        demands="On a phone nothing opens by itself over the page",
        because="Google advises against windows that cover what people came for.",
        sources=(
            Source(
                "Google",
                "https://developers.google.com/search/docs/appearance/avoid-intrusive-interstitials",
            ),
        ),
        check=checks.nothing_opens,
    ),
    Rule(
        key="complete-cards",
        step=Step.PRODUCT,
        demands="Every product in a list has a picture, a name and a price",
        because="People pass over a product that lacks one of them.",
        sources=(Source("Baymard", "https://baymard.com/blog/product-listing-information"),),
        check=checks.cards_are_complete,
    ),
)
BY_KEY = {rule.key: rule for rule in RULES}
