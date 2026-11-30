"""Line-level input and output contracts."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

Currency = Literal["MXN", "USD", "EUR"]
Amount = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]
Rate = Annotated[Decimal, Field(ge=0, le=1, allow_inf_nan=False)]


def normalize_currency(value: object) -> object:
    """Normalize the wire value before literal validation."""
    return value.strip().upper() if isinstance(value, str) else value


def require_exact_decimal_input(value: object) -> object:
    """Reject binary floats in favor of decimal strings."""
    if isinstance(value, float):
        raise PydanticCustomError(
            "decimal_string", "Use a decimal string for fractional values."
        )
    return value


class OrderItemIn(BaseModel):
    """Validate imported product snapshots."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    product_id: str = Field(min_length=1, max_length=64)
    sku: str = Field(min_length=1, max_length=64)
    product_name: str = Field(min_length=1, max_length=120)
    quantity: int = Field(gt=0, strict=True)
    unit_price: Amount
    currency: Currency = "MXN"
    discount_rate: Rate = Decimal("0.00")

    @field_validator("quantity", mode="before")
    @classmethod
    def reject_boolean_quantity(cls, value: object) -> object:
        """Reject booleans even when callers request flexible coercion."""
        if isinstance(value, bool):
            raise PydanticCustomError("int_type", "Quantity must be an integer.")
        return value

    _normalize_currency = field_validator("currency", mode="before")(normalize_currency)
    _validate_money = field_validator("unit_price", "discount_rate", mode="before")(
        require_exact_decimal_input
    )


class OrderItemOut(OrderItemIn):
    """Expose the monetary amounts calculated by a domain line."""

    subtotal: Amount
    discount_amount: Amount
    total: Amount
