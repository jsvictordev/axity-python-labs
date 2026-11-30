import pytest

from lab_03_02_batch_generators_context_managers.batch_processor import (
    ProcessingSummary,
    process_orders,
)
from lab_03_02_batch_generators_context_managers.exceptions import (
    ConfigurationError,
    ProcessingError,
)
from lab_03_02_batch_generators_context_managers.validators import ProcessingConfig


def test_empty():
    assert process_orders([], ProcessingConfig()) == ProcessingSummary()


def test_all_statuses_and_incomplete_batch(orders):
    clock = iter([1.0, 1.75])
    result = process_orders(
        orders, ProcessingConfig(batch_size=2), clock=clock.__next__
    )
    assert result == ProcessingSummary(
        total_records=5,
        processed_records=5,
        successful_records=5,
        total_batches=3,
        total_quantity=15,
        total_amount_cents=8420,
    )
    assert result.elapsed_seconds == pytest.approx(0.75)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        {"quantity": False},
        {"quantity": -2},
        {"unit_price_cents": 2.5},
        {"status": "bad"},
    ],
)
def test_invalid_records_even_with_filter(orders, bad):
    invalid = None if bad is None else (dict(orders[0], **bad) if bad else {})
    result = process_orders(
        [invalid, *orders], ProcessingConfig(batch_size=4, status="failed")
    )
    assert result == ProcessingSummary(
        total_records=6,
        processed_records=1,
        successful_records=1,
        invalid_records=1,
        filtered_records=4,
        total_batches=2,
        total_quantity=4,
        total_amount_cents=2476,
    )


def test_declared_transform_failures_and_invalid_results(orders):
    def transform(order):
        match order["id"]:
            case 1:
                raise ProcessingError("Cannot calculate this amount")
            case 2:
                return True
            case _:
                return 10

    result = process_orders(orders, ProcessingConfig(), transform=transform)
    assert result.failed_records == 2
    assert result.processed_records == 5
    assert result.successful_records == 3
    assert result.total_amount_cents == 30
    assert result.total_quantity == 12


def test_consumes_incrementally(orders):
    transformed = []

    def source():
        yield from orders[:2]
        assert transformed == [1, 2]
        yield from orders[2:]

    def transform(order):
        transformed.append(order["id"])
        return 1

    result = process_orders(
        source(), ProcessingConfig(batch_size=2), transform=transform
    )
    assert transformed == [1, 2, 3, 4, 5]
    assert result.total_batches == 3


def test_unexpected_transform_error_propagates(orders):
    def transform(order):
        raise RuntimeError("Unexpected")

    with pytest.raises(RuntimeError, match="Unexpected"):
        process_orders(orders, ProcessingConfig(), transform=transform)


def test_transform_validated_before_reading():
    with pytest.raises(ConfigurationError, match="Transform"):
        process_orders(None, ProcessingConfig(), transform=None)
