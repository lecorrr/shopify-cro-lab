import pytest

from crolab.core.channels import Arrival, Channel, channel_of


@pytest.mark.parametrize(
    ("arrival", "channel"),
    [
        (Arrival(), Channel.DIRECT),
        (Arrival(referrer="www.google.nl"), Channel.ORGANIC_SEARCH),
        (Arrival(referrer="duckduckgo.com"), Channel.ORGANIC_SEARCH),
        (Arrival(referrer="l.instagram.com"), Channel.ORGANIC_SOCIAL),
        (Arrival(referrer="www.pinterest.de"), Channel.ORGANIC_SOCIAL),
        (Arrival(referrer="wohnblog.example"), Channel.REFERRAL),
        (Arrival(source="google", medium="cpc"), Channel.PAID_SEARCH),
        (Arrival(source="instagram", medium="paid_social"), Channel.PAID_SOCIAL),
        (Arrival(source="Facebook", medium="CPC"), Channel.PAID_SOCIAL),
        (Arrival(source="newsletter", medium="email"), Channel.EMAIL),
        (Arrival(source="wohnblog", medium="cpm"), Channel.OTHER),
        (Arrival(source="flyer", medium="qr"), Channel.OTHER),
        (Arrival(source="google", medium="organic"), Channel.ORGANIC_SEARCH),
        (Arrival(source="pinterest", medium="social"), Channel.ORGANIC_SOCIAL),
        (Arrival(source="partner.example", medium="referral"), Channel.REFERRAL),
        (Arrival(source="partner.example", medium="link"), Channel.REFERRAL),
        (Arrival(source="partner.example", medium="app"), Channel.REFERRAL),
        (Arrival(source="yandex", medium="organic"), Channel.ORGANIC_SEARCH),
        (Arrival(source="mastodon", medium="Social-Network"), Channel.ORGANIC_SOCIAL),
        (Arrival(source="mailchimp", medium="e_mail"), Channel.EMAIL),
    ],
)
def test_the_way_to_the_shop(arrival: Arrival, channel: Channel) -> None:
    assert channel_of(arrival) is channel


@pytest.mark.parametrize(
    ("arrival", "channel"),
    [
        (Arrival(source="google", medium="social"), Channel.ORGANIC_SOCIAL),
        (Arrival(source="instagram", medium="link"), Channel.ORGANIC_SOCIAL),
        (Arrival(source="instagram", medium="bio"), Channel.ORGANIC_SOCIAL),
        (Arrival(source="google", medium="maps"), Channel.ORGANIC_SEARCH),
        (Arrival(source="E-Mail"), Channel.EMAIL),
        (Arrival(source="newsletter", medium="newsletter"), Channel.OTHER),
    ],
)
def test_a_known_source_is_enough_whatever_the_medium_is_called(
    arrival: Arrival, channel: Channel
) -> None:
    assert channel_of(arrival) is channel


def test_tags_win_over_the_referrer() -> None:
    """An ad opened inside the Instagram app has both."""
    arrival = Arrival(referrer="l.instagram.com", source="instagram", medium="paid_social")
    assert channel_of(arrival) is Channel.PAID_SOCIAL
    assert channel_of(Arrival(referrer="www.google.nl", source="flyer")) is Channel.OTHER
    assert channel_of(Arrival(referrer="www.google.nl", medium="qr")) is Channel.OTHER


def test_empty_tags_are_no_tags() -> None:
    assert channel_of(Arrival("www.google.nl", source="", medium="")) is Channel.ORGANIC_SEARCH
    assert channel_of(Arrival("", source="", medium="")) is Channel.DIRECT


@pytest.mark.parametrize(
    "host",
    ["www.google.co.uk", "google.com", "www.bing.com", "de.search.yahoo.com", "www.ecosia.org"],
)
def test_the_pages_of_a_search_engine(host: str) -> None:
    assert channel_of(Arrival(referrer=host)) is Channel.ORGANIC_SEARCH


@pytest.mark.parametrize(
    "host",
    [
        "big-frames.example",
        "notgoogle.example",
        "bingo.example",
        "google.example.com",
        "mail.google.com",
        "docs.google.com",
        "mail.yahoo.com",
    ],
)
def test_a_name_that_only_looks_like_a_search_engine_is_a_referral(host: str) -> None:
    assert channel_of(Arrival(referrer=host)) is Channel.REFERRAL
