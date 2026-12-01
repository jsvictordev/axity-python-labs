from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, StatementError

from order_management.database import SessionFactory, write_transaction
from order_management.exceptions import (
    DuplicateUserError,
    InactiveUserError,
    InvalidOrderStateError,
    OrderItemNotFoundError,
    OrderNotFoundError,
    PersistenceError,
    UserHasOrdersError,
    UserNotFoundError,
    ValidationError,
)
from order_management.models import Order, OrderItem, OrderStatus, User
from order_management.services import OrderService, UserService
from order_management.validation import ItemInput

pytestmark = [pytest.mark.integration, pytest.mark.regression]


def test_user_crud_and_duplicate_emails(factory: SessionFactory, user: User) -> None:
    service = UserService(factory)
    assert user.email == "demo@examples.com" and user.first_name == "Demo"
    assert service.get_by_email(" DEMO@examples.com ").id == user.id
    assert service.get(user.id).created_at.tzinfo is UTC
    with pytest.raises(DuplicateUserError) as error:
        service.create("DEMO@examples.com", "Different", "Name")
    assert isinstance(error.value.__cause__, IntegrityError)
    peer = service.create("second@example.com", "Second", "Person")
    with pytest.raises(DuplicateUserError):
        service.update(
            peer.id, email=user.email, first_name="Duplicate", last_name="Email"
        )
    updated = service.update(
        user.id, email=" Z@Example.com ", first_name="Updated", last_name=" Name "
    )
    assert (updated.email, updated.first_name, updated.last_name) == (
        "z@example.com",
        "Updated",
        "Name",
    )
    assert updated.updated_at >= user.updated_at
    assert [row.id for row in service.list(limit=1, offset=1)] == [user.id]
    assert not service.deactivate(user.id).is_active
    assert [row.id for row in service.list(active=False)] == [user.id]
    assert service.activate(user.id).is_active
    service.delete(peer.id)
    with pytest.raises(UserNotFoundError):
        service.get(peer.id)
    with pytest.raises(UserNotFoundError):
        service.get_by_email("second@example.com")


@pytest.mark.parametrize(
    ("email", "first", "last"),
    [
        ("not-an-email", "A", "B"),
        ("", "A", "B"),
        ("a@example.org", "", "B"),
        ("a@example.org", "A", "B" * 101),
    ],
)
def test_bad_user_inputs(
    factory: SessionFactory, email: str, first: str, last: str
) -> None:
    with pytest.raises(ValidationError):
        UserService(factory).create(email, first, last)


@pytest.mark.parametrize(
    ("limit", "offset"), [(0, 0), (101, 0), (1, -1), (True, 0), (1, False)]
)
def test_invalid_pagination(factory: SessionFactory, limit: int, offset: int) -> None:
    with pytest.raises(ValidationError):
        UserService(factory).list(limit=limit, offset=offset)
    with pytest.raises(ValidationError):
        OrderService(factory).list(limit=limit, offset=offset)


def test_order_crud_and_delete_orphan(
    factory: SessionFactory, user: User, item: ItemInput
) -> None:
    service = OrderService(factory)
    other_user = UserService(factory).create("another@example.com", "E", "Example")
    first = service.create(user.id, [item], currency=" mxn ", order_number=" DEMO-01 ")
    second = service.create(
        user.id, [replace(item, product_id="CABLE", unit_price=Decimal(0))]
    )
    third = service.create(other_user.id, [item], currency="USD")
    assert first.total_units == 2 and first.total == Decimal("200.02")
    assert second.total == Decimal("0.00")
    assert first.status is OrderStatus.PENDING and first.currency == "MXN"
    assert service.get_by_number("DEMO-01").id == first.id
    assert service.get(first.id).user.id == user.id
    assert {row.id for row in service.list(user_id=user.id)} == {first.id, second.id}
    assert [row.id for row in service.list(status=OrderStatus.PENDING, limit=1)] == [
        third.id
    ]
    assert [row.id for row in service.list(limit=1, offset=1)] == [second.id]
    with pytest.raises(UserHasOrdersError):
        UserService(factory).delete(user.id)
    with pytest.raises(ValidationError, match="retain"):
        service.remove_item(first.id, first.items[0].id)
    with pytest.raises(OrderItemNotFoundError):
        service.update_item(first.id, second.items[0].id, item)
    edited = service.update_item(first.id, first.items[0].id, replace(item, quantity=3))
    assert (
        edited.subtotal == Decimal("300.03") and edited.updated_at >= first.updated_at
    )
    expanded = service.add_item(first.id, replace(item, product_id="MOUSE", quantity=1))
    assert expanded.total_units == 4
    orphan = next(part.id for part in expanded.items if part.product_id == "MOUSE")
    assert service.remove_item(first.id, orphan).total_units == 3
    with factory() as session:
        assert session.get(OrderItem, orphan) is None
        assert len(session.get_one(User, user.id).orders) == 2
    service.delete(first.id)
    with factory() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(OrderItem)
                .where(OrderItem.order_id == first.id)
            )
            == 0
        )
    with pytest.raises(OrderNotFoundError):
        service.get(first.id)
    with pytest.raises(OrderNotFoundError):
        service.get_by_number("MISSING")


def test_order_state_and_user_restrictions(
    factory: SessionFactory, user: User, item: ItemInput
) -> None:
    service = OrderService(factory)
    with pytest.raises(UserNotFoundError):
        service.create(uuid4(), [item])
    with pytest.raises(ValidationError, match="at least"):
        service.create(user.id, [])
    with pytest.raises(ValidationError, match="MXN"):
        service.create(user.id, [item], currency="JPY")
    order = service.create(user.id, [item])
    with pytest.raises(InvalidOrderStateError):
        service.advance(order.id, OrderStatus.CANCELLED)
    with pytest.raises(InvalidOrderStateError):
        service.advance(order.id, OrderStatus.COMPLETED)
    for status in (
        OrderStatus.CONFIRMED,
        OrderStatus.PROCESSING,
        OrderStatus.COMPLETED,
    ):
        assert service.advance(order.id, status).status is status
    for action in (
        lambda: service.add_item(order.id, item),
        lambda: service.update_item(order.id, order.items[0].id, item),
        lambda: service.remove_item(order.id, order.items[0].id),
        lambda: service.delete(order.id),
    ):
        with pytest.raises(InvalidOrderStateError):
            action()
    UserService(factory).deactivate(user.id)
    with pytest.raises(InactiveUserError):
        service.create(user.id, [item])
    assert service.get(order.id).status is OrderStatus.COMPLETED


@pytest.mark.parametrize(
    ("quantity", "price", "identifier", "name"),
    [
        (0, "0", "A", "Item"),
        (-1, "0", "A", "Item"),
        (True, "0", "A", "Item"),
        (2_147_483_648, "0", "A", "Item"),
        (1, "-1", "A", "Item"),
        (1, "NaN", "A", "Item"),
        (1, "Infinity", "A", "Item"),
        (1, "10000000000", "A", "Item"),
        (1, "1", "../", "Item"),
        (1, "1", "A", ""),
    ],
)
def test_invalid_line(
    factory: SessionFactory,
    user: User,
    quantity: int,
    price: str,
    identifier: str,
    name: str,
) -> None:
    with pytest.raises(ValidationError):
        OrderService(factory).create(
            user.id, [ItemInput(identifier, name, quantity, Decimal(price))]
        )
    assert OrderService(factory).list() == []


def test_database_rejects_invalid_rows_after_flush(
    factory: SessionFactory, user: User, item: ItemInput
) -> None:
    with (
        pytest.raises(PersistenceError) as error,
        write_transaction(factory) as session,
    ):
        order = Order(
            user_id=user.id,
            order_number="ROLLBACK",
            items=[
                OrderItem(
                    product_id="P",
                    product_name="Valid",
                    quantity=1,
                    unit_price=Decimal("2.00"),
                )
            ],
        )
        session.add(order)
        session.flush()
        assert order.id and order.items[0].id
        order.items.append(
            OrderItem(
                product_id="INVALID",
                product_name="Invalid",
                quantity=0,
                unit_price=Decimal(1),
            )
        )
        session.flush()
    assert isinstance(error.value.__cause__, IntegrityError)
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Order)) == 0
        assert session.scalar(select(func.count()).select_from(OrderItem)) == 0
    assert OrderService(factory).create(user.id, [item]).total == Decimal("200.02")


def test_timestamp_normalizes_offsets_and_rejects_naive(
    factory: SessionFactory, user: User
) -> None:
    eastern = timezone(timedelta(hours=-5))
    stamp = datetime(2026, 1, 1, 9, tzinfo=eastern)
    with write_transaction(factory) as session:
        user_in_session = session.get_one(User, user.id)
        user_in_session.created_at = stamp
    result = UserService(factory).get(user.id)
    assert result.created_at == datetime(2026, 1, 1, 14, tzinfo=UTC)
    assert result.created_at.tzinfo is UTC
    with (
        pytest.raises(PersistenceError) as error,
        write_transaction(factory) as session,
    ):
        session.get_one(User, user.id).created_at = stamp.replace(tzinfo=None)
        session.flush()
    assert isinstance(error.value.__cause__, StatementError)
