"""Processing policies and typed record outcomes."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Protocol


class PaymentMethod(StrEnum):
    CASH = "CASH"
    CARD = "CARD"
    TRANSFER = "TRANSFER"
    OTHER = "OTHER"


class ValidationMode(StrEnum):
    LENIENT = "lenient"
    STRICT = "strict"


class DuplicatePolicy(StrEnum):
    KEEP_FIRST = "keep_first"
    ERROR = "error"


class Status(StrEnum):
    SUCCESS = "SUCCESS"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    FAILED = "FAILED"


class ErrorCode(StrEnum):
    FILE = "file_error"
    HEADER = "invalid_header"
    COLUMN_COUNT = "column_count"
    IDENTIFIER = "invalid_identifier"
    TEXT = "invalid_text"
    QUANTITY = "invalid_quantity"
    AMOUNT = "invalid_amount"
    CURRENCY = "invalid_currency"
    DATE = "invalid_date"
    TIMEZONE = "invalid_timezone"
    PAYMENT = "invalid_payment"
    DUPLICATE = "duplicate"
    CONFLICT = "duplicate_conflict"


class Clock(Protocol):
    def __call__(self) -> datetime: ...


class SalesError(ValueError):
    """Expected configuration or operational error."""


class RecordError(SalesError):
    """A structured problem in a CSV file or logical record."""

    def __init__(self, code: ErrorCode, message: str):
        super().__init__(message)
        self.code = code


def cents(value: Decimal) -> Decimal:
    """Round a monetary value to two places."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class Sale:
    """A validated sale line with a timestamp normalized to UTC."""

    sale_id: str
    order_id: str
    sale_date: datetime
    source_timezone: str
    store_id: str
    store_name: str
    product_id: str
    product_name: str
    category: str
    quantity: int
    unit_price: Decimal
    discount_rate: Decimal
    currency: str
    payment_method: PaymentMethod

    @property
    def gross_amount(self) -> Decimal:
        return cents(self.quantity * self.unit_price)

    @property
    def discount_amount(self) -> Decimal:
        return cents(self.gross_amount * self.discount_rate)

    @property
    def net_amount(self) -> Decimal:
        return self.gross_amount - self.discount_amount


@dataclass(frozen=True, slots=True)
class RejectedRecord:
    source_file: str
    record_number: int
    line_number: int
    sale_id: str | None
    error_code: ErrorCode
    error_message: str


@dataclass(frozen=True, slots=True)
class FileIssue:
    source_file: str
    error_code: ErrorCode
    error_message: str


@dataclass(slots=True)
class ProcessingResult:
    execution_id: str
    started_at: datetime
    source_files: tuple[str, ...]
    finished_at: datetime | None = None
    duration_seconds: float = 0.0
    accepted_records: int = 0
    rejected_records: int = 0
    duplicate_records: int = 0
    warnings: int = 0
    file_errors: list[FileIssue] = field(default_factory=list)
    status: Status = Status.SUCCESS

    @property
    def total_records(self) -> int:
        return self.accepted_records + self.rejected_records + self.duplicate_records
