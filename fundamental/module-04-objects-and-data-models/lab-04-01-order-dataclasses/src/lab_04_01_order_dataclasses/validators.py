"""Small validators shared by the domain entities."""

import re
from datetime import UTC, datetime

from .exceptions import DomainError

CURRENCIES = ("MXN", "USD", "EUR")


def text(value: str, field: str) -> str:
    """Normalize a required string."""
    if not isinstance(value, str) or not value.strip():
        raise DomainError(f"{field} must be nonempty text.")
    return value.strip()


def positive_integer(value: int) -> int:
    """Require a positive integer, excluding booleans."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise DomainError("Quantity must be a positive integer.")
    return value


def currency_code(value: str) -> str:
    """Normalize one of the supported currency codes."""
    code = text(value, "Currency").upper()
    if code not in CURRENCIES:
        raise DomainError("Currency must be MXN, USD or EUR.")
    return code


def email_address(value: str) -> str:
    """Check a basic email shape and normalize the domain."""
    value = text(value, "Email")
    if not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", value):
        raise DomainError("Email must have a local part and a dotted domain.")
    local, domain = value.rsplit("@", 1)
    return f"{local}@{domain.lower()}"


def utc_now() -> datetime:
    """Return the current UTC time."""
    return datetime.now(UTC)


def aware_datetime(value: datetime) -> datetime:
    """Require an aware datetime and normalize it to UTC."""
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise DomainError("Date must include a timezone.")
    return value.astimezone(UTC)
