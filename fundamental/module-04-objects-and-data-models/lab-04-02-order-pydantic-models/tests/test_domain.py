from collections.abc import Callable
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from typing import cast

import pytest

from conftest import catalog, sample_order
from lab_04_02_order_pydantic_models.domain.customer import Customer
from lab_04_02_order_pydantic_models.domain.enums import OrderStatus as Status
from lab_04_02_order_pydantic_models.domain.exceptions import (
    DomainError,
    InvalidMoneyError,
    InvalidOrderError,
    InvalidOrderStatusTransitionError,
    OrderItemNotFoundError,
    OrderModificationNotAllowedError,
)
from lab_04_02_order_pydantic_models.domain.money import (
    MoneyInput,
    decimal_value,
    money,
    rate,
)
from lab_04_02_order_pydantic_models.domain.order import Order
from lab_04_02_order_pydantic_models.domain.order_item import OrderItem
from lab_04_02_order_pydantic_models.domain.product import Product

STAMP = datetime(2026, 1, 1, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1.005", "1.01"),
        (2, "2.00"),
        (Decimal("0.004"), "0.00"),
        (Decimal("-0"), "0.00"),
    ],
)
def test_money_rounds_to_cents(value: object, expected: str) -> None:
    assert str(money(cast(MoneyInput, value))) == expected


@pytest.mark.parametrize(
    "value", [True, False, None, 0.1, "oops", "NaN", "sNaN", "Infinity", "-Infinity"]
)
def test_decimal_rejects_inexact_or_invalid_values(value: object) -> None:
    with pytest.raises(InvalidMoneyError):
        decimal_value(cast(MoneyInput, value))


@pytest.mark.parametrize(
    ("function", "value"),
    [
        (money, "-0.001"),
        (money, "1e100"),
        (rate, "-0.01"),
        (rate, "1.01"),
    ],
)
def test_monetary_bounds(
    function: Callable[[MoneyInput], Decimal], value: object
) -> None:
    with pytest.raises(InvalidMoneyError):
        function(cast(MoneyInput, value))


def test_customer_identity_and_normalization() -> None:
    first = Customer(" C1 ", " Demo ", "demo@Example.COM ")
    second = Customer("C1", "Another", "other@example.com")
    assert (first.id, first.name, first.email) == ("C1", "Demo", "demo@example.com")
    assert first == second and first is not second and hash(first) == hash(second)
    assert first != replace(second, id="C2")
    assert first.email not in repr(first)


@pytest.mark.parametrize(
    ("field", "value"), [("id", ""), ("id", 5), ("name", "  "), ("email", "bad")]
)
def test_customer_validation(field: str, value: object) -> None:
    data = {"id": "C1", "name": "Example", "email": "demo@example.com"}
    with pytest.raises(DomainError):
        cast(Callable[..., Customer], Customer)(**(data | {field: value}))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", None),
        ("sku", ""),
        ("name", ""),
        ("unit_price", "-1"),
        ("unit_price", "Infinity"),
        ("currency", "JPY"),
        ("active", 1),
    ],
)
def test_invalid_products(field: str, value: object) -> None:
    data = {"id": "P1", "sku": "SKU", "name": "Product", "unit_price": 0}
    with pytest.raises(DomainError):
        cast(Callable[..., Product], Product)(**(data | {field: value}))


def test_immutable_snapshot_and_discount_rounding() -> None:
    product = Product(" P1 ", " SKU ", " Product ", Decimal(0), " mxn ")
    assert product.active and product.unit_price == Decimal("0.00")
    product.reprice("0.105")
    line = OrderItem.from_product(product, 3, Decimal("0.50"))
    product.reprice("20")
    product.deactivate()
    assert (line.sku, line.product_name, line.currency) == ("SKU", "Product", "MXN")
    assert [
        str(value)
        for value in (line.unit_price, line.subtotal, line.discount_amount, line.total)
    ] == ["0.11", "0.33", "0.17", "0.16"]
    assert replace(line, discount_rate=Decimal(0)).total == Decimal("0.33")
    assert replace(line, discount_rate=Decimal(1)).total == Decimal("0.00")
    with pytest.raises(FrozenInstanceError):
        line.quantity = 5  # type: ignore[misc]
    with pytest.raises(InvalidOrderError, match="Inactive"):
        OrderItem.from_product(product, 1)


@pytest.mark.parametrize("quantity", [0, -1, True, False, 2.0, "2", None])
def test_invalid_quantity(quantity: object) -> None:
    with pytest.raises(DomainError):
        OrderItem.from_product(catalog()[0], cast(int, quantity))


def test_reference_calculations_and_dunders(order: Order) -> None:
    assert (
        order.status == Status.DRAFT and order.created_at == order.updated_at == STAMP
    )
    assert [
        str(value)
        for value in (
            order.subtotal,
            order.discount_amount,
            order.net_subtotal,
            order.tax_amount,
            order.shipping_cost,
            order.total,
        )
    ] == ["250.00", "20.00", "230.00", "36.80", "30.00", "296.80"]
    assert order.item_count == len(order) == 2
    assert order.total_quantity == 3 and list(order) == list(order.items)
    assert "PROD-001" in order and "missing" not in order and 1 not in order
    assert "296.80 MXN" in str(order) and "ORD-001" in repr(order)


def test_empty_orders_and_independent_collections(order: Order) -> None:
    first, second = Order("A", order.customer), Order("B", order.customer)
    assert first.is_empty and first.can_modify and first.total == 0
    assert first.created_at.tzinfo is UTC
    first.add_product(catalog()[0], 2)
    assert second.is_empty and not first.is_empty
    snapshot = first.items
    first.remove_item("PROD-001")
    assert snapshot and first.items == ()
    with pytest.raises(FrozenInstanceError):
        first.status = Status.PAID  # pyright: ignore[reportAttributeAccessIssue]


@pytest.mark.parametrize("arguments", [{"customer": None}, {"clock": 8}, {"id": ""}])
def test_invalid_order_configuration(
    order: Order, arguments: dict[str, object]
) -> None:
    with pytest.raises(DomainError):
        cast(Callable[..., Order], Order)(
            **({"id": "A", "customer": order.customer} | arguments)
        )


@pytest.mark.parametrize("stamp", [datetime(2026, 1, 1), "2026-01-01"])
def test_clock_requires_aware_datetime(order: Order, stamp: object) -> None:
    with pytest.raises(DomainError):
        Order("TIMED", order.customer, clock=lambda: cast(datetime, stamp))


def test_order_mutations_and_timezone(order: Order) -> None:
    local = STAMP.astimezone(timezone(timedelta(hours=-6)))
    clock = iter(local + timedelta(minutes=n) for n in range(6))
    draft = Order("A", order.customer, clock=clock.__next__)
    draft.add_product(catalog()[0], 2)
    draft.update_quantity("PROD-001", 3)
    draft.apply_discount("PROD-001", Decimal("0.25"))
    draft.update_shipping("10.005")
    draft.transition_to(Status.PENDING)
    assert draft.get_item(" PROD-001 ").quantity == 3
    assert draft.get_item("PROD-001").discount_rate == Decimal("0.25")
    assert draft.shipping_cost == Decimal("10.01")
    assert draft.created_at == STAMP and draft.updated_at == STAMP + timedelta(
        minutes=5
    )
    assert draft.created_at.tzinfo is draft.updated_at.tzinfo is UTC


def test_backward_clock_is_atomic(order: Order) -> None:
    clock = iter([STAMP, STAMP - timedelta(seconds=1)])
    draft = Order("A", order.customer, clock=clock.__next__)
    with pytest.raises(InvalidOrderError, match="backwards"):
        draft.add_product(catalog()[0], 1)
    assert draft.items == () and draft.updated_at == STAMP


def test_duplicate_policy_and_atomic_invalid_changes(order: Order) -> None:
    line = order.items[0]
    order.add_item(replace(line, quantity=1))
    assert order.item_count == 2 and order.get_item(line.product_id).quantity == 3
    before = (order.items, order.updated_at, order.shipping_cost)
    for operation, args, error in [
        (order.add_item, (replace(line, unit_price=Decimal(1)),), InvalidOrderError),
        (order.add_item, (replace(line, currency="USD"),), InvalidOrderError),
        (order.add_item, (None,), InvalidOrderError),
        (order.remove_item, ("missing",), OrderItemNotFoundError),
        (order.update_quantity, (line.product_id, 0), DomainError),
        (order.apply_discount, (line.product_id, "1.1"), DomainError),
        (order.update_shipping, ("-3",), DomainError),
    ]:
        with pytest.raises(error):
            cast(Callable[..., None], operation)(*args)
        assert (order.items, order.updated_at, order.shipping_cost) == before


def test_order_states_and_modification_rules(order: Order) -> None:
    draft = Order("A", order.customer, clock=lambda: STAMP)
    with pytest.raises(InvalidOrderStatusTransitionError, match="empty"):
        draft.transition_to(Status.PENDING)
    with pytest.raises(InvalidOrderStatusTransitionError):
        draft.transition_to(cast(Status, "PENDING"))
    with pytest.raises(InvalidOrderStatusTransitionError):
        order.transition_to(Status.PAID)
    for status in (
        Status.PENDING,
        Status.CONFIRMED,
        Status.PAID,
        Status.SHIPPED,
        Status.DELIVERED,
    ):
        assert status in Order.allowed_transitions(order.status)
        order.transition_to(status)
        assert order.status is status and not order.can_modify
    line = order.items[0]
    for operation, args in [
        (order.add_product, (catalog()[0], 1)),
        (order.add_item, (line,)),
        (order.remove_item, (line.product_id,)),
        (order.update_quantity, (line.product_id, 3)),
        (order.apply_discount, (line.product_id, 0)),
        (order.update_shipping, (0,)),
    ]:
        with pytest.raises(OrderModificationNotAllowedError):
            cast(Callable[..., None], operation)(*args)
    with pytest.raises(InvalidOrderStatusTransitionError):
        order.transition_to(Status.CANCELLED)


@pytest.mark.parametrize(
    "steps", [(), (Status.PENDING,), (Status.PENDING, Status.CONFIRMED)]
)
def test_cancellation_is_terminal(order: Order, steps: tuple[Status, ...]) -> None:
    for status in steps:
        order.transition_to(status)
    order.transition_to(Status.CANCELLED)
    assert Order.allowed_transitions(order.status) == ()
    with pytest.raises(InvalidOrderStatusTransitionError):
        order.transition_to(Status.DRAFT)


def test_order_identity_contract(order: Order) -> None:
    other = sample_order()
    other.update_quantity("PROD-001", 10)
    assert order == other and order is not other
    assert order != sample_order("ORD-002")
    assert order.__eq__(1) is NotImplemented and order != 1
    with pytest.raises(TypeError):
        hash(order)
    with pytest.raises(TypeError):
        assert order < other  # type: ignore[operator]
