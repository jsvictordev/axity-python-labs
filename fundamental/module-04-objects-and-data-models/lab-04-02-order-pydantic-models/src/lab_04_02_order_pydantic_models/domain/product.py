"""Mutable catalog products."""

from dataclasses import dataclass
from decimal import Decimal

from .exceptions import DomainError
from .money import MoneyInput, money
from .validators import currency_code, text


@dataclass(slots=True)
class Product:
    """A catalog entry whose current price can differ from old orders."""

    id: str
    sku: str
    name: str
    unit_price: Decimal
    currency: str = "MXN"
    active: bool = True

    def __post_init__(self) -> None:
        self.id = text(self.id, "Product ID")
        self.sku = text(self.sku, "SKU")
        self.name = text(self.name, "Product name")
        self.unit_price = money(self.unit_price)
        self.currency = currency_code(self.currency)
        if type(self.active) is not bool:
            raise DomainError("Active must be a boolean.")

    def reprice(self, unit_price: MoneyInput) -> None:
        """Change the catalog price after validating the new amount."""
        self.unit_price = money(unit_price)

    def deactivate(self) -> None:
        """Prevent new order lines from this catalog entry."""
        self.active = False
