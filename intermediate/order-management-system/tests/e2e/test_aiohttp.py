"""Exercise the login and order workflow over real HTTP with aiohttp."""

import asyncio
import socket
from pathlib import Path

import httpx
import pytest
from aiohttp import ClientSession
from alembic.command import upgrade
from alembic.config import Config
from uvicorn import Config as ServerConfig
from uvicorn import Server

from order_management.api.app import create_app
from order_management.api_settings import APISettings

pytestmark = [pytest.mark.e2e, pytest.mark.slow, pytest.mark.regression]


@pytest.mark.http_socket
@pytest.mark.asyncio
async def test_aiohttp_order_workflow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'http.db'}")
    monkeypatch.setenv("JWT_SECRET_KEY", "fixture-only.key.for.aiohttp.0123456789")
    upgrade(Config("alembic.ini"), "head")

    app = create_app(
        APISettings(app_env="test"),
        inventory_transport=httpx.MockTransport(fake_stock),
    )
    server = Server(ServerConfig(app, loop="asyncio", lifespan="on", access_log=False))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        task = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(10):
                while not server.started:
                    if task.done():
                        task.result()
                        pytest.fail("Uvicorn exited before serving requests.")
                    await asyncio.sleep(0.01)
                async with ClientSession(base_url=f"http://127.0.0.1:{port}") as client:
                    async with client.get("/health/ready") as response:
                        assert response.status == 200
                    await exercise_orders(client)
        finally:
            server.should_exit = True
            await asyncio.wait_for(task, timeout=10)


async def fake_stock(request: httpx.Request) -> httpx.Response:
    product = request.url.path.rsplit("/", 1)[-1]
    if product == "ERR":
        return httpx.Response(503)
    if product == "SLOW":
        raise httpx.ReadTimeout("fixture timeout", request=request)
    return httpx.Response(
        200,
        json={
            "product_id": product,
            "product_name": "Fixture",
            "warehouse": "A",
            "available_quantity": 1 if product == "LOW" else 20,
            "reserved_quantity": 5,
            "updated_at": "2026-01-15T12:00:00Z",
        },
    )


async def account(client: ClientSession, email: str) -> dict[str, str]:
    password = "fixture password phrase"
    async with client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "first_name": "HTTP",
            "last_name": "Test",
            "password": password,
        },
    ) as response:
        assert response.status == 201, await response.text()
    async with client.post(
        "/api/v1/auth/login", data={"username": email, "password": password}
    ) as response:
        assert response.status == 200, await response.text()
        token = (await response.json())["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def exercise_orders(client: ClientSession) -> None:
    headers = await account(client, "http@example.org")
    peer = await account(client, "http-peer@example.org")
    payload = {
        "currency": "MXN",
        "items": [
            {
                "product_id": "X",
                "product_name": "Book",
                "quantity": 2,
                "unit_price": "5.35",
            }
        ],
    }
    async with client.post("/api/v1/orders", headers=headers, json=payload) as response:
        assert response.status == 201, await response.text()
        order = await response.json()
        assert order["total"] == "10.70"
        location = response.headers["Location"]
    async with client.get(location, headers=headers) as response:
        assert response.status == 200 and await response.json() == order

    await exercise_inventory(client, headers, peer)

    reason = {"reason": " Customer changed their mind "}
    async with client.post(f"{location}/cancel", headers=peer, json=reason) as response:
        assert response.status == 404
    async with client.post(
        f"{location}/cancel", headers=headers, json=reason
    ) as response:
        assert response.status == 200
        cancelled = await response.json()
        assert cancelled["status"] == "cancelled"
        assert (
            cancelled["items"] == order["items"]
            and cancelled["total"] == order["total"]
        )
    async with client.get(location, headers=headers) as response:
        assert response.status == 200 and await response.json() == cancelled
    async with client.get(f"{location}/inventory", headers=headers) as response:
        assert response.status == 200
        stock = await response.json()
        assert stock["all_available"] and stock["verification_complete"]

    async with client.post(
        f"{location}/cancel", headers=headers, json=reason
    ) as response:
        assert response.status == 200 and await response.json() == cancelled
    async with client.put(location, headers=headers, json=payload) as response:
        assert response.status == 409
    async with client.delete(location, headers=headers) as response:
        assert response.status == 409

    async with client.post("/api/v1/orders", headers=headers, json=payload) as response:
        assert response.status == 201
        pending_location = response.headers["Location"]
    async with client.delete(pending_location, headers=headers) as response:
        assert response.status == 204
        assert await response.read() == b""


async def exercise_inventory(
    client: ClientSession, owner: dict[str, str], peer: dict[str, str]
) -> None:
    payload = {
        "items": [
            {
                "product_id": product,
                "product_name": "Product",
                "quantity": 2,
                "unit_price": "4.25",
            }
            for product in ("OK", "LOW", "ERR", "SLOW")
        ],
    }
    async with client.post("/api/v1/orders", headers=owner, json=payload) as response:
        assert response.status == 201
        order = await response.json()
        location = response.headers["Location"]
    async with client.get(f"{location}/inventory", headers=peer) as response:
        assert response.status == 404
    async with client.get(f"{location}/inventory", headers=owner) as response:
        assert response.status == 200
        stock = await response.json()
        assert [item["status"] for item in stock["items"]] == [
            "available",
            "insufficient",
            "error",
            "timeout",
        ]
        assert stock["verification_complete"] is False
    async with client.get(location, headers=owner) as response:
        assert response.status == 200 and await response.json() == order
