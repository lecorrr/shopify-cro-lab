from crolab.core.countries import country_name


def test_a_country_without_a_name_keeps_its_code() -> None:
    assert (country_name("NL"), country_name("LI")) == ("Netherlands", "LI")
