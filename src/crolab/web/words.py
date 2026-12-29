"""How the pages write numbers, days and names."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from crolab.contracts import Device
from crolab.core.funnel import Step
from crolab.core.periods import Period
from crolab.core.rates import Rate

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
_COUNTRIES = {
    "AT": "Austria",
    "BE": "Belgium",
    "CH": "Switzerland",
    "CZ": "Czechia",
    "DE": "Germany",
    "DK": "Denmark",
    "ES": "Spain",
    "FI": "Finland",
    "FR": "France",
    "GB": "United Kingdom",
    "IE": "Ireland",
    "IT": "Italy",
    "LU": "Luxembourg",
    "NL": "Netherlands",
    "NO": "Norway",
    "PL": "Poland",
    "PT": "Portugal",
    "SE": "Sweden",
    "UA": "Ukraine",
    "US": "United States",
}


def country(code: str) -> str:
    return _COUNTRIES.get(code, code)


def group(name: Device | str) -> str:
    return "Phones" if name is Device.PHONE else country(name)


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


def euros(amount: Decimal | None, digits: int = 0) -> str:
    return NOTHING if amount is None else f"€{amount:,.{digits}f}"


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
    "country": country,
    "group": group,
    "number": number,
    "percent": percent,
    "likely": likely,
    "of_a_thousand": of_a_thousand,
    "points": points,
    "euros": euros,
    "day": day,
    "short_day": short_day,
    "moment": moment,
    "span": span,
}
