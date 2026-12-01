import pytest
import uvicorn
from pydantic import SecretStr, ValidationError

from order_management.api.app import create_app
from order_management.api_settings import APISettings
from order_management.security.passwords import (
    hash_password,
    needs_rehash,
    verify_password,
)

pytestmark = [pytest.mark.unit, pytest.mark.security, pytest.mark.regression]


def test_password_hashing() -> None:
    password = "long phrases are supported"
    hashed = hash_password(password)
    assert hashed.startswith("$argon2id$")
    assert hash_password(password) != hashed
    assert verify_password(password, hashed)
    assert not verify_password("wrong", hashed)
    assert not verify_password(password, "invalid")
    assert not needs_rehash(hashed)
    assert needs_rehash("invalid")


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("APP_ENV", "unknown"),
        ("APP_PORT", "0"),
        ("JWT_ALGORITHM", "none"),
        ("JWT_SECRET_KEY", ""),
        ("JWT_SECRET_KEY", "x" * 40),
        ("JWT_SECRET_KEY", " abcdefghijklmnopqrstuvwxyz0123456789"),
        ("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "0"),
        ("CORS_ALLOWED_ORIGINS", '["*"]'),
        ("CORS_ALLOWED_ORIGINS", '["http://localhost:0"]'),
        ("CORS_ALLOWED_ORIGINS", '["https://user@localhost"]'),
        ("CORS_ALLOWED_ORIGINS", '["https://localhost/path"]'),
        ("CORS_ALLOWED_ORIGINS", '["https://local host"]'),
        ("CORS_ALLOWED_ORIGINS", '["https://*.example.org"]'),
        ("SWAGGER_ENABLED", "maybe"),
    ],
)
def test_invalid_settings(
    monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    monkeypatch.setenv(variable, value)
    with pytest.raises(ValidationError):
        APISettings()


@pytest.mark.asyncio
async def test_startup_rejects_missing_secret_and_production_debug(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    app = create_app(APISettings())
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        async with app.router.lifespan_context(app):
            pytest.fail("The lifespan should reject a missing key.")
    with pytest.raises(ValidationError, match="Disable debug"):
        APISettings(app_env="production", app_debug=True)
    secret = "test-only-0123456789-abcdefghijklmnopqrstuvwxyz"
    settings = APISettings(jwt_secret_key=SecretStr(secret))
    assert secret not in repr(settings)


def test_api_runner(monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi import FastAPI

    from order_management.api import __main__ as runner

    def run(application: FastAPI, *, host: str, port: int, access_log: bool) -> None:
        assert application.version == "0.3.0"
        assert host == "0.0.0.0"
        assert port == 9876
        assert access_log is False

    monkeypatch.setenv("APP_HOST", "0.0.0.0")
    monkeypatch.setenv("APP_PORT", "9876")
    monkeypatch.setattr(uvicorn, "run", run)
    runner.main()
