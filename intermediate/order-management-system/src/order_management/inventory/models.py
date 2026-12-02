"""Typed snapshots and public contract for inventory checks."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from re import fullmatch
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from ..exceptions import OrderManagementError


class InventoryLimitError(OrderManagementError):
    """The stored order exceeds the provider fan-out limit."""


class InventoryUnavailableError(OrderManagementError):
    """No item could be verified due to provider failures."""


class InventoryDeadlineError(OrderManagementError):
    """The entire batch exceeded its time budget without useful results."""


class InventoryCheckStatus(StrEnum):
    AVAILABLE = "available"
    INSUFFICIENT = "insufficient"
    NOT_FOUND = "not_found"
    TIMEOUT = "timeout"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class InventoryRequest:
    product_id: str
    requested_quantity: int


class InventoryResponse(BaseModel):
    model_config = ConfigDict(strict=True)

    product_id: str = Field(min_length=1, max_length=64)
    product_name: str = Field(min_length=1, max_length=200)
    available_quantity: int = Field(ge=0)
    reserved_quantity: int = Field(ge=0)
    warehouse: str = Field(min_length=1, max_length=100)
    updated_at: AwareDatetime


@dataclass(frozen=True, slots=True)
class InventoryError:
    status: InventoryCheckStatus
    code: str
    retryable: bool = False
    retry_after: str | None = None


class InventoryItemResult(BaseModel):
    product_id: str
    requested_quantity: int
    available_quantity: int | None = Field(default=None, examples=[150, None])
    status: InventoryCheckStatus
    duration_ms: float
    error_code: str | None = None


class InventoryCheckResult(BaseModel):
    order_id: UUID
    checked_at: datetime
    total_products: int
    available_products: int
    insufficient_products: int
    failed_products: int
    all_available: bool
    verification_complete: bool = Field(examples=[True, False])
    duration_ms: float
    items: list[InventoryItemResult]


def group_items(
    items: Iterable[InventoryRequest], limit: int
) -> tuple[InventoryRequest, ...]:
    quantities: dict[str, int] = {}
    for item in items:
        identifier = item.product_id.strip()
        if not fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", identifier):
            raise InventoryLimitError(
                "Order has an invalid inventory product identifier."
            )
        if type(item.requested_quantity) is not int or item.requested_quantity < 1:
            raise InventoryLimitError("Inventory quantities must be positive integers.")
        quantities[identifier] = quantities.get(identifier, 0) + item.requested_quantity
        if len(quantities) > limit:
            raise InventoryLimitError("Order exceeds the inventory product limit.")
    return tuple(
        InventoryRequest(identifier, count) for identifier, count in quantities.items()
    )
