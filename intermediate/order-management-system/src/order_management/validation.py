"""Normalize application inputs before constructing mapped entities."""

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, DecimalException

from .exceptions import ValidationError
from .models import CENT, OrderItem

MAX_PRICE = Decimal("9999999999.99")
CURRENCIES = ("MXN", "USD", "EUR")


def clean_text(value: str, limit: int, label: str) -> str:
    if not isinstance(value, str) or not (text := value.strip()) or len(text) > limit:
        raise ValidationError(f"{label} must contain 1 to {limit} characters.")
    return text


def normalize_email(value: str) -> str:
    email = clean_text(value, 254, "Email").lower()
    if not re.fullmatch(
        r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+", email
    ):
        raise ValidationError("Email has an invalid format.")
    return email


def currency_code(value: str) -> str:
    code = clean_text(value, 3, "Currency").upper()
    if code not in CURRENCIES:
        raise ValidationError("Use MXN, USD or EUR.")
    return code


def page_bounds(limit: int, offset: int) -> None:
    if (
        type(limit) is not int
        or type(offset) is not int
        or not 1 <= limit <= 100
        or offset < 0
    ):
        raise ValidationError("Limit must be 1-100 and offset nonnegative.")


@dataclass(frozen=True, slots=True)
class ItemInput:
    product_id: str
    product_name: str
    quantity: int
    unit_price: Decimal


def build_item(data: ItemInput) -> OrderItem:
    """Copy and validate a product snapshot for an order."""
    identifier = clean_text(data.product_id, 64, "Product ID")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", identifier):
        raise ValidationError("Product ID has an invalid format.")
    name = clean_text(data.product_name, 200, "Product name")
    if type(data.quantity) is not int or not 1 <= data.quantity <= 2_147_483_647:
        raise ValidationError("Quantity must be a positive 32-bit integer.")
    price = data.unit_price
    if (
        not isinstance(price, Decimal)
        or not price.is_finite()
        or not 0 <= price <= MAX_PRICE
    ):
        raise ValidationError(
            "Unit price must be a finite nonnegative Decimal within range."
        )
    try:
        rounded = price.quantize(CENT, rounding=ROUND_HALF_UP).copy_abs()
    except DecimalException as error:
        raise ValidationError("Unit price could not be rounded.") from error
    return OrderItem(
        product_id=identifier,
        product_name=name,
        quantity=data.quantity,
        unit_price=rounded,
    )
