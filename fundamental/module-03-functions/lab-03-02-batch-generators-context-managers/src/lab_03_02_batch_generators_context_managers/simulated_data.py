"""A deterministic stream of synthetic commercial orders."""

from collections.abc import Iterator
from typing import TypedDict

from .validators import STATUSES, validate_record_count


class Order(TypedDict):
    """A synthetic order with a unit price in integer cents."""

    id: int
    customer_id: int
    product_id: int
    quantity: int
    unit_price_cents: int
    status: str


def generate_orders(count: int) -> Iterator[Order]:
    """Yield deterministic orders, validating count on first consumption."""
    for index in range(validate_record_count(count)):
        yield {
            "id": index + 1,
            "customer_id": 1001 + index % 100,
            "product_id": 2001 + index % 50,
            "quantity": 1 + index % 5,
            "unit_price_cents": 100 + (index * 173) % 50_000,
            "status": STATUSES[index % len(STATUSES)],
        }
