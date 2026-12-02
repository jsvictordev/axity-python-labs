"""Reproducible benchmark reports, a Lock demo, and profiling."""

import asyncio
import cProfile
import json
import logging
import math
import os
import platform
import pstats
import sys
import timeit
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from statistics import median, pstdev
from threading import Barrier, Lock, Thread
from time import perf_counter

from .analytics import WORKLOADS, AnalyticsStrategy, analyze, demo_orders
from .exceptions import ValidationError
from .inventory.clients import open_async_inventory_client, open_inventory_client
from .inventory.fetch import AsyncInventoryFetcher, RequestMetrics, fetch_sync
from .inventory.models import InventoryItemResult, InventoryRequest, group_items
from .inventory.settings import InventorySettings
from .performance_provider import local_provider

logger = logging.getLogger(__name__)
ARTIFACTS = Path("artifacts/performance")


def lock_demo(workers: int, increments: int = 1000) -> dict[str, int]:
    start = Barrier(workers)
    guard = Lock()
    counter = 0

    def count() -> None:
        nonlocal counter
        start.wait()
        for _ in range(increments):
            with guard:
                counter += 1

    threads = [Thread(target=count) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return {"workers": workers, "expected": workers * increments, "actual": counter}


def write_report(
    name: str, payload: dict[str, object], output: Path = ARTIFACTS
) -> dict[str, object]:
    output.mkdir(parents=True, exist_ok=True)
    path = output / name
    document = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "python": platform.python_version(),
        "os": platform.system(),
        "architecture": platform.machine(),
        "logical_cpus": os.cpu_count(),
        **payload,
    }
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    logger.info("benchmark.execution.completed file=%s", path.name)
    return document


def _summary(
    times: list[float], load: int, base: float, workers: int
) -> dict[str, object]:
    typical = median(times)
    speedup = base / typical
    return {
        "workers": workers,
        "load": load,
        "repetitions": len(times),
        "seconds": times,
        "median_seconds": typical,
        "stddev_seconds": pstdev(times),
        "throughput_per_second": load / typical,
        "speedup": speedup,
        "efficiency": speedup / workers,
        "time_reduction_percent": 100 * (1 - typical / base),
    }


def _latencies(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {
        "minimum_ms": ordered[0],
        "maximum_ms": ordered[-1],
        "mean_ms": sum(ordered) / len(ordered),
        "median_ms": median(ordered),
        "p95_ms": ordered[math.ceil(len(ordered) * 0.95) - 1],
    }


def _signature(items: list[InventoryItemResult]) -> list[tuple[object, ...]]:
    return [
        (
            item.product_id,
            item.requested_quantity,
            item.available_quantity,
            item.status,
            item.error_code,
        )
        for item in items
    ]


def benchmark_io(
    products: int, concurrency: int, repetitions: int
) -> dict[str, object]:
    async def run() -> dict[str, object]:
        items = tuple(
            InventoryRequest(f"BENCH-{index:03}", 2) for index in range(products)
        )
        times: dict[str, list[float]] = {}
        metrics: dict[str, RequestMetrics] = {}
        signatures: list[list[tuple[object, ...]]] = []
        with local_provider() as url:
            settings = InventorySettings(
                provider_base_url=url,
                max_concurrency=concurrency,
                max_connections=concurrency,
                max_keepalive_connections=concurrency,
                max_products_per_request=products,
                max_retry_attempts=1,
                total_timeout_seconds=30,
            )
            with open_inventory_client(settings) as client:
                for strategy, workers in (("sequential", 1), ("threads", concurrency)):
                    fetch_sync(
                        items, client, workers=workers, threaded=strategy == "threads"
                    )
                    times[strategy], metrics[strategy] = [], RequestMetrics()
                    for _ in range(repetitions):
                        start = perf_counter()
                        result = fetch_sync(
                            items,
                            client,
                            workers=workers,
                            threaded=strategy == "threads",
                            metrics=metrics[strategy],
                        )
                        times[strategy].append(perf_counter() - start)
                        signatures.append(_signature(result))
            async with open_async_inventory_client(settings) as client:
                fetcher = AsyncInventoryFetcher(client)
                await fetcher.fetch(items)
                times["async"], metrics["async"] = [], RequestMetrics()
                for _ in range(repetitions):
                    start = perf_counter()
                    result = await fetcher.fetch(items, metrics=metrics["async"])
                    times["async"].append(perf_counter() - start)
                    signatures.append(_signature(result))
        base = median(times["sequential"])
        return write_report(
            "io-benchmark.json",
            {
                "configuration": {
                    "products": products,
                    "concurrency": concurrency,
                    "warmup_per_strategy": 1,
                    "latency_seconds": 0.02,
                    "attempts": 1,
                },
                "equivalent": all(value == signatures[0] for value in signatures),
                "strategies": {
                    name: {
                        **_summary(
                            samples,
                            products,
                            base,
                            1 if name == "sequential" else concurrency,
                        ),
                        "requests": metrics[name].attempts,
                        "successful": metrics[name].succeeded,
                        "errors": metrics[name].attempts - metrics[name].succeeded,
                        "active_at_end": metrics[name].active,
                        "peak_concurrency": metrics[name].peak,
                        "latencies": _latencies(metrics[name].latencies_ms),
                    }
                    for name, samples in times.items()
                },
            },
        )

    return asyncio.run(run())


def benchmark_cpu(
    size: str, workers: int, repetitions: int, batch_size: int
) -> dict[str, object]:
    orders, scenarios = demo_orders(), WORKLOADS[size]
    if batch_size > scenarios:
        raise ValidationError("Batch size cannot exceed the number of scenarios.")
    times: dict[AnalyticsStrategy, list[float]] = {}
    results = []
    strategies: tuple[AnalyticsStrategy, ...] = ("sequential", "threads", "processes")
    # Warm the common calculation on a small workload. Measured pools start cold.
    analyze(orders, min(batch_size, scenarios), "sequential", batch_size=batch_size)
    for strategy in strategies:
        times[strategy] = []
    for iteration in range(repetitions):
        offset = iteration % len(strategies)
        for strategy in strategies[offset:] + strategies[:offset]:
            start = perf_counter()
            results.append(analyze(orders, scenarios, strategy, workers, batch_size))
            times[strategy].append(perf_counter() - start)
    base = median(times["sequential"])
    return write_report(
        "cpu-benchmark.json",
        {
            "configuration": {
                "size": size,
                "orders": len(orders),
                "scenarios": scenarios,
                "batch_size": batch_size,
                "pool_lifecycle_included": True,
                "multiprocessing_start_method": "spawn",
            },
            "equivalent": all(result == results[0] for result in results),
            "result": asdict(results[0]),
            "strategies": {
                name: {
                    **_summary(
                        samples, scenarios, base, 1 if name == "sequential" else workers
                    ),
                    "errors": 0,
                }
                for name, samples in times.items()
            },
        },
    )


def benchmark_micro() -> dict[str, object]:
    items = tuple(InventoryRequest(f"SKU-{index % 10}", 2) for index in range(100))

    def group() -> tuple[InventoryRequest, ...]:
        return group_items(items, 100)

    iterations, repetitions = 500, 5
    warmup_seconds = timeit.timeit(group, number=iterations)
    timer = timeit.Timer(group)
    samples = timer.repeat(repeat=repetitions, number=iterations)
    return write_report(
        "microbenchmark.json",
        {
            "configuration": {
                "iterations_per_repetition": iterations,
                "repetitions": repetitions,
                "garbage_collection_in_timed_code": False,
            },
            "strategy": "group_items",
            "unit": "seconds",
            "seconds": samples,
            "warmup_seconds": warmup_seconds,
            "best_seconds": min(samples),
            "median_seconds": median(samples),
            "throughput_per_second": iterations / median(samples),
            "equivalent": len(group()) == 10
            and sum(item.requested_quantity for item in group()) == 200,
            "errors": 0,
        },
    )


def profile_analytics(size: str, sort: pstats.SortKey) -> dict[str, object]:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    file = ARTIFACTS / "analytics.prof"
    profiler = cProfile.Profile()
    scenarios = WORKLOADS[size]
    result = profiler.runcall(analyze, demo_orders(), scenarios, "sequential", 1)
    profiler.dump_stats(str(file))
    pstats.Stats(str(file), stream=sys.stderr).strip_dirs().sort_stats(
        sort
    ).print_stats(12)
    return {"profile": str(file), "size": size, "scenarios": result.scenario_count}
