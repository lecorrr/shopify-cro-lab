"""What a shop should do, and who says so. Whether it does is looked up in the facts."""

from __future__ import annotations

from dataclasses import dataclass

from crolab.core import checks
from crolab.core.countries import CARD, HABITS, country_name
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
_TWO_SCREENS = f"People spend 74% of their time on the first two screens. {_ON_COMPUTERS}"
# Of the people who had left a cart, and of the others among them. By Baymard's survey, see below.
ONLY_LOOKED_AROUND = 0.42
LEFT_FOR_AN_ACCOUNT = 0.18
_LEFT_A_CART = "Of the people who left a cart for more than having only looked around,"
_USUAL_WAYS = " ".join(
    f"{country_name(country)}: {'cards' if habit.way == CARD else habit.way}, {habit.how_many}."
    for country, habit in HABITS.items()
)

_NNG = Source("NN/g, 2018", "https://www.nngroup.com/articles/scrolling-and-attention/")
_CARTS = Source("Baymard, 2026", "https://baymard.com/blog/cart-abandonment-rate")
_CONSUMER_RIGHTS = "https://eur-lex.europa.eu/eli/dir/2011/83/2026-09-27"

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
    Rule(
        key="price-in-sight",
        step=Step.CART,
        demands="The price is on the first screen of a product",
        because=_FIRST_SCREEN,
        sources=(_NNG,),
        check=checks.price_is_in_sight,
    ),
    Rule(
        key="button-in-sight",
        step=Step.CART,
        demands="The button to buy is on the first two screens of a product",
        because=_TWO_SCREENS,
        sources=(_NNG,),
        check=checks.button_is_in_sight,
    ),
    Rule(
        key="opens-in-stock",
        step=Step.CART,
        demands="A product opens on a variant that can be bought",
        because=(
            "Shopify has a value for themes that finds one, `selected_or_first_available_variant`."
        ),
        sources=(Source("Shopify", "https://shopify.dev/docs/api/liquid/objects/product"),),
        check=checks.opens_in_stock,
    ),
    Rule(
        key="shown-to-scale",
        step=Step.CART,
        demands="The pictures show a product by itself, and how large it is",
        because=(
            "42% of people judge the size by the pictures, and 37% of all shops have no picture "
            "for that."
        ),
        sources=(Source("Baymard, 2026", "https://baymard.com/blog/in-scale-product-images"),),
        check=checks.shown_to_scale,
    ),
    Rule(
        key="checkout-in-sight",
        step=Step.CHECKOUT,
        demands="The button to the checkout is on the first two screens of the cart",
        because=_TWO_SCREENS,
        sources=(_NNG,),
        check=checks.checkout_is_in_sight,
    ),
    Rule(
        key="no-code-asked-for",
        step=Step.CHECKOUT,
        demands="The cart does not ask everybody for a discount code",
        because=(
            "Some who have none leave to look for one. Behind a link the field is still found by "
            "those who have."
        ),
        sources=(Source("Baymard", "https://baymard.com/blog/checkout-flow-average-form-fields"),),
        check=checks.asks_for_no_code,
    ),
    Rule(
        key="no-account-needed",
        step=Step.CHECKOUT,
        demands="Nobody needs an account to buy",
        because=(
            f"{_LEFT_A_CART} {LEFT_FOR_AN_ACCOUNT:.0%} had done so because the shop wanted an "
            "account."
        ),
        sources=(_CARTS,),
        check=checks.needs_no_account,
    ),
    Rule(
        key="delivery-told-early",
        step=Step.DELIVERY,
        demands="What the delivery costs is told before the checkout",
        because="64% of people looked for it on the page of a product already.",
        sources=(
            Source("Baymard", "https://baymard.com/blog/show-shipping-costs-on-product-pages"),
        ),
        check=checks.delivery_is_told_early,
    ),
    Rule(
        key="usual-ways-to-pay",
        step=Step.PAYMENT,
        demands="People can pay the way that is used most in their country",
        because=f"{_LEFT_A_CART} 9% had missed a way to pay. {_USUAL_WAYS}",
        sources=(_CARTS, *(Source(habit.source, habit.url) for habit in HABITS.values())),
        check=checks.everybody_can_pay,
    ),
    Rule(
        key="total-told",
        step=Step.ORDER,
        demands="What it costs altogether is told before anybody pays",
        because="European law asks for it.",
        sources=(Source("Directive 2011/83/EU, Article 8(2)", _CONSUMER_RIGHTS),),
        check=checks.total_is_told,
    ),
    Rule(
        key="no-as-easy-as-yes",
        step=Step.VISIT,
        demands="Saying no to cookies is as easy as saying yes",
        because=(
            "Most data protection authorities in Europe see a breach of the law where the first "
            "question has a button to agree and none to refuse."
        ),
        sources=(
            Source(
                "EDPB, 2023",
                "https://www.edpb.europa.eu/system/files/2023-01/edpb_20230118_report_cookie_banner_taskforce_en.pdf",
            ),
        ),
        check=checks.no_is_easy,
    ),
    Rule(
        key="nobody-kept-out",
        step=Step.VISIT,
        demands="A machine finds nothing that keeps people with a disability out",
        because=(
            "Since June 2025 European law asks it of all shops but the smallest. axe-core knows "
            "what a machine can find of WCAG 2.2, level AA."
        ),
        sources=(
            Source("WCAG 2.2", "https://www.w3.org/TR/WCAG22/"),
            Source(
                "CCPC",
                "https://www.ccpc.ie/business/european-accessibility-act-becomes-law-in-ireland-on-28-june-2025/",
            ),
        ),
        check=checks.nobody_is_kept_out,
    ),
    Rule(
        key="says-who-runs-it",
        step=Step.VISIT,
        demands="Contact, privacy, terms, returns and withdrawing are one click away",
        because=(
            "European law wants a shop to say who runs it and how to reach them, on what terms it "
            "sells, and what it does with data. Since June 2026 it also wants a button by which "
            "people withdraw from a purchase."
        ),
        sources=(
            Source("Directive 2011/83/EU, Articles 6 and 11a", _CONSUMER_RIGHTS),
            Source("GDPR, Article 13", "https://eur-lex.europa.eu/eli/reg/2016/679/oj"),
            Source(
                "Shopify",
                "https://help.shopify.com/en/manual/compliance/legal/eu-right-of-withdrawal",
            ),
        ),
        check=checks.says_who_runs_it,
    ),
)
BY_KEY = {rule.key: rule for rule in RULES}
