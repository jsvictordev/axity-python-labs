"""Measure equivalent eager and lazy runs with Python allocation tracing."""

import tracemalloc
from collections.abc import Callable
from dataclasses import dataclass
from time import perf_counter

from .batch_processor import ProcessingSummary, process_orders
from .context_managers import execution_timer
from .exceptions import ProcessingError
from .simulated_data import generate_orders
from .validators import ProcessingConfig


@dataclass(frozen=True)
class BenchmarkRun:
    """Metrics for a single end-to-end strategy."""

    summary: ProcessingSummary
    elapsed_seconds: float
    peak_bytes: int

    @property
    def records_per_second(self) -> float:
        """Report throughput for all records read from the source."""
        return (
            self.summary.total_records / self.elapsed_seconds
            if self.elapsed_seconds > 0
            else 0.0
        )


@dataclass(frozen=True)
class BenchmarkComparison:
    """Successful comparison of equal business results."""

    eager: BenchmarkRun
    lazy: BenchmarkRun
    batch_size: int

    @property
    def memory_reduction_percent(self) -> float:
        """Report the percentage reduction relative to the eager peak."""
        baseline = self.eager.peak_bytes
        return 100 * (baseline - self.lazy.peak_bytes) / baseline if baseline else 0.0


def _measure(config: ProcessingConfig, *, eager: bool, clock) -> BenchmarkRun:
    tracemalloc.start()
    try:
        with execution_timer("End-to-end", clock=clock) as timing:
            orders = generate_orders(config.record_count)
            source = list(orders) if eager else orders
            summary = process_orders(source, config)
        _, peak = tracemalloc.get_traced_memory()
        return BenchmarkRun(summary, timing.elapsed, peak)
    finally:
        tracemalloc.stop()


def compare_strategies(
    config: ProcessingConfig, *, clock: Callable[[], float] = perf_counter
) -> BenchmarkComparison:
    """Run both strategies under isolated tracing and verify matching results."""
    if tracemalloc.is_tracing():
        raise ProcessingError("Benchmark requires tracemalloc to be inactive.")
    eager = _measure(config, eager=True, clock=clock)
    lazy = _measure(config, eager=False, clock=clock)
    if eager.summary != lazy.summary:
        raise ProcessingError("Benchmark strategies produced different results.")
    return BenchmarkComparison(eager, lazy, config.batch_size)
