"""Interactive console for iteration, timing, and processing demonstrations."""

import sys
from dataclasses import asdict
from itertools import batched

from .batch_processor import process_orders
from .benchmarks import compare_strategies
from .comprehensions import (
    completed_ids,
    order_amounts,
    quantities_by_id,
    unique_customers,
)
from .context_managers import Timer, execution_timer
from .exceptions import LabError
from .generators import batch_generator, chain_sources, lazy_filter, lazy_map
from .iterators import BatchIterator
from .simulated_data import generate_orders
from .validators import STATUSES, ProcessingConfig

MENU = """
==========================================
           AXITY PYTHON LABS
  Batch Generators and Context Managers
==========================================
"""
OPTIONS = """
1. Demonstrate iterators
2. Demonstrate batch generators
3. Demonstrate comprehensions
4. Demonstrate class-based timer
5. Demonstrate generator-based timer
6. Process orders in batches
7. Compare eager vs lazy processing
8. Configure processing
9. Show configuration
0. Exit
"""


def _show_config(config: ProcessingConfig) -> None:
    print("Current configuration:")
    print(f"  Total records: {config.record_count}")
    print(f"  Batch size: {config.batch_size}")
    print(f"  Status filter: {config.status or 'All'}")


def _configure() -> ProcessingConfig:
    count = int(input("Total records: "))
    size = int(input("Batch size: "))
    status = input(f"Status filter (all, {', '.join(STATUSES)}): ").strip().lower()
    return ProcessingConfig(count, size, None if status in ("", "all") else status)


def _show_iterator() -> None:
    iterator = iter(BatchIterator(range(1, 6), 2))
    try:
        while True:
            print(next(iterator))
    except StopIteration:
        print("Iterator exhausted.")


def _show_generator() -> None:
    source = chain_sources(range(1, 6), [6, 7])
    selected = lazy_filter(source, lambda value: value % 2 == 1)
    transformed = lazy_map(selected, lambda value: value * 10)
    print("Generator batches:", list(batch_generator(transformed, 3)))
    print("itertools.batched:", list(batched(range(1, 6), 2)))


def _show_comprehensions() -> None:
    orders = list(generate_orders(6))
    print("Completed order IDs:", completed_ids(orders))
    print("Quantities by order ID:", quantities_by_id(orders))
    print("Unique customers:", sorted(unique_customers(orders)))
    print("Lazy amounts in cents:", list(order_amounts(orders)))


def _show_timer(context) -> None:
    with context as timing:
        total = sum(range(1_000))
    print(f"{timing.label}: {timing.elapsed:.6f} s (sum: {total})")


def _show_processing(config: ProcessingConfig) -> None:
    summary = process_orders(generate_orders(config.record_count), config)
    for name, value in asdict(summary).items():
        print(f"{name.replace('_', ' ').capitalize()}: {value}")


def _show_benchmark(config: ProcessingConfig) -> None:
    result = compare_strategies(config)
    print(f"Benchmark batch size: {result.batch_size}")
    for label, run in (("Eager", result.eager), ("Lazy", result.lazy)):
        print(
            f"{label}: {run.elapsed_seconds:.6f} s, {run.peak_bytes:,} peak bytes, "
            f"{run.summary.processed_records:,} processed, "
            f"{run.records_per_second:,.1f} records read/s"
        )
    print(f"Peak memory reduction: {result.memory_reduction_percent:.2f}%")
    print("Processing results match.")


def main() -> int:
    """Run the menu until the user exits or closes the input stream."""
    config = ProcessingConfig()
    print(MENU)
    try:
        while True:
            _show_config(config)
            print(OPTIONS)
            try:
                match input("Select an option: ").strip():
                    case "1":
                        _show_iterator()
                    case "2":
                        _show_generator()
                    case "3":
                        _show_comprehensions()
                    case "4":
                        _show_timer(Timer("Class-based timer"))
                    case "5":
                        _show_timer(execution_timer("Generator-based timer"))
                    case "6":
                        _show_processing(config)
                    case "7":
                        _show_benchmark(config)
                    case "8":
                        config = _configure()
                    case "9":
                        _show_config(config)
                    case "0":
                        print("Goodbye.")
                        return 0
                    case _:
                        print("Invalid option.")
            except (ValueError, LabError) as error:
                print(f"Error: {error}")
    except EOFError:
        print("\nEnd of input. Goodbye.")
        return 0
    except KeyboardInterrupt:
        print("\nInterrupted. Goodbye.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
