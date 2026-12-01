"""Public request and response models for the v1 API."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)

from ..models import (
    MAX_CANCELLATION_REASON_LENGTH,
    MIN_CANCELLATION_REASON_LENGTH,
    OrderStatus,
)
from ..validation import MAX_PRICE, ItemInput

type Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
type ProductID = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$"
    ),
]
type ProductName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
type Quantity = Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
type Price = Annotated[Decimal, Field(ge=0, le=MAX_PRICE, allow_inf_nan=False)]
type Currency = Literal["MXN", "USD", "EUR"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PatchInput(Input):
    @model_validator(mode="after")
    def validate_changes(self) -> Self:
        if not self.model_fields_set or any(
            getattr(self, field) is None for field in self.model_fields_set
        ):
            raise ValueError(
                "Provide at least one field and omit fields without changes."
            )
        return self


class ORMResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserRegister(Input):
    email: EmailStr
    first_name: Name
    last_name: Name
    password: Annotated[SecretStr, Field(min_length=12, max_length=128)]


class UserUpdate(PatchInput):
    email: EmailStr | None = None
    first_name: Name | None = None
    last_name: Name | None = None


class UserResponse(ORMResponse):
    id: UUID
    email: str
    first_name: str
    last_name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class OrderItemCreate(Input):
    product_id: ProductID
    product_name: ProductName
    quantity: Quantity
    unit_price: Price

    def as_input(self) -> ItemInput:
        return ItemInput(
            self.product_id, self.product_name, self.quantity, self.unit_price
        )


class OrderItemUpdate(PatchInput):
    product_id: ProductID | None = None
    product_name: ProductName | None = None
    quantity: Quantity | None = None
    unit_price: Price | None = None


class OrderUpdate(Input):
    currency: Currency
    items: Annotated[list[OrderItemCreate], Field(min_length=1, max_length=100)]

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    def item_inputs(self) -> list[ItemInput]:
        return [item.as_input() for item in self.items]


class OrderCreate(OrderUpdate):
    currency: Currency = "MXN"


class OrderItemResponse(ORMResponse):
    id: UUID
    product_id: str
    product_name: str
    quantity: int
    unit_price: Decimal
    subtotal: Decimal


class OrderSummaryResponse(ORMResponse):
    id: UUID
    order_number: str
    user_id: UUID
    status: OrderStatus
    currency: Currency
    total_units: int
    subtotal: Decimal
    total: Decimal
    created_at: datetime
    updated_at: datetime


class OrderCancelRequest(Input):
    reason: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=MIN_CANCELLATION_REASON_LENGTH,
            max_length=MAX_CANCELLATION_REASON_LENGTH,
            pattern=r"^[^\x00]+$",
        ),
        Field(
            description="Cancellation reason, trimmed before validation.",
            examples=["Customer no longer requires the order"],
        ),
    ]


class OrderResponse(OrderSummaryResponse):
    items: list[OrderItemResponse]
    cancelled_at: datetime | None = None
    cancellation_reason: str | None = None
    cancelled_by_user_id: UUID | None = None


class OrderListResponse(BaseModel):
    items: list[OrderSummaryResponse]
    limit: int
    offset: int


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ErrorResponse(BaseModel):
    code: str
    message: str
    request_id: str
    details: list[dict[str, str]] | None = None
