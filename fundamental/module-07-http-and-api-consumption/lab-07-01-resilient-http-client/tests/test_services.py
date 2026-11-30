import asyncio
import json
from datetime import UTC
from decimal import Decimal

import httpx
import pytest

from lab_07_01_resilient_http_client.client import (
    AsyncResilientHttpClient,
    ResilientHttpClient,
)
from lab_07_01_resilient_http_client.config import Settings
from lab_07_01_resilient_http_client.errors import NotFound, ResponseValidationError
from lab_07_01_resilient_http_client.services import (
    InventoryService,
    Product,
    ProductService,
    parse_product,
    products_concurrently,
)

PRODUCT = {"id": "PROD-001", "name": "Keyboard", "price": "100.00", "currency": "MXN"}


@pytest.mark.parametrize(
    "row",
    [
        None,
        {"id": 2},
        PRODUCT | {"id": "?"},
        PRODUCT | {"price": "bad"},
        PRODUCT | {"price": "NaN"},
        PRODUCT | {"price": "-1"},
        PRODUCT | {"currency": "GBP"},
        PRODUCT | {"name": " "},
    ],
)
def test_product_contract(row: object) -> None:
    with pytest.raises(ResponseValidationError):
        parse_product(row)


def test_product_and_inventory() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if "inventory" in request.url.path:
            return httpx.Response(
                200,
                json={
                    "product_id": "PROD-001",
                    "available": 10,
                    "reserved": 2,
                    "updated_at": "2026-01-15T11:00:00-06:00",
                },
            )
        return httpx.Response(200, json=PRODUCT)

    with ResilientHttpClient(
        Settings(), transport=httpx.MockTransport(handle)
    ) as client:
        item = ProductService(client).get_product("PROD-001")
        inventory = InventoryService(client).get_inventory("PROD-001")
        with pytest.raises(ResponseValidationError, match="differs"):
            ProductService(client).get_product("OTHER")
    assert item.price == Decimal("100.00")
    assert (inventory.available, inventory.reserved, inventory.updated_at.hour) == (
        10,
        2,
        17,
    )
    assert inventory.updated_at.tzinfo is UTC


@pytest.mark.parametrize(
    "change",
    [
        {"product_id": "OTHER"},
        {"available": True},
        {"reserved": -1},
        {"updated_at": "2026-01-15T11:00:00"},
    ],
)
def test_inventory_rejects_inconsistent_data(change: dict[str, object]) -> None:
    body = {
        "product_id": "PROD-001",
        "available": 10,
        "reserved": 0,
        "updated_at": "2026-01-15T11:00:00Z",
    } | change
    with (
        ResilientHttpClient(
            Settings(),
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body)),
        ) as client,
        pytest.raises(ResponseValidationError),
    ):
        InventoryService(client).get_inventory("PROD-001")


def test_pagination_is_lazy_and_bounded() -> None:
    trail: list[int] = []

    def handle(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        trail.append(page)
        return httpx.Response(
            200,
            json={
                "items": [PRODUCT | {"id": f"PROD-00{page}"}],
                "page": page,
                "page_size": 1,
                "total_pages": 2,
            },
        )

    with ResilientHttpClient(
        Settings(), transport=httpx.MockTransport(handle)
    ) as client:
        service = ProductService(client)
        stream = service.iter_products(page_size=1)
        assert trail == []
        assert next(stream).id == "PROD-001" and trail == [1]
        assert [item.id for item in stream] == ["PROD-002"] and trail == [1, 2]
        with pytest.raises(ResponseValidationError, match="limit"):
            list(service.iter_products(page_size=1, max_pages=1))
        with pytest.raises(ResponseValidationError, match="positive"):
            list(service.iter_products(max_pages=0))
        with pytest.raises(ResponseValidationError, match="requested"):
            service.list_products(page=0)


@pytest.mark.parametrize(
    "changes",
    [
        {"items": None},
        {"page": 2},
        {"page_size": 5},
        {"total_pages": 0},
        {"total_pages": -1},
        {"total_pages": 2, "items": []},
    ],
)
def test_invalid_page_metadata(changes: dict[str, object]) -> None:
    body = {"items": [PRODUCT], "page": 1, "page_size": 10, "total_pages": 1} | changes
    with (
        ResilientHttpClient(
            Settings(),
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body)),
        ) as client,
        pytest.raises(ResponseValidationError),
    ):
        ProductService(client).list_products()


def test_empty_page() -> None:
    page = {"items": [], "page": 1, "page_size": 10, "total_pages": 0}
    with ResilientHttpClient(
        Settings(),
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=page)),
    ) as client:
        assert list(ProductService(client).iter_products()) == []


@pytest.mark.asyncio
async def test_concurrency_is_bounded_with_partial_errors() -> None:
    active = peak = 0

    async def handle(request: httpx.Request) -> httpx.Response:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0)
        active -= 1
        identifier = request.url.path.rsplit("/", 1)[-1]
        if identifier == "UNKNOWN":
            return httpx.Response(404)
        return httpx.Response(
            200,
            content=json.dumps(PRODUCT | {"id": identifier}),
            headers={"Content-Type": "application/json"},
        )

    async with AsyncResilientHttpClient(
        Settings(), transport=httpx.MockTransport(handle)
    ) as client:
        results = await products_concurrently(
            client, ["PROD-001", "UNKNOWN", "PROD-002"], concurrency=2
        )
        assert isinstance(results[0], Product) and isinstance(results[1], NotFound)
        assert isinstance(results[2], Product) and results[2].id == "PROD-002"
        assert peak == 2
        with pytest.raises(ValueError):
            await products_concurrently(client, [], concurrency=0)
