"""Bounded sequential, threaded and async strategies over the same GET policy."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from threading import Lock
from time import monotonic, sleep
from typing import TypedDict

from .clients import AsyncInventoryClient, InventoryClient, Outcome
from .models import InventoryCheckStatus as Status
from .models import InventoryError, InventoryItemResult, InventoryRequest, group_items

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class RequestMetrics:
    """One instance per observed batch. Thread workers share it under a lock."""

    attempts: int = 0
    active: int = 0
    peak: int = 0
    succeeded: int = 0
    latencies_ms: list[float] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock)

    @contextmanager
    def track(self, product_id: str, attempt: int, request_id: str) -> Iterator[None]:
        start = monotonic()
        with self._lock:
            self.attempts += 1
            self.active += 1
            self.peak = max(self.peak, self.active)
        logger.debug(
            "inventory.request.started request_id=%s product_id=%s attempt=%s",
            request_id,
            product_id,
            attempt,
        )
        try:
            yield
        finally:
            duration = (monotonic() - start) * 1000
            with self._lock:
                self.active -= 1
                self.latencies_ms.append(duration)

    def record(self, outcome: Outcome, product_id: str, request_id: str) -> None:
        if not isinstance(outcome, InventoryError):
            with self._lock:
                self.succeeded += 1
            logger.debug(
                "inventory.request.completed request_id=%s product_id=%s",
                request_id,
                product_id,
            )
            return
        event = "timeout" if outcome.status is Status.TIMEOUT else "failed"
        logger.debug(
            "inventory.request.%s request_id=%s product_id=%s error_code=%s",
            event,
            request_id,
            product_id,
            outcome.code,
        )


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    clock: Callable[[], float] = monotonic
    wall_clock: Callable[[], datetime] = _utc_now
    sync_sleep: Callable[[float], None] = sleep
    async_sleep: Callable[[float], Awaitable[None]] = asyncio.sleep

    def delay(
        self, outcome: Outcome, attempt: int, maximum: int, remaining: float
    ) -> float | None:
        if (
            not isinstance(outcome, InventoryError)
            or not outcome.retryable
            or attempt >= maximum
        ):
            return None
        delay = min(0.1 * 2 ** (attempt - 1), 1.0)
        if outcome.retry_after:
            try:
                if outcome.retry_after.isascii() and outcome.retry_after.isdecimal():
                    delay = max(delay, int(outcome.retry_after))
                else:
                    date = parsedate_to_datetime(outcome.retry_after)
                    delay = max(delay, (date - self.wall_clock()).total_seconds())
            except (ValueError, TypeError, OverflowError):
                pass
        return delay if delay < remaining else None


class _ResultFields(TypedDict):
    product_id: str
    requested_quantity: int
    duration_ms: float


def _result(
    item: InventoryRequest, started: float, now: float, outcome: Outcome
) -> InventoryItemResult:
    fields: _ResultFields = {
        "product_id": item.product_id,
        "requested_quantity": item.requested_quantity,
        "duration_ms": max(0, (now - started) * 1000),
    }
    if isinstance(outcome, InventoryError):
        return InventoryItemResult(
            **fields, status=outcome.status, error_code=outcome.code
        )
    available = outcome.available_quantity
    return InventoryItemResult(
        **fields,
        status=(
            Status.AVAILABLE
            if available >= item.requested_quantity
            else Status.INSUFFICIENT
        ),
        available_quantity=available,
    )


DEADLINE = InventoryError(Status.TIMEOUT, "batch_deadline")


def fetch_sync(
    items: tuple[InventoryRequest, ...],
    client: InventoryClient,
    *,
    workers: int = 1,
    threaded: bool = False,
    metrics: RequestMetrics | None = None,
    policy: RetryPolicy = RetryPolicy(),
) -> list[InventoryItemResult]:
    settings = client.settings
    if not 1 <= workers <= settings.max_concurrency:
        raise ValueError("Workers must fit the configured concurrency limit.")
    items = group_items(items, settings.max_products_per_request)
    metrics = metrics if metrics is not None else RequestMetrics()
    deadline = policy.clock() + settings.total_timeout_seconds

    def fetch_one(item: InventoryRequest) -> InventoryItemResult:
        started = policy.clock()
        outcome: Outcome = DEADLINE
        for attempt in range(1, settings.max_retry_attempts + 1):
            remaining = deadline - policy.clock()
            if remaining <= 0:
                break
            with metrics.track(item.product_id, attempt, "-"):
                outcome = client.get_inventory(item.product_id, remaining)
            metrics.record(outcome, item.product_id, "-")
            delay = policy.delay(
                outcome, attempt, settings.max_retry_attempts, deadline - policy.clock()
            )
            if delay is None:
                break
            logger.debug(
                "inventory.retry.scheduled product_id=%s attempt=%s",
                item.product_id,
                attempt + 1,
            )
            policy.sync_sleep(delay)
        return _result(item, started, policy.clock(), outcome)

    if workers == 1 and not threaded:
        return [fetch_one(item) for item in items]
    with ThreadPoolExecutor(max_workers=workers) as executor:
        return list(executor.map(fetch_one, items))


class AsyncInventoryFetcher:
    def __init__(
        self, client: AsyncInventoryClient, policy: RetryPolicy = RetryPolicy()
    ):
        self.client = client
        self.policy = policy
        self.semaphore = asyncio.Semaphore(client.settings.max_concurrency)

    async def fetch(
        self,
        items: tuple[InventoryRequest, ...],
        *,
        metrics: RequestMetrics | None = None,
        request_id: str = "-",
    ) -> list[InventoryItemResult]:
        settings = self.client.settings
        items = group_items(items, settings.max_products_per_request)
        metrics = metrics if metrics is not None else RequestMetrics()
        batch_started = self.policy.clock()
        deadline = batch_started + settings.total_timeout_seconds
        results: list[InventoryItemResult | None] = [None] * len(items)

        async def fetch_one(index: int, item: InventoryRequest) -> None:
            started = self.policy.clock()
            outcome: Outcome = DEADLINE
            for attempt in range(1, settings.max_retry_attempts + 1):
                async with self.semaphore:
                    remaining = deadline - self.policy.clock()
                    if remaining <= 0:
                        break
                    with metrics.track(item.product_id, attempt, request_id):
                        outcome = await self.client.get_inventory(
                            item.product_id, remaining
                        )
                metrics.record(outcome, item.product_id, request_id)
                delay = self.policy.delay(
                    outcome,
                    attempt,
                    settings.max_retry_attempts,
                    deadline - self.policy.clock(),
                )
                if delay is None:
                    break
                logger.debug(
                    "inventory.retry.scheduled request_id=%s product_id=%s attempt=%s",
                    request_id,
                    item.product_id,
                    attempt + 1,
                )
                await self.policy.async_sleep(delay)
            results[index] = _result(item, started, self.policy.clock(), outcome)

        try:
            async with asyncio.timeout(settings.total_timeout_seconds):
                async with asyncio.TaskGroup() as tasks:
                    for index, item in enumerate(items):
                        tasks.create_task(fetch_one(index, item))
        except TimeoutError:
            logger.info("inventory.batch.timeout request_id=%s", request_id)
        now = self.policy.clock()
        return [
            (
                result
                if result is not None
                else _result(item, batch_started, now, DEADLINE)
            )
            for item, result in zip(items, results, strict=True)
        ]
