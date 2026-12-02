"""Read owned order snapshots before any external I/O."""

import asyncio
import logging
from time import monotonic
from uuid import UUID

from ..database import utc_now
from ..services import OrderService
from .fetch import AsyncInventoryFetcher, RequestMetrics
from .models import (
    InventoryCheckResult,
    InventoryCheckStatus,
    InventoryDeadlineError,
    InventoryRequest,
    InventoryUnavailableError,
)

logger = logging.getLogger(__name__)


class InventoryService:
    def __init__(self, orders: OrderService, fetcher: AsyncInventoryFetcher):
        self.orders = orders
        self.fetcher = fetcher

    def _snapshot(self, order_id: UUID, user_id: UUID) -> tuple[InventoryRequest, ...]:
        order = self.orders.get(order_id, owner_id=user_id)
        return tuple(
            InventoryRequest(item.product_id, item.quantity) for item in order.items
        )

    async def check_order_inventory(
        self, order_id: UUID, user_id: UUID, *, request_id: str = "-"
    ) -> InventoryCheckResult:
        start = monotonic()
        snapshot = await asyncio.to_thread(self._snapshot, order_id, user_id)
        logger.info(
            "inventory.check.started request_id=%s order_id=%s", request_id, order_id
        )
        metrics = RequestMetrics()
        items = await self.fetcher.fetch(
            snapshot, metrics=metrics, request_id=request_id
        )
        available = sum(item.status is InventoryCheckStatus.AVAILABLE for item in items)
        insufficient = sum(
            item.status is InventoryCheckStatus.INSUFFICIENT for item in items
        )
        failed = len(items) - available - insufficient
        duration = (monotonic() - start) * 1000
        logger.info(
            "inventory.check.completed request_id=%s order_id=%s duration_ms=%.2f "
            "total_products=%s failed_products=%s requests=%s peak=%s",
            request_id,
            order_id,
            duration,
            len(items),
            failed,
            metrics.attempts,
            metrics.peak,
        )
        if items and failed == len(items):
            if any(item.error_code == "batch_deadline" for item in items):
                raise InventoryDeadlineError(
                    "Inventory verification exceeded its deadline."
                )
            if all(
                item.status
                in (InventoryCheckStatus.TIMEOUT, InventoryCheckStatus.ERROR)
                for item in items
            ):
                raise InventoryUnavailableError(
                    "Inventory provider could not verify any products."
                )
        return InventoryCheckResult(
            order_id=order_id,
            checked_at=utc_now(),
            total_products=len(items),
            available_products=available,
            insufficient_products=insufficient,
            failed_products=failed,
            all_available=bool(items) and available == len(items),
            verification_complete=failed == 0,
            duration_ms=duration,
            items=items,
        )
