"""Read-only order representation for consumers."""

from pydantic import AwareDatetime, BaseModel, ConfigDict, computed_field

from ..domain.enums import OrderStatus
from .customer import CustomerOut
from .order_item import Amount, Currency, OrderItemOut, Rate


class OrderOut(BaseModel):
    """An immutable representation of an order and its derived values."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    customer: CustomerOut
    items: tuple[OrderItemOut, ...]
    status: OrderStatus
    currency: Currency
    item_count: int
    total_quantity: int
    subtotal: Amount
    discount_amount: Amount
    net_subtotal: Amount
    tax_rate: Rate
    tax_amount: Amount
    shipping_cost: Amount
    total: Amount
    created_at: AwareDatetime
    updated_at: AwareDatetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def display_total(self) -> str:
        """Format the domain total for presentation."""
        return f"{self.total:.2f} {self.currency}"
