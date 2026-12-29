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
    ],
)
def test_the_way_to_the_shop(arrival: Arrival, channel: Channel) -> None:
    assert channel_of(arrival) is channel


def test_tags_win_over_the_referrer() -> None:
    """An ad opened inside the Instagram app has both."""
    arrival = Arrival(referrer="l.instagram.com", source="instagram", medium="paid_social")
    assert channel_of(arrival) is Channel.PAID_SOCIAL


@pytest.mark.parametrize("host", ["big-frames.example", "notgoogle.example", "bingo.example"])
def test_a_name_that_only_looks_like_a_search_engine_is_a_referral(host: str) -> None:
    assert channel_of(Arrival(referrer=host)) is Channel.REFERRAL
