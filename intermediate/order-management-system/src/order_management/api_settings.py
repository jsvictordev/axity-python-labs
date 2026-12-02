"""Web configuration layered over the CLI and database settings."""

from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .config import Settings, load_settings
from .inventory.settings import InventorySettings


class APISettings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    app_name: str = "Order Management API"
    app_version: str = "0.4.0"
    app_env: Literal["local", "test", "staging", "production"] = "local"
    app_host: str = "127.0.0.1"
    app_port: Annotated[int, Field(ge=1, le=65535)] = 8000
    app_debug: bool = False
    api_v1_prefix: Annotated[str, Field(pattern=r"^(/[a-z0-9_-]+)+/v1$")] = "/api/v1"
    jwt_secret_key: SecretStr | None = None
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_access_token_expire_minutes: Annotated[int, Field(gt=0, le=1440)] = 30
    jwt_issuer: Annotated[str, Field(min_length=1)] = "order-management-system"
    jwt_audience: Annotated[str, Field(min_length=1)] = "order-management-api"
    cors_allowed_origins: list[str] = Field(default_factory=list)
    swagger_enabled: bool = True
    redoc_enabled: bool = True
    inventory: InventorySettings = Field(default_factory=InventorySettings)
    database: Settings = Field(default_factory=load_settings, repr=False)

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            secret = value.get_secret_value()
            if (
                len(secret.encode()) < 32
                or len(set(secret)) < 12
                or secret != secret.strip()
            ):
                raise ValueError(
                    "Use a randomly generated JWT secret of at least 32 bytes."
                )
        return value

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_origins(cls, values: list[str]) -> list[str]:
        for value in values:
            origin = urlsplit(value)
            if (
                origin.scheme not in {"http", "https"}
                or not origin.hostname
                or origin.port == 0
                or origin.username is not None
                or value != f"{origin.scheme}://{origin.netloc}"
                or any(character.isspace() for character in value)
                or "*" in value
            ):
                raise ValueError(
                    "CORS requires explicit HTTP(S) origins without a path."
                )
        return values

    @model_validator(mode="after")
    def production_debug(self) -> Self:
        if self.app_env == "production" and self.app_debug:
            raise ValueError("Disable debug mode in production.")
        return self

    def signing_key(self) -> str:
        if self.jwt_secret_key is None:
            raise RuntimeError(
                "JWT_SECRET_KEY must be configured before starting the API."
            )
        return self.jwt_secret_key.get_secret_value()
