"""Where a visit came from, by the rules of Google Analytics 4 as far as a shop needs them.

The names are the same, and so is the order of the rules. The lists of sites are short ones.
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


# The search itself, and not the mail or the documents of the same company.
_SEARCH = re.compile(
    r"^(www\.)?(google|bing|duckduckgo|ecosia|qwant|startpage)(\.[a-z]{2,3}){0,2}$"
    r"|^yahoo$|(^|\.)search\.yahoo\.com$"
)
_SOCIAL = re.compile(
    r"(^|\.)(facebook|fb|instagram|ig|pinterest|tiktok|reddit|youtube|linkedin|threads)(\.|$)"
)
_PAID = re.compile(r"^(.*cp.*|ppc|retargeting|paid.*)$")
_SOCIAL_MEDIA = re.compile(r"^(social|social[- ]network|social[- ]media|sm)$")
_EMAIL = re.compile(r"^e[-_ ]?mail$")


def channel_of(arrival: Arrival) -> Channel:
    source, medium = (arrival.source or "").lower(), (arrival.medium or "").lower()
    if not source and not medium:
        if not arrival.referrer:
            return Channel.DIRECT
        source, medium = arrival.referrer.lower(), "referral"
    return _paid(source) if _PAID.match(medium) else _unpaid(source, medium)


def _paid(source: str) -> Channel:
    if _SEARCH.search(source):
        return Channel.PAID_SEARCH
    if _SOCIAL.search(source):
        return Channel.PAID_SOCIAL
    return Channel.OTHER


def _unpaid(source: str, medium: str) -> Channel:
    if _SOCIAL.search(source) or _SOCIAL_MEDIA.match(medium):
        return Channel.ORGANIC_SOCIAL
    if _SEARCH.search(source) or medium == "organic":
        return Channel.ORGANIC_SEARCH
    if medium in ("referral", "app", "link"):
        return Channel.REFERRAL
    if _EMAIL.match(source) or _EMAIL.match(medium):
        return Channel.EMAIL
    return Channel.OTHER
