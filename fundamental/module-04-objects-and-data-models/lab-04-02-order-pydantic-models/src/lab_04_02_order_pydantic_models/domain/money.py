"""Decimal conversion and rounding policy for the order model."""

from decimal import ROUND_HALF_UP, Decimal, DecimalException

from .exceptions import InvalidMoneyError

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
DEFAULT_TAX = Decimal("0.16")


type MoneyInput = Decimal | int | str


def decimal_value(value: MoneyInput) -> Decimal:
    """Convert exact inputs to finite Decimal values."""
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, str)):
        raise InvalidMoneyError("Use a Decimal, integer or decimal string.")
    try:
        result = Decimal(value)
    except DecimalException as error:
        raise InvalidMoneyError("Invalid decimal value.") from error
    if not result.is_finite():
        raise InvalidMoneyError("Decimal value must be finite.")
    return result


def money(value: MoneyInput) -> Decimal:
    """Normalize nonnegative amounts to cents using ROUND_HALF_UP."""
    result = decimal_value(value)
    if result < 0:
        raise InvalidMoneyError("Amount must be nonnegative.")
    try:
        return result.quantize(CENT, rounding=ROUND_HALF_UP).copy_abs()
    except DecimalException as error:
        raise InvalidMoneyError(
            "Amount exceeds the supported decimal precision."
        ) from error


def rate(value: MoneyInput) -> Decimal:
    """Validate a fractional rate inclusively between zero and one."""
    result = decimal_value(value)
    if not 0 <= result <= 1:
        raise InvalidMoneyError("Rate must be between 0 and 1.")
    return result
