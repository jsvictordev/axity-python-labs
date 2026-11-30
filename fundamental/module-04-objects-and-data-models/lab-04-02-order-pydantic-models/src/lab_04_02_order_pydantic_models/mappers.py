"""Explicit mappings between external contracts and the order aggregate."""

from typing import cast
from uuid import uuid4

from .domain.customer import Customer
from .domain.order import Order
from .domain.order_item import OrderItem
from .domain.protocols import Clock, IDFactory
from .domain.validators import utc_now
from .schemas.customer import CustomerIn, CustomerOut
from .schemas.order_in import OrderIn
from .schemas.order_item import Currency, OrderItemIn, OrderItemOut
from .schemas.order_out import OrderOut


def new_order_id() -> str:
    """Generate a unique order identifier."""
    return f"ORD-{uuid4()}"


def customer_in_to_entity(customer: CustomerIn) -> Customer:
    """Build a domain customer from validated contact data."""
    return Customer(customer.id, customer.name, customer.email)


def order_item_in_to_entity(item: OrderItemIn) -> OrderItem:
    """Build an immutable domain snapshot."""
    return OrderItem(
        item.product_id,
        item.sku,
        item.product_name,
        item.quantity,
        item.unit_price,
        item.currency,
        item.discount_rate,
    )


def order_in_to_entity(
    order_in: OrderIn,
    *,
    id_factory: IDFactory = new_order_id,
    clock: Clock = utc_now,
) -> Order:
    """Create a draft and apply every line via domain rules."""
    order = Order(
        id_factory(),
        customer_in_to_entity(order_in.customer),
        currency=order_in.currency,
        tax_rate=order_in.tax_rate,
        shipping_cost=order_in.shipping_cost,
        clock=clock,
    )
    for item in order_in.items:
        order.add_item(order_item_in_to_entity(item))
    return order


def order_item_to_out(item: OrderItem) -> OrderItemOut:
    """Project a line with the amounts calculated by the domain."""
    return OrderItemOut(
        product_id=item.product_id,
        sku=item.sku,
        product_name=item.product_name,
        quantity=item.quantity,
        unit_price=item.unit_price,
        currency=cast(Currency, item.currency),
        discount_rate=item.discount_rate,
        subtotal=item.subtotal,
        discount_amount=item.discount_amount,
        total=item.total,
    )


def order_to_out(order: Order) -> OrderOut:
    """Project the domain order and its derived statistics."""
    customer = order.customer
    return OrderOut(
        id=order.id,
        customer=CustomerOut(id=customer.id, name=customer.name, email=customer.email),
        items=tuple(order_item_to_out(item) for item in order),
        status=order.status,
        currency=cast(Currency, order.currency),
        item_count=order.item_count,
        total_quantity=order.total_quantity,
        subtotal=order.subtotal,
        discount_amount=order.discount_amount,
        net_subtotal=order.net_subtotal,
        tax_rate=order.tax_rate,
        tax_amount=order.tax_amount,
        shipping_cost=order.shipping_cost,
        total=order.total,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )
