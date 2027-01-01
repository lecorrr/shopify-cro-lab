"""What every command has to be told, and no more than it needs. A value that is wrong stops it."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Self

from pydantic import DirectoryPath, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from crolab.core.periods import Period

_FROM_ENVIRONMENT = SettingsConfigDict(env_prefix="CROLAB_", frozen=True)


class Desk(BaseSettings):
    """For the pages, the collector and everything else that reads the numbers."""

    model_config = _FROM_ENVIRONMENT

    database_url: SecretStr
    shop_name: str
    # A sentence for the head of every report, such as that the shop is invented.
    note: str | None = None
    baseline_from: date
    # The orders of eight weeks can be read by any app, see oldest_order_days.
    baseline_weeks: Annotated[int, Field(ge=2, le=16)] = 8
    # Whatever the pixel could not send, it tries again on the next page, which may be days later.
    oldest_hit_days: Annotated[int, Field(ge=1)] = 7
    # The folder of an audit, see crolab.audit_folder. Without one the desk has no such page.
    audit: DirectoryPath | None = None
    # The same for the A/B tests, see crolab.trials_folder.
    trials: DirectoryPath | None = None

    @model_validator(mode="after")
    def _has_two_halves(self) -> Self:
        self.baseline.halves()
        return self

    @property
    def baseline(self) -> Period:
        return Period(self.baseline_from, self.baseline_weeks)


class ShopifyAccess(BaseSettings):
    """For the command that reads the orders."""

    model_config = _FROM_ENVIRONMENT

    shop_url: str
    # Of an app of the shop. Both are in its settings, in Shopify's Dev Dashboard.
    client_id: str
    client_secret: SecretStr
    # An app is shown the orders of 60 days, unless Shopify has allowed it to read all of them.
    oldest_order_days: Annotated[int, Field(ge=1)] = 60


class Owner(BaseSettings):
    """For the command that changes the tables. Nothing else may."""

    model_config = _FROM_ENVIRONMENT

    owner_database_url: SecretStr
