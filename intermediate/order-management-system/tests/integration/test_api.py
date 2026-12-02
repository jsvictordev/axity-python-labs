from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import jwt
import pytest
import pytest_asyncio
from alembic.command import upgrade
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response

from order_management.api.app import create_app
from order_management.api.dependencies import get_order_service
from order_management.api.exception_handlers import domain_error
from order_management.api_settings import APISettings
from order_management.database import utc_now
from order_management.exceptions import OrderManagementError, UserHasOrdersError
from order_management.models import OrderStatus
from order_management.services import OrderService, UserService

pytestmark = [pytest.mark.integration, pytest.mark.regression]

PASSWORD = "test password with spaces"
ORIGIN = "http://localhost:3000"
PREFIX = "/api/v1"
AUTH = f"{PREFIX}/auth"
ME = f"{PREFIX}/users/me"
ORDERS = f"{PREFIX}/orders"
ITEM = {
    "product_id": "PROD-001",
    "product_name": "Keyboard",
    "quantity": 2,
    "unit_price": "450.105",
}


@pytest.fixture
def api_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> APISettings:
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'api.db'}")
    monkeypatch.setenv(
        "JWT_SECRET_KEY", "fixture-only-key.23456789.abcdefghijklmnopqrstuvwxyz"
    )
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", f'["{ORIGIN}"]')
    return APISettings(app_env="test")


@pytest.fixture
def application(api_settings: APISettings) -> FastAPI:
    upgrade(Config("alembic.ini"), "head")
    return create_app(api_settings)


@pytest_asyncio.fixture
async def client(application: FastAPI) -> AsyncIterator[AsyncClient]:
    async with (
        application.router.lifespan_context(application),
        AsyncClient(
            transport=ASGITransport(app=application), base_url="http://test"
        ) as client,
    ):
        yield client


async def register(client: AsyncClient, email: str) -> UUID:
    response = await client.post(
        f"{AUTH}/register",
        json={
            "email": email,
            "first_name": "  Demo ",
            "last_name": "User",
            "password": PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json().keys() == {
        "id",
        "email",
        "first_name",
        "last_name",
        "is_active",
        "created_at",
        "updated_at",
    }
    assert response.json()["first_name"] == "Demo"
    return UUID(response.json()["id"])


async def credentials(client: AsyncClient, email: str) -> dict[str, str]:
    response = await client.post(
        f"{AUTH}/login", data={"username": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json()["token_type"] == "bearer"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def assert_error(response: Response, status: int, code: str) -> None:

    assert response.status_code == status, response.text
    body = response.json()
    assert body["code"] == code
    assert body["message"]
    assert body["request_id"] == response.headers["X-Request-ID"]


@pytest.mark.asyncio
async def test_registration_login_profile_and_legacy_account(
    client: AsyncClient, application: FastAPI
) -> None:
    identifier = await register(client, "Demo@example.org")
    users = UserService(application.state.session_factory)
    password_hash = users.get(identifier).password_hash
    assert password_hash is not None and password_hash.startswith("$argon2id$")
    assert users.get(identifier).email == "demo@example.org"
    headers = await credentials(client, "DEMO@example.org")
    assert (await client.get(ME, headers=headers)).json()["id"] == str(identifier)
    changed = await client.patch(
        ME, json={"email": "updated@example.org"}, headers=headers
    )
    assert changed.status_code == 200
    assert changed.json()["first_name"] == "Demo"
    assert changed.json()["email"] == "updated@example.org"

    legacy = users.create("legacy@example.org", "Legacy", "User")
    assert legacy.password_hash is None
    for email in (
        "legacy@example.org",
        "missing@example.org",
        "invalid",
        "demo@example.org",
    ):
        response = await client.post(
            f"{AUTH}/login", data={"username": email, "password": PASSWORD}
        )
        assert_error(response, 401, "unauthorized")
        assert response.headers["WWW-Authenticate"] == "Bearer"

    duplicate = await client.post(
        f"{AUTH}/register",
        json={
            "email": "Updated@example.org",
            "first_name": "A",
            "last_name": "B",
            "password": PASSWORD,
        },
    )
    assert_error(duplicate, 409, "duplicate_email")
    assert_error(
        (await client.patch(ME, json={"email": legacy.email}, headers=headers)),
        409,
        "duplicate_email",
    )
    assert_error(
        (
            await client.post(
                f"{AUTH}/login",
                data={"username": "updated@example.org", "password": "wrong"},
            )
        ),
        401,
        "unauthorized",
    )
    users.deactivate(identifier)
    assert_error((await client.get(ME, headers=headers)), 403, "forbidden")
    assert_error(
        (
            await client.post(
                f"{AUTH}/login",
                data={"username": "updated@example.org", "password": PASSWORD},
            )
        ),
        401,
        "unauthorized",
    )
    users.delete(identifier)
    assert_error((await client.get(ME, headers=headers)), 401, "unauthorized")


@pytest.mark.asyncio
async def test_order_crud_items_filters_and_ownership(
    client: AsyncClient, application: FastAPI
) -> None:
    owner_id = await register(client, "owner@example.org")
    (await register(client, "other@example.org"))
    owner = await credentials(client, "owner@example.org")
    other = await credentials(client, "other@example.org")
    payload = {"currency": " mxn ", "items": [ITEM]}
    response = await client.post(ORDERS, json=payload, headers=owner)
    assert response.status_code == 201, response.text
    order = response.json()
    assert order["user_id"] == str(owner_id)
    assert order["items"][0]["unit_price"] == "450.11"
    assert order["total"] == "900.22"
    path = response.headers["Location"]
    assert path == f"{ORDERS}/{order['id']}"
    assert (await client.get(path, headers=owner)).json() == order
    item_path = f"{path}/items/{order['items'][0]['id']}"
    for method, url, data in [
        ("GET", path, None),
        ("PUT", path, payload),
        ("DELETE", path, None),
        ("POST", f"{path}/items", ITEM),
        ("PATCH", item_path, {"quantity": 4}),
        ("DELETE", item_path, None),
    ]:
        assert_error(
            (await client.request(method, url, headers=other, json=data)),
            404,
            "not_found",
        )
    assert (await client.get(ORDERS, headers=other)).json()["items"] == []
    assert (await client.get(f"{ORDERS}?status=completed", headers=owner)).json()[
        "items"
    ] == []
    assert (await client.get(f"{ORDERS}?offset=1&limit=1", headers=owner)).json() == {
        "items": [],
        "limit": 1,
        "offset": 1,
    }
    listing = (
        await client.get(f"{ORDERS}?status=pending&limit=1", headers=owner)
    ).json()
    assert listing["items"][0]["id"] == order["id"]
    assert "items" not in listing["items"][0]

    assert_error(
        (await client.delete(item_path, headers=owner)), 400, "business_validation"
    )
    assert_error(
        (
            await client.patch(
                f"{path}/items/{uuid4()}", json={"quantity": 1}, headers=owner
            )
        ),
        404,
        "not_found",
    )
    added = await client.post(
        f"{path}/items", json={**ITEM, "product_id": "NEW"}, headers=owner
    )
    assert added.status_code == 201
    assert added.json()["total_units"] == 4
    amended = await client.patch(item_path, json={"quantity": 3}, headers=owner)
    assert amended.json()["items"][0]["quantity"] == 3
    assert amended.json()["items"][0]["product_name"] == "Keyboard"
    removed = await client.delete(item_path, headers=owner)
    assert removed.status_code == 204 and removed.content == b""
    replaced = await client.put(
        path, json={**payload, "currency": "USD"}, headers=owner
    )
    assert replaced.status_code == 200
    assert replaced.json()["currency"] == "USD"
    assert replaced.json()["items"][0]["product_id"] == ITEM["product_id"]
    assert replaced.json()["items"][0]["id"] != added.json()["items"][1]["id"]
    repeated = await client.put(
        path, json={**payload, "currency": "USD"}, headers=owner
    )
    assert repeated.json() == replaced.json()

    second = (await client.post(ORDERS, json=payload, headers=owner)).json()
    orders = OrderService(application.state.session_factory)
    orders.advance(UUID(second["id"]), OrderStatus.CONFIRMED)
    second_path = f"{ORDERS}/{second['id']}"
    assert_error(
        (await client.put(second_path, json=payload, headers=owner)),
        409,
        "invalid_order_state",
    )
    assert_error(
        (await client.delete(second_path, headers=owner)), 409, "invalid_order_state"
    )
    assert_error((await client.delete(second_path, headers=other)), 404, "not_found")
    deleted = await client.delete(path, headers=owner)
    assert deleted.status_code == 204 and deleted.content == b""
    assert_error((await client.get(path, headers=owner)), 404, "not_found")


@pytest.mark.asyncio
async def test_validation_and_jwt_claims(
    client: AsyncClient, api_settings: APISettings
) -> None:
    identifier = await register(client, "validation@example.org")
    headers = await credentials(client, "validation@example.org")
    assert_error((await client.get(ME)), 401, "unauthorized")
    assert_error(
        (await client.get(ME, headers={"Authorization": "Basic invalid"})),
        401,
        "unauthorized",
    )
    now = utc_now()
    claims = {
        "sub": str(identifier),
        "iat": now,
        "exp": now + timedelta(minutes=1),
        "aud": api_settings.jwt_audience,
        "iss": api_settings.jwt_issuer,
    }
    for invalid in [
        {**claims, "exp": now - timedelta(seconds=1)},
        {**claims, "aud": "wrong"},
        {**claims, "iss": "wrong"},
        {**claims, "sub": "not-uuid"},
        {key: value for key, value in claims.items() if key != "iat"},
    ]:
        token = jwt.encode(invalid, api_settings.signing_key(), algorithm="HS256")
        assert_error(
            (await client.get(ME, headers={"Authorization": f"Bearer {token}"})),
            401,
            "unauthorized",
        )
    forged = jwt.encode(
        claims, "different-fixture-key-1234567890123456", algorithm="HS256"
    )
    assert_error(
        (await client.get(ME, headers={"Authorization": f"Bearer {forged}"})),
        401,
        "unauthorized",
    )
    assert_error(
        (await client.get(f"{ORDERS}/invalid", headers=headers)),
        422,
        "validation_error",
    )
    assert_error(
        (await client.get(f"{ORDERS}?limit=0", headers=headers)),
        422,
        "validation_error",
    )
    malformed = await client.post(
        ORDERS, content="{", headers={**headers, "Content-Type": "application/json"}
    )
    assert_error(malformed, 422, "validation_error")
    assert malformed.json()["details"][0]["type"] == "json_invalid"
    for body in (
        {"items": []},
        {"items": [ITEM], "user_id": str(uuid4())},
        {"items": [ITEM], "currency": "JPY"},
        {"items": [ITEM], "total": "123"},
        *(
            {"items": [{**ITEM, field: value}]}
            for field, value in [
                ("unit_price", "NaN"),
                ("unit_price", "-1"),
                ("quantity", True),
                ("product_name", " "),
                ("product_id", "bad id"),
            ]
        ),
    ):
        assert_error(
            (await client.post(ORDERS, json=body, headers=headers)),
            422,
            "validation_error",
        )
    for body in ({}, {"first_name": None}, {"is_active": False}):
        assert_error(
            (await client.patch(ME, json=body, headers=headers)),
            422,
            "validation_error",
        )
    response = await client.post(
        f"{AUTH}/register",
        json={
            "email": "invalid",
            "first_name": " ",
            "last_name": "Demo",
            "password": "s3cr3t",
        },
    )
    assert_error(response, 422, "validation_error")
    assert "s3cr3t" not in response.text


@pytest.mark.asyncio
async def test_health_openapi_cors_logging_and_errors(
    client: AsyncClient, application: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    for endpoint in ("/health", "/health/live", "/health/ready"):
        assert (await client.get(endpoint)).json() == {"status": "ok"}
    assert (
        (await client.get("/docs")).status_code
        == (await client.get("/redoc")).status_code
        == 200
    )
    schema = (await client.get("/openapi.json")).json()
    assert schema["info"]["version"] == "0.4.0"
    assert schema["paths"][ORDERS]["get"]["security"]
    assert (
        schema["components"]["securitySchemes"]["OAuth2PasswordBearer"]["flows"][
            "password"
        ]["tokenUrl"]
        == "api/v1/auth/login"
    )
    assert schema["paths"][ORDERS]["post"]["responses"]["422"]["content"][
        "application/json"
    ]["schema"]["$ref"].endswith("/ErrorResponse")

    identifier = str(uuid4())
    caplog.set_level("INFO", logger="order_management.http")
    response = await client.options(
        ORDERS,
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,x-request-id",
            "X-Request-ID": identifier,
        },
    )
    assert response.headers["X-Request-ID"] == identifier
    assert response.headers["Access-Control-Allow-Origin"] == ORIGIN
    rejected = await client.options(
        ORDERS,
        headers={
            "Origin": "https://example.org",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "Access-Control-Allow-Origin" not in rejected.headers
    assert rejected.status_code == 400
    missing = await client.get(
        "/missing?private=sensitive",
        headers={"Origin": ORIGIN, "X-Request-ID": "x" * 36},
    )
    assert_error(missing, 404, "http_error")
    assert UUID(missing.headers["X-Request-ID"])
    assert "sensitive" not in caplog.text
    assert identifier in caplog.text and "duration_ms=" in caplog.text

    def broken() -> OrderService:
        raise RuntimeError("private diagnostics")

    application.dependency_overrides[get_order_service] = broken
    (await register(client, "error@example.org"))
    headers = {**(await credentials(client, "error@example.org")), "Origin": ORIGIN}
    failure = await client.get(ORDERS, headers=headers)
    assert_error(failure, 500, "internal_error")
    assert failure.headers["Access-Control-Allow-Origin"] == ORIGIN
    assert "private diagnostics" not in failure.text + caplog.text


@pytest.mark.asyncio
async def test_independent_app_without_schema(api_settings: APISettings) -> None:
    settings = api_settings.model_copy(
        update={
            "swagger_enabled": False,
            "redoc_enabled": False,
            "api_v1_prefix": "/orders/v1",
        }
    )
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        assert (await client.get("/health/live")).status_code == 200
        assert_error((await client.get("/health/ready")), 503, "database_unavailable")
        assert_error((await client.get("/docs")), 404, "http_error")
        assert_error((await client.get("/redoc")), 404, "http_error")
        assert (
            "/orders/v1/orders" in (await client.get("/openapi.json")).json()["paths"]
        )


@pytest.mark.asyncio
async def test_domain_error_fallback() -> None:
    from starlette.requests import Request

    request = Request({"type": "http", "state": {"request_id": "test-id"}})
    response = await domain_error(request, OrderManagementError("internal details"))
    assert response.status_code == 500
    assert b"internal details" not in response.body
    conflict = await domain_error(request, UserHasOrdersError("Has orders"))
    assert conflict.status_code == 409


@pytest.mark.asyncio
@pytest.mark.security
async def test_cancellation_contract_and_ownership(client: AsyncClient) -> None:
    owner_id = await register(client, "cancel-owner@example.org")
    await register(client, "cancel-peer@example.org")
    owner = await credentials(client, "cancel-owner@example.org")
    peer = await credentials(client, "cancel-peer@example.org")
    payload = {"currency": "MXN", "items": [ITEM]}
    created = await client.post(ORDERS, json=payload, headers=owner)
    path = created.headers["Location"]
    cancel_path = f"{path}/cancel"
    reason = {"reason": " Changed my mind "}
    assert_error(await client.post(cancel_path, json=reason), 401, "unauthorized")
    assert_error(
        await client.post(cancel_path, json=reason, headers=peer), 404, "not_found"
    )
    for body in (
        {"reason": "    "},
        {"reason": "x" * 501},
        {**reason, "status": "cancelled"},
    ):
        assert_error(
            await client.post(cancel_path, json=body, headers=owner),
            422,
            "validation_error",
        )

    response = await client.post(cancel_path, json=reason, headers=owner)
    assert response.status_code == 200, response.text
    cancelled = response.json()
    assert cancelled["status"] == "cancelled"
    assert cancelled["cancellation_reason"] == "Changed my mind"
    assert cancelled["cancelled_at"].endswith("Z")
    assert cancelled["cancelled_by_user_id"] == str(owner_id)
    assert cancelled["items"] == created.json()["items"]
    assert cancelled["total"] == created.json()["total"]
    assert (await client.get(path, headers=owner)).json() == cancelled
    assert (
        await client.post(
            cancel_path, json={"reason": reason["reason"].strip()}, headers=owner
        )
    ).json() == cancelled
    assert_error(
        await client.post(
            cancel_path, json={"reason": "Another reason"}, headers=owner
        ),
        409,
        "invalid_order_state",
    )

    item_path = f"{path}/items/{cancelled['items'][0]['id']}"
    for method, url, mutation in [
        ("PUT", path, payload),
        ("POST", f"{path}/items", ITEM),
        ("PATCH", item_path, {"quantity": 4}),
        ("DELETE", item_path, None),
        ("DELETE", path, None),
    ]:
        assert_error(
            await client.request(method, url, json=mutation, headers=owner),
            409,
            "invalid_order_state",
        )


@pytest.mark.asyncio
async def test_openapi_describes_cancellation(client: AsyncClient) -> None:
    schema = (await client.get("/openapi.json")).json()
    operation = schema["paths"][f"{ORDERS}/{{order_id}}/cancel"]["post"]
    assert operation["operationId"] == "cancel_order"
    assert operation["security"]
    assert operation["requestBody"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/OrderCancelRequest")
    assert operation["responses"]["200"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/OrderResponse")
    assert {"401", "403", "404", "409", "422", "500"} <= operation["responses"].keys()
    assert (
        "cancelled_by_user_id"
        in schema["components"]["schemas"]["OrderResponse"]["properties"]
    )


@pytest.mark.asyncio
@pytest.mark.security
async def test_cancel_rejects_invalid_identity_and_state(
    client: AsyncClient, application: FastAPI, api_settings: APISettings
) -> None:
    identifier = await register(client, "cancel-auth@example.org")
    headers = await credentials(client, "cancel-auth@example.org")
    order = await client.post(ORDERS, json={"items": [ITEM]}, headers=headers)
    order_id = UUID(order.json()["id"])
    path = f"{order.headers['Location']}/cancel"
    body = {"reason": "Changed my mind"}
    now = utc_now()
    expired = jwt.encode(
        {
            "sub": str(identifier),
            "iat": now - timedelta(minutes=5),
            "exp": now - timedelta(minutes=1),
            "iss": api_settings.jwt_issuer,
            "aud": api_settings.jwt_audience,
        },
        api_settings.signing_key(),
        algorithm="HS256",
    )
    for token in ("invalid", expired):
        bad_headers = {"Authorization": f"Bearer {token}"}
        assert_error(
            await client.post(path, json=body, headers=bad_headers), 401, "unauthorized"
        )
    assert_error(
        await client.post(f"{ORDERS}/{uuid4()}/cancel", json=body, headers=headers),
        404,
        "not_found",
    )
    assert_error(
        await client.post(f"{ORDERS}/bad-id/cancel", json=body, headers=headers),
        422,
        "validation_error",
    )
    orders = OrderService(application.state.session_factory)
    orders.advance(order_id, OrderStatus.CONFIRMED)
    orders.advance(order_id, OrderStatus.PROCESSING)
    assert_error(
        await client.post(path, json=body, headers=headers), 409, "invalid_order_state"
    )
    UserService(application.state.session_factory).deactivate(identifier)
    assert_error(await client.post(path, json=body, headers=headers), 403, "forbidden")


@pytest.mark.asyncio
async def test_cancel_maps_persistence_failure(
    client: AsyncClient, application: FastAPI
) -> None:
    from unittest.mock import create_autospec

    from order_management.exceptions import PersistenceError

    identifier = await register(client, "cancel-db@example.org")
    headers = await credentials(client, "cancel-db@example.org")
    service = create_autospec(OrderService, instance=True, spec_set=True)
    service.cancel_order.side_effect = PersistenceError(
        "Could not complete the operation."
    )
    application.dependency_overrides[get_order_service] = lambda: service
    order_id = uuid4()
    reason = "Changed my mind"
    response = await client.post(
        f"{ORDERS}/{order_id}/cancel", json={"reason": reason}, headers=headers
    )
    assert_error(response, 503, "database_unavailable")
    service.cancel_order.assert_called_once_with(order_id, identifier, reason)


@pytest.mark.asyncio
@pytest.mark.security
async def test_inventory_ownership_partial_results_and_read_only(
    application: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    from asyncio import Event

    import httpx

    from order_management.inventory.models import InventoryCheckStatus

    seen: list[str] = []
    hold = Event()

    async def provider(request: httpx.Request) -> httpx.Response:
        product = request.url.path.rsplit("/", 1)[-1]
        seen.append(product)
        if product == "PROD-ERR":
            return httpx.Response(503)
        if product == "PROD-SLOW":
            await hold.wait()
        return httpx.Response(
            200,
            json={
                "product_id": product,
                "product_name": "Demo",
                "available_quantity": 3,
                "reserved_quantity": 50,
                "warehouse": "MX",
                "updated_at": "2026-01-15T12:00:00Z",
            },
        )

    from order_management.inventory.settings import InventorySettings

    settings = application.state.settings.model_copy(
        update={
            "inventory": InventorySettings(
                max_products_per_request=3,
                max_retry_attempts=1,
                total_timeout_seconds=0.1,
            )
        }
    )
    app = create_app(settings, inventory_transport=httpx.MockTransport(provider))
    caplog.set_level("INFO", logger="order_management.inventory.service")
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        await register(client, "inventory-owner@example.org")
        await register(client, "inventory-peer@example.org")
        owner = await credentials(client, "inventory-owner@example.org")
        peer = await credentials(client, "inventory-peer@example.org")

        payload = {
            "items": [
                {**ITEM, "quantity": 2},
                {**ITEM, "quantity": 2},
                {**ITEM, "product_id": "PROD-ERR"},
                {**ITEM, "product_id": "PROD-SLOW"},
            ]
        }
        created = await client.post(ORDERS, json=payload, headers=owner)
        path = created.headers["Location"]
        endpoint = f"{path}/inventory"
        assert_error(await client.get(endpoint), 401, "unauthorized")
        assert_error(
            await client.get(endpoint, headers={"Authorization": "Bearer invalid"}),
            401,
            "unauthorized",
        )
        assert_error(await client.get(endpoint, headers=peer), 404, "not_found")
        assert_error(
            await client.get(f"{ORDERS}/{uuid4()}/inventory", headers=owner),
            404,
            "not_found",
        )
        assert_error(
            await client.get(f"{ORDERS}/bad/inventory", headers=owner),
            422,
            "validation_error",
        )
        assert seen == []

        result = await client.get(endpoint, headers=owner)
        assert result.status_code == 200, result.text
        body = result.json()
        assert body["total_products"] == 3 and body["failed_products"] == 2
        assert body["insufficient_products"] == 1 and body["available_products"] == 0
        assert not body["verification_complete"] and not body["all_available"]
        assert [item["status"] for item in body["items"]] == [
            InventoryCheckStatus.INSUFFICIENT,
            InventoryCheckStatus.ERROR,
            InventoryCheckStatus.TIMEOUT,
        ]
        assert body["items"][0]["requested_quantity"] == 4
        assert len(seen) == 3
        assert result.headers["x-request-id"] in caplog.text
        assert (await client.get(path, headers=owner)).json() == created.json()
        schema = (await client.get("/openapi.json")).json()
        operation = schema["paths"][f"{ORDERS}/{{order_id}}/inventory"]["get"]
        assert operation["security"] and "504" in operation["responses"]

        for product, status, code in [
            ("PROD-ERR", 503, "inventory_unavailable"),
            ("PROD-SLOW", 504, "inventory_deadline"),
        ]:
            order = await client.post(
                ORDERS, json={"items": [{**ITEM, "product_id": product}]}, headers=owner
            )
            assert_error(
                await client.get(
                    f"{order.headers['Location']}/inventory", headers=owner
                ),
                status,
                code,
            )
        order = await client.post(
            ORDERS,
            json={"items": [{**ITEM, "product_id": f"OVER-{i}"} for i in range(4)]},
            headers=owner,
        )
        seen.clear()
        assert_error(
            await client.get(f"{order.headers['Location']}/inventory", headers=owner),
            422,
            "invalid_inventory_batch",
        )
        assert seen == []
