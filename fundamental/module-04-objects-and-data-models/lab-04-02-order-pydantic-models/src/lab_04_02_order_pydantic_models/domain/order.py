"""Order aggregate, lifecycle, and monetary calculations."""

from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import datetime
from decimal import Decimal
from typing import ClassVar, NotRequired, TypedDict, Unpack

from .customer import Customer
from .enums import OrderStatus
from .exceptions import (
    InvalidOrderError,
    InvalidOrderStatusTransitionError,
    OrderItemNotFoundError,
    OrderModificationNotAllowedError,
)
from .money import DEFAULT_TAX, ZERO, MoneyInput, money, rate
from .order_item import OrderItem
from .product import Product
from .protocols import Clock
from .validators import aware_datetime, currency_code, text, utc_now

_TRANSITIONS = {
    OrderStatus.DRAFT: (OrderStatus.PENDING, OrderStatus.CANCELLED),
    OrderStatus.PENDING: (OrderStatus.CONFIRMED, OrderStatus.CANCELLED),
    OrderStatus.CONFIRMED: (OrderStatus.PAID, OrderStatus.CANCELLED),
    OrderStatus.PAID: (OrderStatus.SHIPPED,),
    OrderStatus.SHIPPED: (OrderStatus.DELIVERED,),
}


class _ItemChanges(TypedDict):
    quantity: NotRequired[int]
    discount_rate: NotRequired[Decimal]


@dataclass(frozen=True, eq=False)
class Order:
    """An identity-based aggregate editable through its domain methods."""

    DEFAULT_CURRENCY: ClassVar[str] = "MXN"
    id: str
    customer: Customer
    currency: str = DEFAULT_CURRENCY
    tax_rate: Decimal = DEFAULT_TAX
    shipping_cost: Decimal = ZERO
    clock: Clock = field(default=utc_now, repr=False)
    status: OrderStatus = field(init=False, default=OrderStatus.DRAFT)
    created_at: datetime = field(init=False)
    updated_at: datetime = field(init=False)
    _items: dict[str, OrderItem] = field(init=False, default_factory=dict, repr=False)
    # Python's unhashable sentinel overrides object's callable signature.
    __hash__ = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", text(self.id, "Order ID"))
        if not isinstance(self.customer, Customer):
            raise InvalidOrderError("Order requires a Customer.")
        object.__setattr__(self, "currency", currency_code(self.currency))
        object.__setattr__(self, "tax_rate", rate(self.tax_rate))
        object.__setattr__(self, "shipping_cost", money(self.shipping_cost))
        if not callable(self.clock):
            raise InvalidOrderError("Clock must be callable.")
        stamp = aware_datetime(self.clock())
        object.__setattr__(self, "created_at", stamp)
        object.__setattr__(self, "updated_at", stamp)

    def __eq__(self, other: object) -> bool:
        """Compare order IDs for this entity type."""
        if not isinstance(other, Order) or type(other) is not type(self):
            return NotImplemented
        return self.id == other.id

    def __str__(self) -> str:
        """Summarize state and total for display."""
        return f"{self.id} [{self.status}] — {self.total:.2f} {self.currency}"

    def __len__(self) -> int:
        """Return the number of distinct order lines."""
        return len(self._items)

    def __iter__(self) -> Iterator[OrderItem]:
        """Iterate over a snapshot of the lines."""
        return iter(self.items)

    def __contains__(self, product_id: object) -> bool:
        """Check membership by product ID."""
        return isinstance(product_id, str) and product_id in self._items

    @property
    def items(self) -> tuple[OrderItem, ...]:
        """Expose immutable lines without exposing the collection."""
        return tuple(self._items.values())

    @property
    def item_count(self) -> int:
        """Return the number of distinct lines."""
        return len(self)

    @property
    def is_empty(self) -> bool:
        """Whether the order lacks lines."""
        return not self._items

    @property
    def can_modify(self) -> bool:
        """Whether the order is still a draft."""
        return self.status == OrderStatus.DRAFT

    @property
    def total_quantity(self) -> int:
        """Total product units across all lines."""
        return sum(item.quantity for item in self._items.values())

    @property
    def subtotal(self) -> Decimal:
        """Sum line subtotals before discounts."""
        return sum((item.subtotal for item in self._items.values()), ZERO)

    @property
    def discount_amount(self) -> Decimal:
        """Sum discounts rounded individually at the line level."""
        return sum((item.discount_amount for item in self._items.values()), ZERO)

    @property
    def net_subtotal(self) -> Decimal:
        """Subtotal after line discounts."""
        return self.subtotal - self.discount_amount

    @property
    def tax_amount(self) -> Decimal:
        """Round the tax on the net subtotal, excluding shipping."""
        return self._tax_on(self.net_subtotal)

    @property
    def total(self) -> Decimal:
        """Return the final amount including taxes and shipping."""
        net = self.net_subtotal
        return net + self._tax_on(net) + self.shipping_cost

    def _tax_on(self, net: Decimal) -> Decimal:
        return money(net * self.tax_rate)

    def _require_draft(self) -> None:
        if not self.can_modify:
            raise OrderModificationNotAllowedError("Only draft orders can be edited.")

    def _touch(self) -> None:
        stamp = aware_datetime(self.clock())
        if stamp < self.updated_at:
            raise InvalidOrderError("Clock cannot move backwards for this order.")
        object.__setattr__(self, "updated_at", stamp)

    def get_item(self, product_id: str) -> OrderItem:
        """Return the line for a product ID."""
        try:
            return self._items[text(product_id, "Product ID")]
        except KeyError as error:
            raise OrderItemNotFoundError(
                f"No item for product {product_id}."
            ) from error

    def add_product(
        self, product: Product, quantity: int, discount_rate: Decimal = ZERO
    ) -> None:
        """Add a snapshot of an active catalog product."""
        self._require_draft()
        self.add_item(OrderItem.from_product(product, quantity, discount_rate))

    def add_item(self, item: OrderItem) -> None:
        """Add a line or merge quantities when all commercial terms match."""
        self._require_draft()
        if not isinstance(item, OrderItem) or item.currency != self.currency:
            raise InvalidOrderError("Item must be an OrderItem in the order currency.")
        current = self._items.get(item.product_id)
        if current is not None:
            if replace(current, quantity=item.quantity) != item:
                raise InvalidOrderError("Duplicate product has conflicting terms.")
            item = replace(current, quantity=current.quantity + item.quantity)
        self._touch()
        self._items[item.product_id] = item

    def remove_item(self, product_id: str) -> None:
        """Remove an existing line."""
        self._require_draft()
        item = self.get_item(product_id)
        self._touch()
        del self._items[item.product_id]

    def _replace_item(self, product_id: str, **changes: Unpack[_ItemChanges]) -> None:
        self._require_draft()
        updated = replace(self.get_item(product_id), **changes)
        self._touch()
        self._items[updated.product_id] = updated

    def update_quantity(self, product_id: str, quantity: int) -> None:
        """Replace the quantity of a line."""
        self._replace_item(product_id, quantity=quantity)

    def apply_discount(self, product_id: str, discount_rate: Decimal) -> None:
        """Replace the discount of a line."""
        self._replace_item(product_id, discount_rate=discount_rate)

    def update_shipping(self, cost: MoneyInput) -> None:
        """Set the shipping cost while the order is a draft."""
        self._require_draft()
        amount = money(cost)
        self._touch()
        object.__setattr__(self, "shipping_cost", amount)

    @staticmethod
    def allowed_transitions(status: OrderStatus) -> tuple[OrderStatus, ...]:
        """List the lifecycle steps available from a given state."""
        return _TRANSITIONS.get(status, ())

    def transition_to(self, status: OrderStatus) -> None:
        """Apply a valid lifecycle transition and update the timestamp."""
        if not isinstance(
            status, OrderStatus
        ) or status not in self.allowed_transitions(self.status):
            raise InvalidOrderStatusTransitionError(
                f"Cannot move from {self.status} to {status}."
            )
        if status == OrderStatus.PENDING and self.is_empty:
            raise InvalidOrderStatusTransitionError(
                "An empty order cannot be submitted."
            )
        self._touch()
        object.__setattr__(self, "status", status)
