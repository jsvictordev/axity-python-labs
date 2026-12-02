"""Deterministic scenario analysis on picklable synthetic order snapshots."""

import logging
import os
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from multiprocessing import get_context
from time import perf_counter
from typing import Literal

from .exceptions import ValidationError

logger = logging.getLogger(__name__)
type AnalyticsStrategy = Literal["sequential", "threads", "processes"]
WORKLOADS = {"small": 800, "medium": 12_000, "large": 48_000}
BASIS_POINTS = 10_000


@dataclass(frozen=True, slots=True)
class OrderAnalyticsSnapshot:
    total_cents: int
    quantity: int
    unit_cost_cents: int


@dataclass(frozen=True, slots=True)
class AnalyticsResult:
    scenario_count: int
    revenue_cents: int
    margin_cents: int
    min_revenue_cents: int
    max_revenue_cents: int


@dataclass(frozen=True, slots=True)
class ScenarioBatch:
    orders: tuple[OrderAnalyticsSnapshot, ...]
    start: int
    stop: int


def demo_orders() -> tuple[OrderAnalyticsSnapshot, ...]:
    """Generate an immutable, single-currency cohort independent of database state."""
    return tuple(
        OrderAnalyticsSnapshot(30_000 + index * 193, index % 8 + 1, 1250 + index * 7)
        for index in range(64)
    )


def calculate_batch(batch: ScenarioBatch) -> AnalyticsResult:
    revenues = []
    margin = 0
    for index in range(batch.start, batch.stop):
        demand = 7000 + index * 13 % 6001
        price = 8000 + index * 31 % 4001
        discount = BASIS_POINTS - index * 7 % 1601
        cost = 9000 + index * 19 % 3001
        revenue = 0
        for order in batch.orders:
            quantity = (order.quantity * demand + BASIS_POINTS // 2) // BASIS_POINTS
            sales = (
                order.total_cents
                * quantity
                * price
                * discount
                // (order.quantity * BASIS_POINTS**2)
            )
            revenue += sales
            margin += sales - order.unit_cost_cents * cost * quantity // BASIS_POINTS
        revenues.append(revenue)
    return AnalyticsResult(
        len(revenues), sum(revenues), margin, min(revenues), max(revenues)
    )


def analyze(
    orders: tuple[OrderAnalyticsSnapshot, ...],
    scenarios: int,
    strategy: AnalyticsStrategy,
    workers: int = 1,
    batch_size: int = 400,
) -> AnalyticsResult:
    if not orders or not 1 <= scenarios <= 100_000 or not 1 <= batch_size <= scenarios:
        raise ValidationError(
            "Orders, scenario count and batch size must be within bounds."
        )
    if not 1 <= workers <= min(16, os.cpu_count() or 1):
        raise ValidationError("Worker count exceeds the local CPU limit.")
    batches = [
        ScenarioBatch(orders, start, min(start + batch_size, scenarios))
        for start in range(0, scenarios, batch_size)
    ]
    started = perf_counter()
    logger.debug(
        "analytics.execution.started strategy=%s workers=%s", strategy, workers
    )
    if strategy == "sequential":
        parts = [calculate_batch(batch) for batch in batches]
    elif strategy == "threads":
        with ThreadPoolExecutor(max_workers=workers) as executor:
            parts = list(executor.map(calculate_batch, batches))
    else:
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as executor:
            parts = list(executor.map(calculate_batch, batches, chunksize=1))
    result = AnalyticsResult(
        sum(part.scenario_count for part in parts),
        sum(part.revenue_cents for part in parts),
        sum(part.margin_cents for part in parts),
        min(part.min_revenue_cents for part in parts),
        max(part.max_revenue_cents for part in parts),
    )
    logger.debug(
        "analytics.execution.completed strategy=%s duration_ms=%.2f",
        strategy,
        (perf_counter() - started) * 1000,
    )
    return result
