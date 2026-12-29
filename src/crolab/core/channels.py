"""Where a visit came from, by the rules of Google Analytics 4 as far as a shop needs them.

The same names and the same order of rules, so that a client who looks into GA4 finds the same rows.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class Channel(StrEnum):
    DIRECT = "Direct"
    ORGANIC_SEARCH = "Organic search"
    PAID_SEARCH = "Paid search"
    ORGANIC_SOCIAL = "Organic social"
    PAID_SOCIAL = "Paid social"
    EMAIL = "Email"
    REFERRAL = "Referral"
    OTHER = "Other"


@dataclass(frozen=True, slots=True)
class Arrival:
    """What the first page of a visit says about the way there. Tags win over the referrer."""

    referrer: str | None = None
    source: str | None = None
    medium: str | None = None


_SEARCH = re.compile(r"(^|\.)(google|bing|duckduckgo|ecosia|yahoo|qwant|startpage)(\.|$)")
_SOCIAL = re.compile(
    r"(^|\.)(facebook|fb|instagram|ig|pinterest|tiktok|reddit|youtube|linkedin|threads)(\.|$)"
)
_PAID = re.compile(r"^(.*cp.*|ppc|retargeting|paid.*)$")
_BY_MEDIUM = {
    "email": Channel.EMAIL,
    "e-mail": Channel.EMAIL,
    "newsletter": Channel.EMAIL,
    "organic": Channel.ORGANIC_SEARCH,
    "social": Channel.ORGANIC_SOCIAL,
    "referral": Channel.REFERRAL,
}


def channel_of(arrival: Arrival) -> Channel:
    medium = (arrival.medium or "").lower()
    origin = (arrival.source or arrival.referrer or "").lower()
    if _PAID.match(medium):
        return _paid(origin)
    if medium in _BY_MEDIUM:
        return _BY_MEDIUM[medium]
    if medium:
        return Channel.OTHER
    return _untagged(origin)


def _paid(origin: str) -> Channel:
    if _SEARCH.search(origin):
        return Channel.PAID_SEARCH
    if _SOCIAL.search(origin):
        return Channel.PAID_SOCIAL
    return Channel.OTHER


def _untagged(origin: str) -> Channel:
    if not origin:
        return Channel.DIRECT
    if _SEARCH.search(origin):
        return Channel.ORGANIC_SEARCH
    if _SOCIAL.search(origin):
        return Channel.ORGANIC_SOCIAL
    return Channel.REFERRAL
