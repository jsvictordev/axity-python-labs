from collections.abc import Callable
from datetime import UTC, datetime
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from order_management.database import SessionFactory
from order_management.exceptions import (
    InvalidOrderStateError,
    OrderNotFoundError,
    PersistenceError,
)
from order_management.models import Order, OrderStatus, User
from order_management.services import OrderService, UserService
from order_management.validation import ItemInput

pytestmark = pytest.mark.integration


@pytest.fixture
def orders(factory: SessionFactory) -> OrderService:
    return OrderService(factory)


@pytest.fixture
def order_factory(
    orders: OrderService, user: User, item: ItemInput
) -> Callable[[], Order]:
    def create() -> Order:
        return orders.create(user.id, [item])

    return create


@pytest.mark.security
def test_cancel_persists_owned_order(
    factory: SessionFactory,
    user: User,
    orders: OrderService,
    order_factory: Callable[[], Order],
    fixed_datetime: datetime,
) -> None:
    peer = UserService(factory).create("peer@example.org", "Peer", "Fixture")
    order = order_factory()
    for order_id, actor in ((order.id, peer.id), (uuid4(), user.id)):
        with pytest.raises(OrderNotFoundError):
            orders.cancel_order(order_id, actor, "Changed my mind")
    with patch(
        "order_management.services.utc_now", return_value=fixed_datetime
    ) as clock:
        cancelled = orders.cancel_order(order.id, user.id, "Changed my mind")
        clock.assert_called_once_with()
    saved = orders.get(order.id)
    assert saved.status is cancelled.status is OrderStatus.CANCELLED
    assert saved.cancelled_at == saved.updated_at == fixed_datetime
    assert saved.cancelled_at is not None and saved.cancelled_at.tzinfo is UTC
    assert saved.cancelled_by_user_id == user.id
    assert saved.cancellation_reason == "Changed my mind"
    assert saved.items[0].id == order.items[0].id and saved.total == order.total
    write = Mock()
    event.listen(factory, "after_flush", write)
    try:
        assert (
            orders.cancel_order(order.id, user.id, " Changed my mind ").updated_at
            == fixed_datetime
        )
        write.assert_not_called()
    finally:
        event.remove(factory, "after_flush", write)


def test_cancel_rolls_back_after_flush(
    factory: SessionFactory,
    user: User,
    orders: OrderService,
    order_factory: Callable[[], Order],
) -> None:
    order = order_factory()

    def fail_after_flush(session: Session, _: object) -> None:
        persisted_status = (
            session.connection()
            .exec_driver_sql("SELECT status FROM orders")
            .scalar_one()
        )
        assert persisted_status == "cancelled"
        raise SQLAlchemyError("injected post-flush failure")

    event.listen(factory, "after_flush", fail_after_flush)
    try:
        with pytest.raises(PersistenceError):
            orders.cancel_order(order.id, user.id, "Changed my mind")
    finally:
        event.remove(factory, "after_flush", fail_after_flush)
    saved = orders.get(order.id)
    assert saved.status is OrderStatus.PENDING
    assert (
        saved.cancelled_at,
        saved.cancellation_reason,
        saved.cancelled_by_user_id,
    ) == (None, None, None)
    assert saved.updated_at == order.updated_at
    assert saved.items[0].id == order.items[0].id and saved.total == order.total


@pytest.mark.regression
def test_cancelled_order_rejects_all_mutations(
    user: User,
    item: ItemInput,
    orders: OrderService,
    order_factory: Callable[[], Order],
) -> None:
    order = order_factory()
    saved = orders.cancel_order(order.id, user.id, "Changed my mind")
    item_id = order.items[0].id
    mutations: list[Callable[[], object]] = [
        lambda: orders.replace(order.id, [item], currency="USD", owner_id=user.id),
        lambda: orders.add_item(order.id, item),
        lambda: orders.update_item(order.id, item_id, item),
        lambda: orders.patch_item(order.id, item_id, quantity=7),
        lambda: orders.remove_item(order.id, item_id),
        lambda: orders.delete(order.id),
        lambda: orders.advance(order.id, OrderStatus.CONFIRMED),
    ]
    for mutation in mutations:
        with pytest.raises(InvalidOrderStateError):
            mutation()
    after = orders.get(order.id)
    assert after.updated_at == saved.updated_at
    assert after.status is OrderStatus.CANCELLED
    assert after.total == saved.total
