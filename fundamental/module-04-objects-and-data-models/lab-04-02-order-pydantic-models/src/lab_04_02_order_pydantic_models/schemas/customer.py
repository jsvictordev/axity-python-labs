"""Customer data at the transport boundary."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CustomerIn(BaseModel):
    """Normalize and validate external customer data."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr = Field(max_length=254)


class CustomerOut(CustomerIn):
    """Output contract with an attribute-based demonstration option."""

    model_config = ConfigDict(from_attributes=True)
