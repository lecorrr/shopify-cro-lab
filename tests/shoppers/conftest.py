import pytest

from lab.shoppers import crowd
from tests.shopify.conftest import client, customer, settings, shop

__all__ = ["client", "customer", "settings", "shop"]


@pytest.fixture
def quiet_shop(monkeypatch: pytest.MonkeyPatch) -> None:
    """A fiftieth of the customers, so that a test can wait for them."""
    monkeypatch.setattr(crowd, "VISITS_A_DAY", 40)
