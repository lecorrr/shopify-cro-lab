"""What is known of the countries that a shop sells to."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

NAMES: Mapping[str, str] = {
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


def country_name(code: str) -> str:
    return NAMES.get(code, code)


@dataclass(frozen=True, slots=True)
class Habit:
    """How people in a country pay online more than in any other way, and who has counted it."""

    way: str
    how_many: str
    source: str
    url: str


CARD = "card"
HABITS: Mapping[str, Habit] = {
    "NL": Habit(
        way="iDEAL",
        how_many="71% of the purchases in 2025",
        source="Betaalvereniging Nederland",
        url="https://www.betaalvereniging.nl/en/news/more-online-product-purchases-less-spending-on-travel-and-events-in-2025/",
    ),
    "BE": Habit(
        way="Bancontact",
        how_many="about half of them",
        source="Checkout.com",
        url="https://www.checkout.com/payment-methods/accept/bancontact",
    ),
    "DE": Habit(
        way="PayPal",
        how_many="29% of the money in 2025",
        source="EHI, in IT Finanzmagazin",
        url="https://www.it-finanzmagazin.de/online-payment-rechnungskauf-und-paypal-weiter-dominierend-laut-ehi-studie-online-payment-2026-244098/",
    ),
    "AT": Habit(
        way=CARD,
        how_many="38% of the purchases",
        source="Oesterreichische Nationalbank",
        url="https://www.oenb.at/en/Payment-Processing/cashless-payments/current-trends-in-electronic-payments.html",
    ),
    "FR": Habit(
        way=CARD,
        how_many="among the first choices of 71%",
        source="Mollie",
        url="https://www.mollie.com/growth/most-popular-payment-methods-europe",
    ),
}
