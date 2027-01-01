"""Who comes to Hangwell, from where, and what keeps them from buying.

None of these numbers was measured. They are chosen so that the shop looks like a real one of its
size: about two orders from a hundred visits, and seven of ten carts left behind. What the shop
loses to its own mistakes stands apart from what every shop loses, so that mending one of them
changes one number here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import IntEnum, StrEnum

# People came before the pixel did.
FIRST_DAY = date(2026, 6, 15)
PIXEL_SINCE = datetime(2026, 6, 28, tzinfo=UTC)
# The client has the baseline of the shop since then. The first A/B test begins a week later.
REPORTED = datetime(2026, 8, 25, tzinfo=UTC)
# The last test has been over for a day, and Black Friday is in three.
TODAY = datetime(2026, 11, 24, tzinfo=UTC)

# First visits. Every tenth person comes a second time.
VISITS_A_DAY = 2050
# Monday to Sunday.
BY_WEEKDAY = (1.05, 1.00, 0.98, 0.97, 0.92, 0.97, 1.11)
# By the clock on the wall, from midnight on.
BY_HOUR = (
    *(0.60, 0.35, 0.20, 0.15, 0.15, 0.30, 0.80, 1.80, 2.80, 3.60, 4.20, 4.50),
    *(4.80, 4.90, 4.70, 4.60, 4.80, 5.20, 6.00, 7.20, 8.40, 8.60, 6.40, 3.20),
)
CLOCKS_GO_BACK = datetime(2026, 10, 25, 1, tzinfo=UTC)


class Reached(IntEnum):
    """The steps to an order. The desk has the same, written a second time on purpose."""

    SHOP = 1
    PRODUCT = 2
    CART = 3
    CHECKOUT = 4
    ADDRESS = 5
    DELIVERY = 6
    PAYMENT = 7
    ORDER = 8


@dataclass(frozen=True, slots=True)
class Tags:
    """What the address of the first page and the browser say about the way there."""

    referrer: str | None = None
    source: str | None = None
    medium: str | None = None
    campaign: str | None = None


@dataclass(frozen=True, slots=True)
class Source:
    channel: str
    share: float
    phones: float
    # Against the average visitor: how often they look at a print, and how often they want it.
    curiosity: float
    desire: float
    tags: tuple[Tags, ...]


SOURCES = (
    Source(
        *("Paid social", 0.34, 0.88, 0.90, 0.70),
        (
            Tags("l.instagram.com", "instagram", "paid_social", "summer-walls"),
            Tags("lm.facebook.com", "facebook", "paid_social", "summer-walls"),
        ),
    ),
    Source(
        *("Organic search", 0.22, 0.61, 1.02, 1.10),
        (
            Tags("www.google.com"),
            Tags("www.google.nl"),
            Tags("www.google.de"),
            Tags("www.bing.com"),
        ),
    ),
    Source(
        *("Paid search", 0.14, 0.58, 1.08, 1.35),
        (
            Tags("www.google.com", "google", "cpc", "hangwell"),
            Tags("www.google.com", "google", "cpc", "art-prints"),
        ),
    ),
    Source(*("Direct", 0.17, 0.60, 1.00, 1.20), (Tags(),)),
    Source(
        *("Email", 0.06, 0.66, 1.15, 1.50),
        (Tags(source="newsletter", medium="email", campaign="new-print"),),
    ),
    Source(
        *("Organic social", 0.05, 0.86, 0.90, 0.70),
        (Tags("www.pinterest.com"), Tags("www.instagram.com")),
    ),
    Source(*("Referral", 0.02, 0.55, 1.00, 1.00), (Tags("roomstories.example"),)),
)
# Whoever comes back mostly types the name, or follows a letter or a link they have kept.
SOURCES_OF_RETURNS = {"Direct": 0.5, "Organic search": 0.2, "Email": 0.18, "Paid search": 0.12}

# Win a print: one week on Instagram that brings many people who only look.
CAMPAIGN_DAYS = (date(2026, 8, 3), date(2026, 8, 9))
CAMPAIGN_TIMES = 3.2
CAMPAIGN = Tags("l.instagram.com", "instagram", "paid_social", "win-a-print")


@dataclass(frozen=True, slots=True)
class Country:
    share: float
    agree_to_tracking: float
    # Of those who would pay, how many have no credit card, or do not want to use it.
    miss_their_way_to_pay: float


COUNTRIES = {
    "NL": Country(0.38, 0.72, 0.14),  # iDEAL
    "DE": Country(0.31, 0.62, 0.04),  # PayPal, and paying after delivery
    "BE": Country(0.12, 0.74, 0.10),  # Bancontact
    "FR": Country(0.11, 0.66, 0.02),
    "AT": Country(0.05, 0.64, 0.03),
    "IE": Country(0.03, 0.78, 0.01),
}

# How many go on to each step after the first, in a shop without mistakes of its own.
GO_ON = {
    "phone": (0.550, 0.136, 0.66, 0.74, 0.920, 0.930, 0.930),
    "tablet": (0.560, 0.142, 0.69, 0.77, 0.925, 0.940, 0.940),
    "computer": (0.580, 0.153, 0.72, 0.79, 0.930, 0.945, 0.945),
}
BLOCK_ADS = {"phone": 0.04, "tablet": 0.05, "computer": 0.14}
TABLETS = 0.03


class Mistake(StrEnum):
    """What this shop does wrong. Eight things, and some of them matter more than others."""

    HEAVY_PICTURES = "every picture is sent 3,000 pixels wide"
    BUTTON_BELOW_TEXT = "on a phone the button comes after the text"
    SIZES_WITHOUT_SCALE = "nothing shows how large a size is on a wall"
    SOLD_OUT_FIRST = "a size is chosen already, though sold out"
    ACCOUNT_REQUIRED = "nobody can check out without an account"
    DISCOUNT_BOX = "the cart asks for a discount code"
    LATE_DELIVERY_COST = "what delivery costs is told after the address"
    CARDS_ONLY = "there is only a credit card to pay with"


EVERY_MISTAKE = frozenset(Mistake)

COME_BACK_AFTER = {Reached.SHOP: 0.04, Reached.PRODUCT: 0.15, Reached.ORDER: 0.08}
COME_BACK_WITH_A_CART = 0.34

# Of those who want a smaller size, so many keep the largest if it is chosen already.
KEEP_THE_LARGEST = 0.25
# Whoever comes back during a test without the cookie gets one of its versions as if they were new.
LOSE_THE_COOKIE = 0.06

# What a neat model leaves out, and a real shop has every day.
LEAVE_THE_PHONE_FOR_A_WHILE = 0.015
CLOSE_BEFORE_THE_LAST_PAGE = 0.025
LOOK_INTO_AN_EMPTY_CART = 0.02
CANCEL_THE_ORDER = 0.02
SENT_TWICE = 0.01
