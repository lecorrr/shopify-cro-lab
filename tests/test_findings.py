import pytest
from pydantic import ValidationError

from crolab.findings import Findings, How
from tests.core.builders import finding


def test_only_a_test_expects_something() -> None:
    assert finding("in-time", how=How.TEST, expect="More orders.").expect == "More orders."
    for how, expect in ((How.TEST, None), (How.DO, "More orders.")):
        with pytest.raises(ValidationError, match="a test expects something, and nothing else"):
            finding("in-time", how=how, expect=expect)


def test_two_findings_do_not_speak_of_one_rule() -> None:
    twice = (finding("in-time", "fitting-pictures"), finding("in-time"))
    with pytest.raises(ValidationError, match="two findings speak of in-time "):
        Findings(findings=twice)


@pytest.mark.parametrize(
    "wrong",
    [
        {"days": 0},
        {"title": "  "},
        {"photographs": [{"name": "../secret", "shows": "What nobody should see"}]},
        {"worth": 200},
    ],
)
def test_what_cannot_be_is_refused(wrong: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        finding("in-time", **wrong)


def test_a_finding_speaks_of_a_rule() -> None:
    with pytest.raises(ValidationError):
        finding()
