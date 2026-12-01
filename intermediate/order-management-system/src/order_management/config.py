"""Validated environment configuration without implicit connection setup."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

from .exceptions import ConfigurationError

DEFAULT_DATABASE = "sqlite+pysqlite:///./order_management.db"
LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR"}


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: URL = field(repr=False)
    echo: bool = False
    pool_size: int = 5
    max_overflow: int = 10
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        url = self.database_url
        if url.drivername not in {"sqlite", "sqlite+pysqlite", "postgresql+psycopg"}:
            raise ConfigurationError("Use SQLite or PostgreSQL with psycopg 3.")
        if url.get_backend_name() == "postgresql" and not url.database:
            raise ConfigurationError("PostgreSQL database name is required.")
        if (
            type(self.pool_size) is not int
            or type(self.max_overflow) is not int
            or self.pool_size < 1
            or self.max_overflow < 0
        ):
            raise ConfigurationError(
                "Pool size must be positive and overflow nonnegative."
            )
        if self.log_level not in LOG_LEVELS:
            raise ConfigurationError("Invalid log level.")


def load_settings(environment: Mapping[str, str] | None = None) -> Settings:
    """Read and validate variables from the given mapping or current environment."""
    env = os.environ if environment is None else environment
    echo = env.get("DB_ECHO", "false").strip().lower()
    if echo not in {"true", "false"}:
        raise ConfigurationError("DB_ECHO must be true or false.")
    try:
        raw_url = env.get("DATABASE_URL", DEFAULT_DATABASE).strip()
        if not raw_url:
            raise ValueError("missing URL")
        url = make_url(raw_url)
        pool_size = int(env.get("DB_POOL_SIZE", "5"))
        overflow = int(env.get("DB_MAX_OVERFLOW", "10"))
    except (ArgumentError, ValueError) as error:
        raise ConfigurationError("Invalid database URL or pool setting.") from error
    return Settings(
        url, echo == "true", pool_size, overflow, env.get("LOG_LEVEL", "INFO").upper()
    )
