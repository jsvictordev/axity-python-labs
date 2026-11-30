"""Reusable deterministic fictional orders and catalog entries."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from .models.customer import Customer
from .models.order import Order
from .models.product import Product


def catalog() -> tuple[Product, ...]:
    """Return independent sample products."""
    return (
        Product("PROD-001", "SKU-001", "Mechanical Keyboard", Decimal(100)),
        Product("PROD-002", "SKU-002", "USB Mouse", Decimal(50)),
        Product("PROD-003", "SKU-003", "USB Cable", Decimal("12.50")),
    )


def sample_order(identifier: str = "ORD-001", *, day: int = 1) -> Order:
    """Build the reference 296.80 MXN order."""
    customer = Customer("CUST-001", "Demo Customer", "customer@example.com")
    instant = datetime(2026, 1, 1, 12, tzinfo=UTC) + timedelta(days=day - 1)
    order = Order(
        identifier, customer, shipping_cost=Decimal(30), clock=lambda: instant
    )
    keyboard, mouse, _ = catalog()
    order.add_product(keyboard, 2, Decimal("0.10"))
    order.add_product(mouse, 1)
    return order
