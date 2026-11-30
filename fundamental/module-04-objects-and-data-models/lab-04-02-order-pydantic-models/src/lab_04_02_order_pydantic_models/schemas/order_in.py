"""Order creation contract with cross-field validation."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..domain.money import DEFAULT_TAX, ZERO
from .customer import CustomerIn
from .order_item import (
    Amount,
    Currency,
    OrderItemIn,
    Rate,
    normalize_currency,
    require_exact_decimal_input,
)


class OrderIn(BaseModel):
    """A creation request with at least one line and one currency."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    customer: CustomerIn
    items: tuple[OrderItemIn, ...] = Field(min_length=1)
    currency: Currency = "MXN"
    tax_rate: Rate = DEFAULT_TAX
    shipping_cost: Amount = ZERO

    _normalize_currency = field_validator("currency", mode="before")(normalize_currency)
    _validate_money = field_validator("tax_rate", "shipping_cost", mode="before")(
        require_exact_decimal_input
    )

    @model_validator(mode="after")
    def validate_currencies(self) -> Self:
        """Require every line to use the order currency."""
        if any(item.currency != self.currency for item in self.items):
            raise ValueError("Every item currency must match the order currency.")
        return self
