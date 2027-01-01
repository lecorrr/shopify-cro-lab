"""How the pages write numbers, days and names."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal
from math import floor, log10

from markupsafe import Markup

from crolab.contracts import Device
from crolab.core.audit import Group
from crolab.core.countries import country_name
from crolab.core.funnel import Step
from crolab.core.outcomes import Outcome
from crolab.core.periods import Period
from crolab.core.rates import Rate
from crolab.findings import How
from crolab.plans import Measure

NOTHING = "n/a"

GOT_THIS_FAR = {
    Step.VISIT: "Came to the shop",
    Step.PRODUCT: "Looked at a product",
    Step.CART: "Had something in the cart",
    Step.CHECKOUT: "Were in the checkout",
    Step.DETAILS: "Gave an address",
    Step.DELIVERY: "Chose the delivery",
    Step.PAYMENT: "Tried to pay",
    Step.ORDER: "Ordered",
}
DOING = {
    Step.PRODUCT: "getting to a product",
    Step.CART: "putting a product into the cart",
    Step.CHECKOUT: "going to the checkout",
    Step.DETAILS: "giving an address",
    Step.DELIVERY: "choosing the delivery",
    Step.PAYMENT: "starting to pay",
    Step.ORDER: "getting the payment through",
}
TO_DO = {
    How.DO: "Mend it",
    How.TEST: "Test it",
    How.ASK: "Ask first",
    How.MUST: "Do it anyway",
}
OUTCOMES = {
    Outcome.WON: "Won",
    Outcome.LOST: "Lost",
    Outcome.UNDECIDED: "Undecided",
    Outcome.VOID: "Invalid",
    Outcome.RUNNING: "Running",
    Outcome.PLANNED: "Planned",
}
MEASURES = {Measure.CART: "Carts", Measure.ORDER: "Orders", Measure.REVENUE: "Revenue"}
WHO = {
    None: "Everybody",
    Device.PHONE: "Phones",
    Device.TABLET: "Tablets",
    Device.COMPUTER: "Computers",
}
# The counted ones need no name, because they are what everybody looks for.
GROUPS = {
    Group.REQUIRED: "The law asks for it, whatever it brings",
    Group.UNCOUNTED: "Nobody can say yet what it would bring",
}


def group(name: Device | str) -> str:
    return "Phones" if name is Device.PHONE else country_name(name)


def number(value: int) -> str:
    return f"{value:,}"


def percent(value: float | Rate | None, digits: int = 1) -> str:
    share = value.value if isinstance(value, Rate) else value
    return NOTHING if share is None else f"{share:.{digits}%}"


def likely(rate: Rate, digits: int = 1) -> str:
    """Where the true rate is, 95 times out of 100."""
    if rate.interval is None:
        return NOTHING
    low, high = rate.interval
    return f"{100 * low:.{digits}f} to {high:.{digits}%}"


def of_a_thousand(rate: Rate) -> str:
    return NOTHING if rate.value is None else f"{1000 * rate.value:,.0f}"


def points(difference: float) -> str:
    """The difference between two percentages."""
    # Adding nothing makes a zero of the minus zero that is left of a small loss.
    return f"{round(100 * difference, 2) + 0:+.2f}".replace("-", "−")


def change(share: float) -> str:
    """By how much there is more or less. A small one gets a digit after the point."""
    digits = 1 if abs(share) < 0.0995 else 0
    return f"{round(share, digits + 2) + 0:+.{digits}%}".replace("-", "−")


def how_they_ended(outcomes: Iterable[Outcome]) -> str:
    """Such as "1 won, 2 lost", and without a number if there is only one."""
    counted = Counter(outcomes)
    if counted.total() == 1:
        return OUTCOMES[counted.popitem()[0]].lower()
    return ", ".join(
        f"{counted[outcome]} {name.lower()}"
        for outcome, name in OUTCOMES.items()
        if counted[outcome]
    )


def euros(amount: Decimal | None, digits: int = 0) -> str:
    return NOTHING if amount is None else f"€{amount:,.{digits}f}"


def roughly(value: float | Decimal) -> str:
    """An estimate, in no more digits than it deserves."""
    size = floor(log10(value)) if value >= 1 else 0
    return f"{round(value, 1 - size if size > 1 else 0):,.0f}"


def code(text: str) -> Markup:
    """What stands between backticks is code."""
    parts = text.split("`")
    return Markup().join(
        Markup("<code>{}</code>").format(part) if number % 2 else part
        for number, part in enumerate(parts)
    )


def day(moment: date) -> str:
    return f"{moment:%-d %B %Y}"


def short_day(moment: date) -> str:
    return f"{moment:%-d %b}"


def moment(at: datetime) -> str:
    return f"{at:%-d %B %Y, %H:%M} UTC"


def span(period: Period) -> str:
    first, last = period.monday, period.last_day
    return f"{first:%-d %B}{f' {first.year}' if first.year != last.year else ''} to {day(last)}"


FILTERS = {
    "country": country_name,
    "group": group,
    "number": number,
    "percent": percent,
    "likely": likely,
    "of_a_thousand": of_a_thousand,
    "points": points,
    "change": change,
    "euros": euros,
    "roughly": roughly,
    "code": code,
    "day": day,
    "short_day": short_day,
    "moment": moment,
    "span": span,
}
