import tracemalloc

import pytest

from lab_03_02_batch_generators_context_managers import benchmarks
from lab_03_02_batch_generators_context_managers.batch_processor import (
    ProcessingSummary,
)
from lab_03_02_batch_generators_context_managers.benchmarks import (
    BenchmarkComparison,
    BenchmarkRun,
    compare_strategies,
)
from lab_03_02_batch_generators_context_managers.exceptions import ProcessingError
from lab_03_02_batch_generators_context_managers.validators import ProcessingConfig


@pytest.mark.parametrize("count", [0, 37])
def test_comparison_equivalence_and_resource_cleanup(count):
    clock = iter([5.0, 7.0, 9.0, 13.0])
    result = compare_strategies(
        ProcessingConfig(count, 8, "completed"), clock=clock.__next__
    )
    assert result.batch_size == 8
    assert result.eager.summary == result.lazy.summary
    for run, duration in ((result.eager, 2.0), (result.lazy, 4.0)):
        assert run.summary.total_records == count
        assert run.summary.processed_records == (count + 2) // 4
        assert run.elapsed_seconds == duration
        assert run.records_per_second == count / duration
        assert run.peak_bytes > 0
    assert not tracemalloc.is_tracing()


def test_zero_time_zero_memory_and_percent_change():
    summary = ProcessingSummary(total_records=10)
    no_peak = BenchmarkRun(summary, 0, 0)
    eager = BenchmarkRun(summary, 2, 100)
    lazy = BenchmarkRun(summary, 1, 15)
    assert no_peak.records_per_second == 0
    assert BenchmarkComparison(no_peak, lazy, 5).memory_reduction_percent == 0
    assert BenchmarkComparison(eager, lazy, 5).memory_reduction_percent == 85
    assert BenchmarkComparison(lazy, eager, 5).memory_reduction_percent < 0


def test_tracing_stops_on_processing_error(monkeypatch):
    def fail(*args):
        assert tracemalloc.is_tracing()
        raise OSError("Read failure")

    monkeypatch.setattr(benchmarks, "process_orders", fail)
    with pytest.raises(OSError, match="Read failure"):
        compare_strategies(ProcessingConfig(1))
    assert not tracemalloc.is_tracing()


def test_caller_tracing_is_preserved():
    tracemalloc.start()
    try:
        with pytest.raises(ProcessingError, match="inactive"):
            compare_strategies(ProcessingConfig(1))
        assert tracemalloc.is_tracing()
    finally:
        tracemalloc.stop()


def test_detects_mismatch(monkeypatch):
    results = iter([ProcessingSummary(), ProcessingSummary(total_records=1)])
    monkeypatch.setattr(benchmarks, "process_orders", lambda *_: next(results))
    with pytest.raises(ProcessingError, match="different results"):
        compare_strategies(ProcessingConfig(1))
    assert not tracemalloc.is_tracing()
