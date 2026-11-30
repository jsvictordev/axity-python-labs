"""Validate REST contracts and iterate across bounded numbered pages."""

import asyncio
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, DecimalException

from .client import AsyncResilientHttpClient, ResilientHttpClient
from .errors import ApiError, ResponseValidationError

PRODUCTS = "/api/v1/products"


def product_id(value: str) -> str:
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,63}", value):
        raise ResponseValidationError("Invalid product identifier.")
    return value


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise ResponseValidationError("Expected a JSON object.")
    return value


def _text(data: dict[str, object], key: str) -> str:
    value = data.get(key)
    if isinstance(value, str) and value.strip():
        return value
    raise ResponseValidationError(f"Invalid text field: {key}.")


def _integer(data: dict[str, object], key: str, minimum: int = 0) -> int:
    value = data.get(key)
    if not isinstance(value, bool) and isinstance(value, int) and value >= minimum:
        return value
    raise ResponseValidationError(f"Invalid integer field: {key}.")


@dataclass(frozen=True, slots=True)
class Product:
    id: str
    name: str
    price: Decimal
    currency: str


@dataclass(frozen=True, slots=True)
class Inventory:
    product_id: str
    available: int
    reserved: int
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class ProductPage:
    items: tuple[Product, ...]
    page: int
    page_size: int
    total_pages: int


def parse_product(value: object) -> Product:
    row = _object(value)
    try:
        amount = Decimal(_text(row, "price"))
    except DecimalException as error:
        raise ResponseValidationError("Invalid product price.") from error
    if not amount.is_finite() or amount < 0:
        raise ResponseValidationError("Product price must be finite and nonnegative.")
    currency = _text(row, "currency")
    if currency not in {"MXN", "USD", "EUR"}:
        raise ResponseValidationError("Unknown product currency.")
    return Product(product_id(_text(row, "id")), _text(row, "name"), amount, currency)


def _matching_product(value: object, expected: str) -> Product:
    product = parse_product(value)
    if product.id != expected:
        raise ResponseValidationError("Response product ID differs from request.")
    return product


class ProductService:
    def __init__(self, client: ResilientHttpClient):
        self.client = client

    def get_product(self, identifier: str) -> Product:
        return _matching_product(
            self.client.get_json(f"{PRODUCTS}/{product_id(identifier)}"), identifier
        )

    def list_products(self, page: int = 1, page_size: int = 10) -> ProductPage:
        if not 1 <= page_size <= 100 or page < 1:
            raise ResponseValidationError("Invalid requested page or page size.")
        data = _object(
            self.client.get_json(
                PRODUCTS, params={"page": page, "page_size": page_size}
            )
        )
        items = data.get("items")
        current = _integer(data, "page", 1)
        size = _integer(data, "page_size", 1)
        total = _integer(data, "total_pages")
        if (
            not isinstance(items, list)
            or current != page
            or size != page_size
            or len(items) > size
            or (total == 0 and (items or page != 1))
            or (total > 0 and (page > total or (not items and page < total)))
        ):
            raise ResponseValidationError("Inconsistent pagination metadata.")
        return ProductPage(
            tuple(parse_product(item) for item in items), current, size, total
        )

    def iter_products(
        self, page_size: int = 10, max_pages: int = 100
    ) -> Iterator[Product]:
        if max_pages < 1:
            raise ResponseValidationError("Page limit must be positive.")
        expected: int | None = None
        for number in range(1, max_pages + 1):
            page = self.list_products(number, page_size)
            if page.total_pages > max_pages or (
                expected is not None and page.total_pages != expected
            ):
                raise ResponseValidationError(
                    "Page count exceeds the limit or changed during traversal."
                )
            expected = page.total_pages
            yield from page.items
            if number >= expected:
                return


class InventoryService:
    def __init__(self, client: ResilientHttpClient):
        self.client = client

    def get_inventory(self, identifier: str) -> Inventory:
        data = _object(
            self.client.get_json(f"/api/v1/inventory/{product_id(identifier)}")
        )
        if _text(data, "product_id") != identifier:
            raise ResponseValidationError("Inventory ID differs from request.")
        try:
            updated = datetime.fromisoformat(_text(data, "updated_at"))
            if updated.utcoffset() is None:
                raise ValueError
            stamp = updated.astimezone(UTC)
        except (ValueError, OverflowError) as error:
            raise ResponseValidationError(
                "Inventory timestamp must include a valid offset."
            ) from error
        return Inventory(
            identifier, _integer(data, "available"), _integer(data, "reserved"), stamp
        )


type ProductOutcome = Product | ApiError


async def products_concurrently(
    client: AsyncResilientHttpClient,
    identifiers: Sequence[str],
    *,
    concurrency: int,
) -> list[ProductOutcome]:
    """Run bounded workers, preserve input order and report per-item API errors."""
    if concurrency < 1:
        raise ValueError("Concurrency must be positive.")
    semaphore = asyncio.Semaphore(concurrency)
    pending = iter(enumerate(identifiers))
    results: dict[int, ProductOutcome] = {}

    async def worker() -> None:
        for index, identifier in pending:
            async with semaphore:
                try:
                    data = await client.get_json(f"{PRODUCTS}/{product_id(identifier)}")
                    results[index] = _matching_product(data, identifier)
                except ApiError as error:
                    results[index] = error

    async with asyncio.TaskGroup() as group:
        for _ in range(min(concurrency, len(identifiers))):
            group.create_task(worker())
    return [results[index] for index in range(len(identifiers))]
