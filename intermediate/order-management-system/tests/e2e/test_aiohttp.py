"""Exercise the login and order workflow over real HTTP with aiohttp."""

import asyncio
import socket
from pathlib import Path

import pytest
from aiohttp import ClientSession
from alembic.command import upgrade
from alembic.config import Config
from uvicorn import Config as ServerConfig
from uvicorn import Server

from order_management.api.app import create_app
from order_management.api_settings import APISettings


@pytest.mark.http_socket
@pytest.mark.asyncio
async def test_aiohttp_order_workflow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'http.db'}")
    monkeypatch.setenv("JWT_SECRET_KEY", "fixture-only.key.for.aiohttp.0123456789")
    upgrade(Config("alembic.ini"), "head")

    app = create_app(APISettings(app_env="test"))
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
                    email = "http@example.org"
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
                        "/api/v1/auth/login",
                        data={"username": email, "password": password},
                    ) as response:
                        assert response.status == 200, await response.text()
                        token = (await response.json())["access_token"]
                    headers = {"Authorization": f"Bearer {token}"}
                    async with client.post(
                        "/api/v1/orders",
                        headers=headers,
                        json={
                            "items": [
                                {
                                    "product_id": "X",
                                    "product_name": "Book",
                                    "quantity": 2,
                                    "unit_price": "5.35",
                                }
                            ]
                        },
                    ) as response:
                        assert response.status == 201, await response.text()
                        assert (await response.json())["total"] == "10.70"
                        location = response.headers["Location"]
                    async with client.delete(location, headers=headers) as response:
                        assert response.status == 204
                        assert await response.read() == b""
        finally:
            server.should_exit = True
            await asyncio.wait_for(task, timeout=10)
