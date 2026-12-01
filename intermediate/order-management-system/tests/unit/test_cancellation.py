from datetime import UTC, datetime
from decimal import Decimal
from typing import cast
from uuid import uuid4

import pytest

from order_management.exceptions import InvalidOrderStateError, ValidationError
from order_management.models import Order, OrderItem, OrderStatus

pytestmark = pytest.mark.unit
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def order_at(status: OrderStatus) -> Order:
    return Order(
        user_id=uuid4(),
        status=status,
        items=[OrderItem(quantity=2, unit_price=Decimal("10.01"))],
    )


@pytest.mark.parametrize("status", [OrderStatus.PENDING, OrderStatus.CONFIRMED])
def test_cancels_and_preserves_order(status: OrderStatus) -> None:
    order = order_at(status)
    item = order.items[0]
    order.cancel("  Changed my mind  ", NOW)
    assert order.status is OrderStatus.CANCELLED
    assert order.cancellation_reason == "Changed my mind"
    assert order.cancelled_at is not None and order.cancelled_at.tzinfo is UTC
    assert order.cancelled_at == NOW
    assert order.updated_at == NOW
    assert order.cancelled_by_user_id == order.user_id
    assert order.items == [item] and order.total == Decimal("20.02")


@pytest.fixture(params=[OrderStatus.PROCESSING, OrderStatus.COMPLETED])
def started_status(request: pytest.FixtureRequest) -> OrderStatus:
    return cast(OrderStatus, request.param)


def test_cannot_cancel_started_order(started_status: OrderStatus) -> None:
    order = order_at(started_status)
    with pytest.raises(InvalidOrderStateError):
        order.cancel("Changed my mind", NOW)
    assert order.status is started_status and order.cancelled_at is None


@pytest.mark.parametrize("reason", ["", "   ", " four ", "x" * 501])
def test_rejects_invalid_reason(reason: str) -> None:
    order = order_at(OrderStatus.PENDING)
    with pytest.raises(ValidationError):
        order.cancel(reason, NOW)
    assert order.status is OrderStatus.PENDING


def test_retry_preserves_original_audit() -> None:
    order = order_at(OrderStatus.PENDING)
    order.cancel("Changed my mind", NOW)
    order.cancel(" Changed my mind ", NOW.replace(day=2))
    assert order.cancelled_at == order.updated_at == NOW
    with pytest.raises(InvalidOrderStateError):
        order.cancel("Different reason", NOW.replace(day=2))
    assert order.cancellation_reason == "Changed my mind"


def test_legacy_cancellation_has_no_inferred_audit() -> None:
    order = order_at(OrderStatus.CANCELLED)
    with pytest.raises(InvalidOrderStateError, match="audit"):
        order.cancel("Changed my mind", NOW)
    assert (
        order.cancelled_at,
        order.cancellation_reason,
        order.cancelled_by_user_id,
    ) == (None, None, None)


def test_service_uses_locked_owner_lookup_before_transition() -> None:
    from unittest.mock import MagicMock, call, create_autospec, patch

    from sqlalchemy.orm import Session

    from order_management.exceptions import OrderNotFoundError
    from order_management.repositories import OrderRepository
    from order_management.services import OrderService

    order = order_at(OrderStatus.PENDING)
    order_id, outsider = uuid4(), uuid4()
    session = create_autospec(Session, instance=True, spec_set=True)
    transaction = MagicMock()
    transaction.__enter__.return_value = session
    repository = create_autospec(OrderRepository, instance=True, spec_set=True)
    # A test-only dictionary supplies the results for the scoped lookup.
    records = {(order_id, order.user_id): order}
    repository.get_by_id.side_effect = (
        lambda identifier, *, lock, owner_id: records.get((identifier, owner_id))
    )

    with (
        patch("order_management.services.write_transaction", return_value=transaction),
        patch("order_management.services.OrderRepository", return_value=repository),
        patch.object(Order, "cancel", autospec=True) as transition,
    ):
        service = OrderService(session)
        with pytest.raises(OrderNotFoundError):
            service.cancel_order(order_id, outsider, "Changed my mind")
        transition.assert_not_called()
        assert service.cancel_order(order_id, order.user_id, "Changed my mind") is order
        assert transition.call_count == 1
        assert transition.call_args.args[:2] == (order, "Changed my mind")
    assert repository.get_by_id.call_args_list == [
        call(order_id, lock=True, owner_id=outsider),
        call(order_id, lock=True, owner_id=order.user_id),
    ]
