"""Immutable snapshots of the commercial terms of an order line."""

from dataclasses import dataclass
from decimal import Decimal

from ..exceptions import InvalidOrderError
from ..money import ZERO, money, rate
from ..validators import currency_code, positive_integer, text
from .product import Product


@dataclass(frozen=True, slots=True)
class OrderItem:
    """A product snapshot with a quantity and optional discount."""

    product_id: str
    sku: str
    product_name: str
    quantity: int
    unit_price: Decimal
    currency: str = "MXN"
    discount_rate: Decimal = ZERO

    def __post_init__(self) -> None:
        object.__setattr__(self, "product_id", text(self.product_id, "Product ID"))
        object.__setattr__(self, "sku", text(self.sku, "SKU"))
        object.__setattr__(
            self, "product_name", text(self.product_name, "Product name")
        )
        positive_integer(self.quantity)
        object.__setattr__(self, "unit_price", money(self.unit_price))
        object.__setattr__(self, "currency", currency_code(self.currency))
        object.__setattr__(self, "discount_rate", rate(self.discount_rate))

    @classmethod
    def from_product(
        cls, product: Product, quantity: int, discount_rate: Decimal = ZERO
    ) -> "OrderItem":
        """Capture current product terms after checking availability."""
        if not product.active:
            raise InvalidOrderError("Inactive products cannot be added.")
        return cls(
            product.id,
            product.sku,
            product.name,
            quantity,
            product.unit_price,
            product.currency,
            discount_rate,
        )

    @property
    def subtotal(self) -> Decimal:
        """Return the quantity multiplied by the unit price."""
        return money(self.quantity * self.unit_price)

    @property
    def discount_amount(self) -> Decimal:
        """Return the rounded line discount."""
        return money(self.subtotal * self.discount_rate)

    @property
    def total(self) -> Decimal:
        """Return the line subtotal less its rounded discount."""
        return self.subtotal - self.discount_amount
