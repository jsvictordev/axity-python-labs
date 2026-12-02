"""Bounded settings for the inventory provider and analytics tools."""

from typing import Annotated, Self

import httpx
from pydantic import Field, HttpUrl, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

type Seconds = Annotated[float, Field(gt=0, le=120, allow_inf_nan=False)]
type Connections = Annotated[int, Field(ge=1, le=64)]


class InventorySettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="INVENTORY_", hide_input_in_errors=True
    )

    provider_base_url: HttpUrl = HttpUrl("http://127.0.0.1:18090")
    connect_timeout_seconds: Seconds = 3
    read_timeout_seconds: Seconds = 5
    write_timeout_seconds: Seconds = 5
    pool_timeout_seconds: Seconds = 3
    total_timeout_seconds: Seconds = 15
    max_concurrency: Connections = 5
    max_connections: Connections = 10
    max_keepalive_connections: Annotated[int, Field(ge=0, le=64)] = 5
    max_products_per_request: Annotated[int, Field(ge=1, le=200)] = 100
    max_retry_attempts: Annotated[int, Field(ge=1, le=5)] = 2

    @model_validator(mode="after")
    def validate_configuration(self) -> Self:
        if self.provider_base_url.username or self.provider_base_url.password:
            raise ValueError("The inventory URL must not contain credentials.")
        if (
            self.provider_base_url.query is not None
            or self.provider_base_url.fragment is not None
        ):
            raise ValueError("The inventory URL must not contain a query or fragment.")
        if (
            self.provider_base_url.scheme == "http"
            and self.provider_base_url.host not in {"localhost", "127.0.0.1", "[::1]"}
        ):
            raise ValueError("Use HTTPS outside loopback.")
        if (
            max(self.max_concurrency, self.max_keepalive_connections)
            > self.max_connections
        ):
            raise ValueError("Concurrency and keepalive must fit the connection pool.")
        return self

    def timeout(self, remaining: float) -> httpx.Timeout:
        return httpx.Timeout(
            connect=min(self.connect_timeout_seconds, remaining),
            read=min(self.read_timeout_seconds, remaining),
            write=min(self.write_timeout_seconds, remaining),
            pool=min(self.pool_timeout_seconds, remaining),
        )

    def limits(self) -> httpx.Limits:
        return httpx.Limits(
            max_connections=self.max_connections,
            max_keepalive_connections=self.max_keepalive_connections,
        )


class AnalyticsSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ANALYTICS_")

    max_workers: Annotated[int, Field(ge=1, le=16)] = 4
