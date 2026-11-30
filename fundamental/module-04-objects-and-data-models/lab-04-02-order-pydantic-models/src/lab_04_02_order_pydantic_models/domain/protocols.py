"""Structural contracts for the aggregate's injectable dependencies."""

from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    """Produce the timestamp for an order operation."""

    def __call__(self) -> datetime: ...


class IDFactory(Protocol):
    """Produce an order identifier."""

    def __call__(self) -> str: ...
