"""Normalize fields, exact amounts, and IANA timestamps."""

import re
from datetime import UTC, datetime
from decimal import Decimal, DecimalException
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .contracts import ErrorCode, PaymentMethod, RecordError, Sale, cents
from .csv_reader import Row

_ID = re.compile(r"[A-Z0-9]+(?:[-_][A-Z0-9]+)*", re.ASCII)


def safe_id(value: str) -> str | None:
    """Return a normalized identifier safe for a rejection report."""
    value = value.strip()
    return value if len(value) <= 80 and _ID.fullmatch(value) else None


def _id(value: str) -> str:
    cleaned = safe_id(value)
    if cleaned is None:
        raise RecordError(
            ErrorCode.IDENTIFIER, "Required identifier has an invalid format."
        )
    return cleaned


def _text(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise RecordError(ErrorCode.TEXT, "Required descriptive field is blank.")
    return cleaned


def _quantity(value: str) -> int:
    value = value.strip()
    if not re.fullmatch(r"[0-9]{1,9}", value) or int(value) < 1:
        raise RecordError(
            ErrorCode.QUANTITY,
            "Quantity must be a positive integer of up to nine digits.",
        )
    return int(value)


def _amount(value: str, *, discount: bool = False) -> Decimal:
    try:
        number = Decimal(value.strip())
        if not number.is_finite() or number < 0:
            raise RecordError(
                ErrorCode.AMOUNT, "Amount must be finite and nonnegative."
            )
        if discount:
            if number > 1:
                raise RecordError(
                    ErrorCode.AMOUNT, "Discount must be between zero and one."
                )
            return number
        if number >= Decimal("1e12"):
            raise RecordError(
                ErrorCode.AMOUNT, "Unit price exceeds the supported range."
            )
        return cents(number).copy_abs()
    except DecimalException as error:
        raise RecordError(ErrorCode.AMOUNT, "Invalid decimal amount.") from error


def to_utc(value: str, zone_name: str) -> datetime:
    """Reject ambiguous and nonexistent wall times unless an offset resolves them."""
    try:
        zone = ZoneInfo(zone_name)
    except (ValueError, ZoneInfoNotFoundError) as error:
        raise RecordError(ErrorCode.TIMEZONE, "Unknown IANA timezone.") from error
    try:
        local = datetime.fromisoformat(value)
        if "T" not in value and " " not in value:
            raise ValueError("Timestamp needs a time component.")
        wall = local.replace(tzinfo=None)
        candidates: set[datetime] = set()
        for fold in (0, 1):
            zoned = wall.replace(tzinfo=zone, fold=fold)
            instant = zoned.astimezone(UTC)
            restored = instant.astimezone(zone)
            if restored.replace(tzinfo=None) == wall and (
                local.tzinfo is None or local.utcoffset() == restored.utcoffset()
            ):
                candidates.add(instant)
    except (ValueError, OverflowError) as error:
        raise RecordError(ErrorCode.DATE, "Invalid ISO 8601 sale timestamp.") from error
    if len(candidates) != 1:
        raise RecordError(
            ErrorCode.DATE,
            "Timestamp is ambiguous, nonexistent, or has a conflicting offset.",
        )
    return candidates.pop()


def validate_row(row: Row, allowed_currencies: tuple[str, ...]) -> Sale:
    """Validate and transform a logical CSV record into a domain value."""
    if not row.valid_width:
        raise RecordError(
            ErrorCode.COLUMN_COUNT, "Record width differs from its header."
        )
    d = row.fields
    currency = d["currency"].strip().upper()
    if currency not in allowed_currencies:
        raise RecordError(ErrorCode.CURRENCY, "Currency is not configured.")
    try:
        payment = PaymentMethod(d["payment_method"].strip().upper())
    except ValueError as error:
        raise RecordError(ErrorCode.PAYMENT, "Unknown payment method.") from error
    zone = d["timezone"].strip()
    return Sale(
        _id(d["sale_id"]),
        _id(d["order_id"]),
        to_utc(d["sale_date"].strip(), zone),
        zone,
        _id(d["store_id"]),
        _text(d["store_name"]),
        _id(d["product_id"]),
        _text(d["product_name"]),
        _text(d["category"]),
        _quantity(d["quantity"]),
        _amount(d["unit_price"]),
        _amount(d["discount_rate"], discount=True),
        currency,
        payment,
    )
