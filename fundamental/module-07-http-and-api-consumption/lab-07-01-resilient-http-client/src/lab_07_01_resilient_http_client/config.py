"""Typed, validated settings for the HTTP clients and CLI."""

import ipaddress
from collections.abc import Mapping
from pathlib import Path
from typing import Self
from urllib.parse import urlsplit

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ConfigurationError(ValueError):
    """Invalid application settings or URL."""


def origin(value: str, *, local: bool = False) -> str:
    """Validate a bare HTTP(S) origin without credentials or URL decorations."""
    try:
        url = urlsplit(value)
        port = url.port
        if (
            local
            and url.hostname != "localhost"
            and not ipaddress.ip_address(url.hostname or "").is_loopback
        ):
            raise ValueError
        if (
            url.scheme not in {"http", "https"}
            or not url.hostname
            or port == 0
            or url.username is not None
            or url.path not in {"", "/"}
            or url.query
            or url.fragment
            or any(char in value for char in ("?", "#", "\\"))
            or any(char.isspace() or ord(char) < 32 for char in value)
        ):
            raise ValueError
    except ValueError as error:
        raise ConfigurationError("Expected a valid HTTP(S) origin.") from error
    return value.rstrip("/")


class SettingsModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, allow_inf_nan=False
    )


class TimeoutConfig(SettingsModel):
    connect: float = Field(default=3.0, gt=0)
    read: float = Field(default=10.0, gt=0)
    write: float = Field(default=10.0, gt=0)
    pool: float = Field(default=3.0, gt=0)


class LimitsConfig(SettingsModel):
    max_connections: int = Field(default=20, ge=1)
    max_keepalive_connections: int = Field(default=10, ge=0)
    keepalive_expiry: float = Field(default=30.0, gt=0)

    @model_validator(mode="after")
    def check_pool(self) -> Self:
        if self.max_keepalive_connections > self.max_connections:
            raise ValueError("Keep-alive limit exceeds connection limit.")
        return self


class HttpConfig(SettingsModel):
    base_url: str = "http://127.0.0.1:18080"
    http2: bool = True
    verify_tls: bool = True
    timeout: TimeoutConfig = Field(default_factory=TimeoutConfig)
    limits: LimitsConfig = Field(default_factory=LimitsConfig)

    @field_validator("base_url")
    @classmethod
    def validate_origin(cls, value: str) -> str:
        return origin(value)


class RetryConfig(SettingsModel):
    enabled: bool = True
    max_attempts: int = Field(default=4, ge=1, le=100)
    initial_delay: float = Field(default=0.5, ge=0)
    backoff_factor: float = Field(default=2.0, ge=1)
    max_delay: float = Field(default=10.0, ge=0)
    jitter: bool = True
    respect_retry_after: bool = True
    max_elapsed_seconds: float = Field(default=30.0, gt=0)
    retryable_status_codes: list[int] = Field(
        default_factory=lambda: [408, 429, 500, 502, 503, 504]
    )

    @field_validator("retryable_status_codes")
    @classmethod
    def validate_statuses(cls, values: list[int]) -> list[int]:
        if any(code not in {408, 429, 500, 502, 503, 504} for code in values):
            raise ValueError("Configured status is outside the transient allowlist.")
        return values

    @model_validator(mode="after")
    def check_delay(self) -> Self:
        if self.initial_delay > self.max_delay:
            raise ValueError("Initial delay exceeds the backoff cap.")
        return self


class StreamingConfig(SettingsModel):
    chunk_size: int = Field(default=65536, ge=1, le=1_048_576)
    max_file_size_bytes: int = Field(default=104_857_600, ge=1)
    output_directory: str = Field(default="downloads", min_length=1)
    overwrite: bool = False


class Settings(SettingsModel):
    http: HttpConfig = Field(default_factory=HttpConfig)
    retry: RetryConfig = Field(default_factory=RetryConfig)
    streaming: StreamingConfig = Field(default_factory=StreamingConfig)
    max_concurrency: int = Field(default=5, ge=1, le=100)
    log_level: str = "INFO"
    admin_url: str = "http://127.0.0.1:18081"

    @field_validator("admin_url")
    @classmethod
    def validate_admin(cls, value: str) -> str:
        return origin(value, local=True)

    @field_validator("log_level")
    @classmethod
    def validate_level(cls, value: str) -> str:
        value = value.upper()
        if value not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("Invalid log level.")
        return value


def load_settings(
    path: Path | None, environment: Mapping[str, str], overrides: Mapping[str, object]
) -> Settings:
    """Overlay CLI, environment and YAML on validated defaults."""
    from pydantic import ValidationError

    try:
        raw: object = yaml.safe_load(path.read_text(encoding="utf-8")) if path else {}
        if not isinstance(raw, dict):
            raise ConfigurationError("Configuration must be a YAML mapping.")
        updates = (
            ("BASE_URL", ("http", "base_url"), str),
            ("LOG_LEVEL", ("log_level",), str),
            ("CONNECT_TIMEOUT", ("http", "timeout", "connect"), float),
            ("READ_TIMEOUT", ("http", "timeout", "read"), float),
            ("MAX_ATTEMPTS", ("retry", "max_attempts"), int),
            ("OUTPUT_DIRECTORY", ("streaming", "output_directory"), str),
            ("ADMIN_URL", ("admin_url",), str),
        )
        for name, keys, converter in updates:
            value = overrides.get(name)
            if (
                value is None
                and (entry := environment.get(f"HTTP_CLIENT_{name}")) is not None
            ):
                value = converter(entry)
            if value is None:
                continue
            target = raw
            for key in keys[:-1]:
                target = target.setdefault(key, {})
                if not isinstance(target, dict):
                    raise ConfigurationError("Configuration section must be a mapping.")
            target[keys[-1]] = value
        return Settings.model_validate(raw)
    except (
        OSError,
        UnicodeError,
        yaml.YAMLError,
        ValidationError,
        ValueError,
    ) as error:
        raise ConfigurationError("Invalid HTTP client configuration.") from error
