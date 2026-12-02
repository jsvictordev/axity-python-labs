import asyncio
from datetime import UTC, datetime
from threading import get_ident

import httpx
import pytest
from pydantic import ValidationError

from order_management.inventory.clients import (
    open_async_inventory_client,
    open_inventory_client,
)
from order_management.inventory.fetch import (
    AsyncInventoryFetcher,
    RequestMetrics,
    RetryPolicy,
    fetch_sync,
)
from order_management.inventory.models import InventoryCheckStatus as Status
from order_management.inventory.models import (
    InventoryError,
    InventoryLimitError,
    InventoryRequest,
    group_items,
)
from order_management.inventory.settings import InventorySettings

pytestmark = pytest.mark.unit


def response(request: httpx.Request, available: int = 4) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "product_id": request.url.path.rsplit("/", 1)[-1],
            "product_name": "Name",
            "available_quantity": available,
            "reserved_quantity": 200,
            "warehouse": "MX",
            "updated_at": "2026-01-15T12:00:00Z",
        },
    )


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"provider_base_url": "http://account:secret@localhost"}, "credentials"),
        ({"provider_base_url": "http://localhost?a=b"}, "query"),
        ({"provider_base_url": "http://localhost/#here"}, "fragment"),
        ({"provider_base_url": "http://provider.example"}, "HTTPS"),
        ({"max_concurrency": 12}, "pool"),
        ({"max_keepalive_connections": 12}, "pool"),
        ({"total_timeout_seconds": 0}, "greater"),
        ({"max_retry_attempts": 6}, "less"),
    ],
)
def test_invalid_settings(values: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        InventorySettings.model_validate(values)


def test_group_preserves_first_occurrence_and_limits() -> None:
    items = (
        InventoryRequest(" X ", 2),
        InventoryRequest("Y", 1),
        InventoryRequest("X", 3),
    )
    assert group_items(items, 2) == (InventoryRequest("X", 5), InventoryRequest("Y", 1))
    with pytest.raises(InventoryLimitError, match="limit"):
        group_items(items, 1)
    for item in (InventoryRequest("../other", 1), InventoryRequest("OK", 0)):
        with pytest.raises(InventoryLimitError):
            group_items((item,), 2)


@pytest.mark.parametrize("workers", [1, 2])
@pytest.mark.concurrency
def test_sync_uses_same_order_and_sums_duplicates(workers: int) -> None:
    metrics = RequestMetrics()
    items = (
        InventoryRequest("B", 1),
        InventoryRequest("A", 5),
        InventoryRequest("B", 2),
    )
    with open_inventory_client(
        InventorySettings(), httpx.MockTransport(response)
    ) as client:
        with pytest.raises(ValueError):
            fetch_sync(items, client, workers=0)
        result = fetch_sync(items, client, workers=workers, metrics=metrics)
    assert [item.product_id for item in result] == ["B", "A"]
    assert [item.status for item in result] == [Status.AVAILABLE, Status.INSUFFICIENT]
    assert metrics.attempts == metrics.succeeded == 2
    assert metrics.active == 0 and 1 <= metrics.peak <= workers


@pytest.mark.parametrize(
    ("outcome", "status", "code"),
    [
        (404, Status.NOT_FOUND, "product_not_found"),
        (429, Status.ERROR, "http_429"),
        (500, Status.ERROR, "http_500"),
        (502, Status.ERROR, "http_502"),
        (503, Status.ERROR, "http_503"),
        (504, Status.ERROR, "http_504"),
        (302, Status.ERROR, "http_302"),
        (b"{", Status.ERROR, "invalid_json"),
        (b"{}", Status.ERROR, "invalid_schema"),
        (b"x" * 32769, Status.ERROR, "response_too_large"),
        (httpx.ConnectTimeout, Status.TIMEOUT, "ConnectTimeout"),
        (httpx.ReadTimeout, Status.TIMEOUT, "ReadTimeout"),
        (httpx.WriteTimeout, Status.TIMEOUT, "WriteTimeout"),
        (httpx.PoolTimeout, Status.TIMEOUT, "PoolTimeout"),
        (httpx.ConnectError, Status.ERROR, "ConnectError"),
        (httpx.ReadError, Status.ERROR, "ReadError"),
        (httpx.RemoteProtocolError, Status.ERROR, "transport_error"),
    ],
)
@pytest.mark.asyncio
async def test_classification_same_for_both_clients(
    outcome: int | bytes | type[httpx.RequestError], status: Status, code: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if isinstance(outcome, type):
            raise outcome("test exception", request=request)
        if isinstance(outcome, int):
            return httpx.Response(outcome)
        return httpx.Response(200, content=outcome)

    settings = InventorySettings(max_retry_attempts=1)
    items = (InventoryRequest("P", 1),)
    with open_inventory_client(settings, httpx.MockTransport(handler)) as client:
        sync = fetch_sync(items, client)[0]
    async with open_async_inventory_client(
        settings, httpx.MockTransport(handler)
    ) as client_async:
        asynchronous = (await AsyncInventoryFetcher(client_async).fetch(items))[0]
    for item in (sync, asynchronous):
        assert item.status is status and item.error_code == code
        assert item.available_quantity is None


def test_provider_product_mismatch_and_sync_retry() -> None:
    waits: list[float] = []
    attempt = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempt
        attempt += 1
        if attempt == 1:
            return httpx.Response(429, headers={"Retry-After": "2"})
        return response(httpx.Request("GET", "http://test/wrong"))

    transport = httpx.MockTransport(handler)
    with open_inventory_client(InventorySettings(), transport) as client:
        result = fetch_sync(
            (InventoryRequest("P", 1),),
            client,
            policy=RetryPolicy(sync_sleep=waits.append),
        )
    assert result[0].error_code == "product_mismatch"
    assert waits == [2]


def test_retry_policy_respects_budget_and_dates() -> None:
    policy = RetryPolicy(wall_clock=lambda: datetime(2026, 1, 1, tzinfo=UTC))
    error = InventoryError(
        Status.ERROR, "http_503", True, "Thu, 01 Jan 2026 00:00:02 GMT"
    )
    assert policy.delay(error, 1, 2, 3) == 2
    assert policy.delay(error, 1, 2, 2) is None
    assert policy.delay(error, 2, 2, 10) is None
    malformed = InventoryError(Status.ERROR, "http_503", True, "wrong")
    assert policy.delay(malformed, 1, 2, 3) == 0.1


@pytest.mark.asyncio
@pytest.mark.concurrency
async def test_async_releases_permit_during_retry() -> None:
    sleeping = asyncio.Event()
    second_finished = asyncio.Event()
    count = 0

    async def backoff(delay: float) -> None:
        assert delay == 0.1
        sleeping.set()
        await second_finished.wait()

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal count
        if request.url.path.endswith("/A"):
            count += 1
            if count == 1:
                return httpx.Response(503)
        else:
            second_finished.set()
        return response(request)

    async with open_async_inventory_client(
        InventorySettings(max_concurrency=1),
        httpx.MockTransport(handler),
    ) as client:
        fetcher = AsyncInventoryFetcher(client, RetryPolicy(async_sleep=backoff))
        results = await fetcher.fetch(
            (InventoryRequest("A", 1), InventoryRequest("B", 1))
        )
    assert sleeping.is_set() and count == 2
    assert [item.status for item in results] == [Status.AVAILABLE, Status.AVAILABLE]


@pytest.mark.asyncio
@pytest.mark.concurrency
async def test_shared_semaphore_bounds_two_batches_and_preserves_order() -> None:
    both_active = asyncio.Event()
    release = asyncio.Event()
    active = peak = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal active, peak
        active += 1
        peak = max(active, peak)
        if active == 2:
            both_active.set()
        try:
            await release.wait()
            return response(request)
        finally:
            active -= 1

    async with open_async_inventory_client(
        InventorySettings(max_concurrency=2), httpx.MockTransport(handler)
    ) as client:
        fetcher = AsyncInventoryFetcher(client)
        first = asyncio.create_task(
            fetcher.fetch((InventoryRequest("Z", 1), InventoryRequest("A", 1)))
        )
        second = asyncio.create_task(
            fetcher.fetch((InventoryRequest("B", 1), InventoryRequest("C", 1)))
        )
        try:
            await asyncio.wait_for(both_active.wait(), 2)
        finally:
            release.set()
            first_result, second_result = await asyncio.gather(first, second)
    assert peak == 2 and active == 0
    assert [item.product_id for item in first_result] == ["Z", "A"]
    assert [item.product_id for item in second_result] == ["B", "C"]


@pytest.mark.asyncio
@pytest.mark.concurrency
async def test_deadline_preserves_partial_results_and_cancel_propagates() -> None:
    entered = asyncio.Event()
    exited = asyncio.Event()
    hold = asyncio.Event()

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/SLOW"):
            entered.set()
            try:
                await hold.wait()
            finally:
                exited.set()
        return response(request)

    items = (InventoryRequest("FAST", 1), InventoryRequest("SLOW", 1))
    settings = InventorySettings(total_timeout_seconds=0.1, max_concurrency=1)
    async with open_async_inventory_client(
        settings, httpx.MockTransport(handler)
    ) as client:
        fetcher = AsyncInventoryFetcher(client)
        result = await fetcher.fetch(items)
        assert result[0].status is Status.AVAILABLE
        assert result[1].error_code == "batch_deadline"
        assert exited.is_set()
        entered.clear()
        exited.clear()
        task = asyncio.create_task(fetcher.fetch(items))
        await asyncio.wait_for(entered.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert exited.is_set()
        assert (await fetcher.fetch((items[0],)))[0].status is Status.AVAILABLE


def test_threaded_strategy_can_use_a_single_worker() -> None:
    caller = get_ident()

    def handler(request: httpx.Request) -> httpx.Response:
        assert get_ident() != caller
        return response(request)

    with open_inventory_client(
        InventorySettings(), httpx.MockTransport(handler)
    ) as client:
        result = fetch_sync((InventoryRequest("ONE", 1),), client, threaded=True)
    assert result[0].status is Status.AVAILABLE
