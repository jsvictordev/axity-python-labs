"""Contrast a handwritten object with generated dataclass methods."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from operator import attrgetter

from ..models.order import Order


class RegularLabel:
    """A label with a handwritten constructor and representation."""

    def __init__(self, code: str):
        self.code = code

    def __repr__(self) -> str:
        """Display the label as constructor syntax."""
        return f"RegularLabel(code={self.code!r})"


@dataclass(slots=True)
class DataLabel:
    """A mutable label with generated constructor, repr, and equality."""

    code: str


@dataclass(order=True, frozen=True, slots=True)
class OrderRank:
    """An orderable value whose key defines both ordering and equality."""

    total: Decimal
    created_at: datetime
    label: str = field(compare=False)

    @classmethod
    def from_order(cls, order: Order) -> "OrderRank":
        """Take an order's current value for comparison."""
        return cls(order.total, order.created_at, order.id)


def sort_orders(orders: list[Order], by: str) -> list[Order]:
    """Sort by an explicit business attribute without ordering the entity."""
    if by not in ("total", "created_at", "total_quantity", "id"):
        raise ValueError("Unknown order sort key.")
    return sorted(orders, key=attrgetter(by))
