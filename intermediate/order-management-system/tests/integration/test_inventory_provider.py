import os

import pytest
from pydantic import HttpUrl

from order_management.inventory.clients import open_async_inventory_client
from order_management.inventory.fetch import AsyncInventoryFetcher, RequestMetrics
from order_management.inventory.models import InventoryCheckStatus as Status
from order_management.inventory.models import InventoryRequest
from order_management.inventory.settings import InventorySettings
from order_management.performance_provider import local_provider

pytestmark = pytest.mark.integration


@pytest.mark.http_socket
@pytest.mark.asyncio
async def test_real_read_timeout() -> None:
    with local_provider(latency=0.1) as url:
        settings = InventorySettings(
            provider_base_url=url,
            read_timeout_seconds=0.02,
            max_retry_attempts=1,
            total_timeout_seconds=1,
        )
        async with open_async_inventory_client(settings) as client:
            result = await AsyncInventoryFetcher(client).fetch(
                (InventoryRequest("SLOW", 1),)
            )
    assert result[0].status is Status.TIMEOUT and result[0].error_code == "ReadTimeout"


@pytest.mark.smocker
@pytest.mark.asyncio
async def test_smocker_inventory_contract() -> None:
    url = os.environ.get("OMS_TEST_SMOCKER_URL")
    if url is None:
        if os.environ.get("REQUIRE_SMOCKER") == "1":
            pytest.fail("Set OMS_TEST_SMOCKER_URL to the configured loopback instance.")
        pytest.skip("A registered Smocker instance is optional outside CI.")
    parsed = HttpUrl(url)
    assert parsed.host in {"localhost", "127.0.0.1", "[::1]"}
    metrics = RequestMetrics()
    settings = InventorySettings(
        provider_base_url=parsed,
        read_timeout_seconds=0.5,
        max_concurrency=3,
        max_retry_attempts=1,
        total_timeout_seconds=3,
    )
    async with open_async_inventory_client(settings) as client:
        result = await AsyncInventoryFetcher(client).fetch(
            tuple(InventoryRequest(f"PROD-{i:03}", 5) for i in range(1, 11)),
            metrics=metrics,
        )
    assert [item.status for item in result] == [
        Status.AVAILABLE,
        Status.INSUFFICIENT,
        Status.INSUFFICIENT,
        Status.AVAILABLE,
        Status.NOT_FOUND,
        Status.ERROR,
        Status.ERROR,
        Status.TIMEOUT,
        Status.AVAILABLE,
        Status.ERROR,
    ]
    assert result[0].available_quantity == 150
    assert result[7].error_code == "ReadTimeout"
    assert result[9].error_code == "http_429"
    assert metrics.peak == 3
