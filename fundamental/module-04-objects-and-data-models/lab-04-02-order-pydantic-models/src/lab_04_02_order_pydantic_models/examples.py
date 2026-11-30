"""Small demonstrations of coercion, aliases, and model families."""

from dataclasses import dataclass
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .domain.customer import Customer
from .schemas.customer import CustomerOut


class FlexibleQuantity(BaseModel):
    """Demonstrate default integer coercion."""

    quantity: int


class StrictQuantity(BaseModel):
    """Require an integer for this field."""

    quantity: int = Field(gt=0, strict=True)


class AliasExample(BaseModel):
    """Use a separate camelCase wire contract."""

    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True)

    product_id: str = Field(alias="productId")
    unit_price: Decimal = Field(
        validation_alias="unitPrice", serialization_alias="unitPrice"
    )


@dataclass
class DataQuantity:
    """A dataclass relying on its caller to honor type annotations."""

    quantity: int


def strict_example(value: int | str = "2") -> tuple[int, str | None]:
    """Compare a flexible quantity with the same value under strict validation."""
    flexible = FlexibleQuantity.model_validate({"quantity": value})
    try:
        StrictQuantity.model_validate({"quantity": value})
    except ValidationError as error:
        return flexible.quantity, error.errors()[0]["type"]
    return flexible.quantity, None


def customer_from_attributes(customer: Customer) -> CustomerOut:
    """Demonstrate attribute-based validation separately from explicit mapping."""
    return CustomerOut.model_validate(customer)
