"""Reusable HTTP clients and provider response translation."""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from time import monotonic

import httpx
from pydantic import ValidationError

from .models import InventoryCheckStatus as Status
from .models import InventoryError, InventoryResponse
from .settings import InventorySettings

MAX_RESPONSE_BYTES = 32_768
RETRY_STATUSES = {429, 500, 502, 503, 504}
type Outcome = InventoryResponse | InventoryError


def _status_error(response: httpx.Response) -> InventoryError | None:
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError:
        status = response.status_code
        if status == 404:
            return InventoryError(Status.NOT_FOUND, "product_not_found")
        return InventoryError(
            Status.ERROR,
            f"http_{status}",
            status in RETRY_STATUSES,
            response.headers.get("retry-after"),
        )
    return None


def _decode(product_id: str, content: bytearray) -> Outcome:
    try:
        data = InventoryResponse.model_validate_json(content)
    except ValidationError as error:
        reason = error.errors(include_input=False, include_context=False)[0]["type"]
        return InventoryError(
            Status.ERROR,
            "invalid_json" if reason == "json_invalid" else "invalid_schema",
        )
    if data.product_id != product_id:
        return InventoryError(Status.ERROR, "product_mismatch")
    return data


def _transport_error(error: httpx.RequestError) -> InventoryError:
    if isinstance(error, httpx.TimeoutException):
        return InventoryError(Status.TIMEOUT, type(error).__name__, True)
    if isinstance(error, (httpx.ConnectError, httpx.ReadError)):
        return InventoryError(Status.ERROR, type(error).__name__, True)
    return InventoryError(Status.ERROR, "transport_error")


class InventoryClient:
    def __init__(self, client: httpx.Client, settings: InventorySettings):
        self.client = client
        self.settings = settings

    def get_inventory(self, product_id: str, remaining: float) -> Outcome:
        deadline = monotonic() + remaining
        try:
            with self.client.stream(
                "GET",
                f"api/v1/inventory/{product_id}",
                timeout=self.settings.timeout(remaining),
            ) as response:
                if error := _status_error(response):
                    return error
                body = bytearray()
                for chunk in response.iter_bytes(chunk_size=8192):
                    if monotonic() >= deadline:
                        return InventoryError(Status.TIMEOUT, "batch_deadline")
                    body.extend(chunk)
                    if len(body) > MAX_RESPONSE_BYTES:
                        return InventoryError(Status.ERROR, "response_too_large")
                return _decode(product_id, body)
        except httpx.RequestError as error:
            return _transport_error(error)


class AsyncInventoryClient:
    def __init__(self, client: httpx.AsyncClient, settings: InventorySettings):
        self.client = client
        self.settings = settings

    async def get_inventory(self, product_id: str, remaining: float) -> Outcome:
        try:
            async with self.client.stream(
                "GET",
                f"api/v1/inventory/{product_id}",
                timeout=self.settings.timeout(remaining),
            ) as response:
                if error := _status_error(response):
                    return error
                body = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=8192):
                    body.extend(chunk)
                    if len(body) > MAX_RESPONSE_BYTES:
                        return InventoryError(Status.ERROR, "response_too_large")
                return _decode(product_id, body)
        except httpx.RequestError as error:
            return _transport_error(error)


@contextmanager
def open_inventory_client(
    settings: InventorySettings, transport: httpx.BaseTransport | None = None
) -> Iterator[InventoryClient]:
    with httpx.Client(
        base_url=str(settings.provider_base_url),
        limits=settings.limits(),
        transport=transport,
        trust_env=False,
    ) as client:
        yield InventoryClient(client, settings)


@asynccontextmanager
async def open_async_inventory_client(
    settings: InventorySettings, transport: httpx.AsyncBaseTransport | None = None
) -> AsyncIterator[AsyncInventoryClient]:
    async with httpx.AsyncClient(
        base_url=str(settings.provider_base_url),
        limits=settings.limits(),
        transport=transport,
        trust_env=False,
    ) as client:
        yield AsyncInventoryClient(client, settings)
