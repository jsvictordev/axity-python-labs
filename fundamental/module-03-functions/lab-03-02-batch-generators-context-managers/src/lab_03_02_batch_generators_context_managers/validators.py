"""Shared validation for configuration and numeric fields."""

from dataclasses import dataclass

from .exceptions import ConfigurationError, InvalidBatchSizeError

STATUSES = ("pending", "completed", "cancelled", "failed")


def validate_integer(value: int, name: str, *, minimum: int = 0) -> int:
    """Require an integer greater than or equal to the minimum."""
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ConfigurationError(f"{name} must be an integer >= {minimum}.")
    return value


def validate_batch_size(size: int) -> int:
    """Require a positive integer batch size."""
    try:
        return validate_integer(size, "Batch size", minimum=1)
    except ConfigurationError as error:
        raise InvalidBatchSizeError(str(error)) from error


def validate_record_count(count: int) -> int:
    """Require a nonnegative record count."""
    return validate_integer(count, "Record count")


def validate_callable(function, name: str):
    """Require a callable dependency."""
    if not callable(function):
        raise ConfigurationError(f"{name} must be callable.")
    return function


@dataclass(frozen=True)
class ProcessingConfig:
    """Validated settings shared by the CLI, processor, and benchmark."""

    record_count: int = 10_000
    batch_size: int = 100
    status: str | None = None

    def __post_init__(self) -> None:
        validate_record_count(self.record_count)
        validate_batch_size(self.batch_size)
        if self.status is not None and self.status not in STATUSES:
            raise ConfigurationError(f"Status must be one of: {', '.join(STATUSES)}.")
