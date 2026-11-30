"""Validate, transform, and aggregate commercial orders incrementally."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from time import perf_counter

from .context_managers import Timer
from .exceptions import ConfigurationError, ProcessingError
from .generators import batch_generator
from .simulated_data import Order
from .validators import STATUSES, ProcessingConfig, validate_callable, validate_integer


@dataclass
class ProcessingSummary:
    """Accumulator for counts, units, exact cents, and elapsed time."""

    total_records: int = 0
    processed_records: int = 0
    successful_records: int = 0
    invalid_records: int = 0
    failed_records: int = 0
    filtered_records: int = 0
    total_batches: int = 0
    total_quantity: int = 0
    total_amount_cents: int = 0
    elapsed_seconds: float = field(default=0.0, compare=False)


def calculate_amount(order: Order) -> int:
    """Transform a validated order into its amount in cents."""
    return order["quantity"] * order["unit_price_cents"]


def _validate_order(order) -> None:
    if not isinstance(order, Mapping):
        raise ProcessingError("Order must be a mapping.")
    try:
        for name in ("id", "customer_id", "product_id", "quantity"):
            validate_integer(order[name], name, minimum=1)
        validate_integer(order["unit_price_cents"], "Unit price in cents")
        if order["status"] not in STATUSES:
            raise ProcessingError("Order status is invalid.")
    except (KeyError, ConfigurationError) as error:
        raise ProcessingError(f"Invalid order field: {error}") from error


def process_orders(
    orders: Iterable[Order],
    config: ProcessingConfig,
    *,
    transform: Callable[[Order], int] = calculate_amount,
    clock: Callable[[], float] = perf_counter,
) -> ProcessingSummary:
    """Aggregate valid matching orders, counting declared record-level errors."""
    validate_callable(transform, "Transform")
    summary = ProcessingSummary()
    with Timer("Batch processing", clock=clock) as timing:
        for batch in batch_generator(orders, config.batch_size):
            summary.total_batches += 1
            for order in batch:
                summary.total_records += 1
                try:
                    _validate_order(order)
                except ProcessingError:
                    summary.invalid_records += 1
                    continue
                if config.status is not None and order["status"] != config.status:
                    summary.filtered_records += 1
                    continue
                summary.processed_records += 1
                quantity = order["quantity"]
                try:
                    amount = validate_integer(transform(order), "Order amount")
                except (ProcessingError, ConfigurationError):
                    summary.failed_records += 1
                    continue
                summary.successful_records += 1
                summary.total_quantity += quantity
                summary.total_amount_cents += amount
    summary.elapsed_seconds = timing.elapsed
    return summary
