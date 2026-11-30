"""Small eager and lazy queries over synthetic orders."""

from collections.abc import Iterable, Iterator

from .simulated_data import Order


def completed_ids(orders: Iterable[Order]) -> list[int]:
    """Collect the IDs of completed orders."""
    return [order["id"] for order in orders if order["status"] == "completed"]


def quantities_by_id(orders: Iterable[Order]) -> dict[int, int]:
    """Index quantities by order ID, keeping the last duplicate."""
    return {order["id"]: order["quantity"] for order in orders}


def unique_customers(orders: Iterable[Order]) -> set[int]:
    """Collect distinct customer IDs."""
    return {order["customer_id"] for order in orders}


def order_amounts(orders: Iterable[Order]) -> Iterator[int]:
    """Calculate each amount in cents as the consumer requests it."""
    return (order["quantity"] * order["unit_price_cents"] for order in orders)
