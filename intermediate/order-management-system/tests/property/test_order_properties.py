from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import ValidationError as SchemaError

from order_management.exceptions import InvalidOrderStateError, ValidationError
from order_management.models import Order, OrderStatus
from order_management.schemas.contracts import OrderCancelRequest
from order_management.validation import MAX_PRICE, ItemInput, build_item

pytestmark = [pytest.mark.unit, pytest.mark.property]
NOW = datetime(2026, 1, 1, tzinfo=UTC)
OWNER = UUID(int=1)
prices = st.decimals(min_value=0, max_value=MAX_PRICE, places=2)
quantities = st.integers(min_value=1, max_value=2_147_483_647)
items = st.builds(ItemInput, st.just("P"), st.just("Product"), quantities, prices)
reasons = st.text(
    alphabet=st.characters(codec="utf-8", exclude_characters="\x00"),
    min_size=5,
    max_size=500,
).filter(lambda text: len(text.strip()) >= 5)


@given(price=prices, quantity=quantities, larger=quantities)
@example(price=Decimal("0.00"), quantity=1, larger=2)
def test_subtotal_properties(price: Decimal, quantity: int, larger: int) -> None:
    original = build_item(ItemInput("P", "Product", quantity, price))
    increased = build_item(ItemInput("P", "Product", max(quantity, larger), price))
    assert increased.subtotal >= original.subtotal >= 0
    assert original.subtotal == price * quantity
    assert (
        original.subtotal
        == build_item(ItemInput("P", "Product", quantity, price)).subtotal
    )
    assert build_item(ItemInput("P", "Product", quantity, Decimal("0"))).subtotal == 0


@given(lines=st.lists(items, min_size=1, max_size=12))
def test_aggregate_matches_line_totals(lines: list[ItemInput]) -> None:
    order = Order(items=[build_item(line) for line in lines])
    assert order.total_units == sum(line.quantity for line in lines)
    assert (
        order.total
        == order.subtotal
        == sum((line.unit_price * line.quantity for line in lines), Decimal("0.00"))
    )


@given(
    lines=st.lists(items, min_size=1, max_size=12),
    reason=reasons,
    status=st.sampled_from([OrderStatus.PENDING, OrderStatus.CONFIRMED]),
)
def test_cancellation_preserves_order_and_is_idempotent(
    lines: list[ItemInput], reason: str, status: OrderStatus
) -> None:
    snapshots = tuple(build_item(line) for line in lines)
    order = Order(user_id=OWNER, status=status, items=list(snapshots))
    total = order.total
    order.cancel(f" {reason} ", NOW)
    order.cancel(reason.strip(), NOW.replace(day=2))
    assert order.status is OrderStatus.CANCELLED
    assert tuple(order.items) == snapshots and order.total == total
    assert order.cancelled_at == order.updated_at == NOW
    assert order.cancelled_by_user_id == OWNER
    assert order.cancellation_reason == reason.strip()


@given(
    reason=reasons,
    status=st.sampled_from([OrderStatus.PROCESSING, OrderStatus.COMPLETED]),
)
def test_started_orders_reject_every_valid_reason(
    reason: str, status: OrderStatus
) -> None:
    order = Order(user_id=OWNER, status=status)
    with pytest.raises(InvalidOrderStateError):
        order.cancel(reason, NOW)
    assert order.status is status and order.cancelled_at is None


@given(
    reason=st.one_of(
        st.text(max_size=4), st.text(alphabet="x", min_size=501, max_size=520)
    )
)
@example(reason="Valid length\x00with NUL")
def test_invalid_reasons_rejected_at_domain_and_transport(reason: str) -> None:
    with pytest.raises(SchemaError):
        OrderCancelRequest(reason=reason)
    order = Order(user_id=OWNER, status=OrderStatus.PENDING)
    with pytest.raises(ValidationError):
        order.cancel(reason, NOW)
    assert order.status is OrderStatus.PENDING


@given(
    quantity=st.one_of(st.integers(max_value=0), st.integers(min_value=2_147_483_648))
)
@example(quantity=0)
def test_invalid_quantities(quantity: int) -> None:
    with pytest.raises(ValidationError):
        build_item(ItemInput("P", "Product", quantity, Decimal("1.00")))


@given(
    price=st.one_of(
        st.decimals(max_value=Decimal("-0.01"), places=2, allow_infinity=False),
        st.just(MAX_PRICE + Decimal("0.01")),
        st.sampled_from([Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")]),
    )
)
@example(price=Decimal("NaN"))
def test_invalid_prices(price: Decimal) -> None:
    with pytest.raises(ValidationError):
        build_item(ItemInput("P", "Product", 1, price))


@given(reason=reasons, owner=st.uuids())
@example(reason="áéíóú", owner=OWNER)
@example(reason="x" * 500, owner=OWNER)
def test_valid_reason_normalization_and_uuid(reason: str, owner: UUID) -> None:
    order = Order(user_id=owner, status=OrderStatus.PENDING)
    request = OrderCancelRequest(reason=f"\t{reason}\n")
    order.cancel(request.reason, NOW)
    assert order.cancellation_reason == reason.strip()
    assert order.cancelled_by_user_id == owner
