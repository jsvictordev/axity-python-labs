"""Deterministic order and wire fixtures for the transport lab."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import TypedDict, cast

import pytest

from lab_04_02_order_pydantic_models.domain.customer import Customer
from lab_04_02_order_pydantic_models.domain.order import Order
from lab_04_02_order_pydantic_models.domain.product import Product
from lab_04_02_order_pydantic_models.mappers import order_in_to_entity, order_to_out
from lab_04_02_order_pydantic_models.schemas.order_out import OrderOut
from lab_04_02_order_pydantic_models.serialization import validate_dict

DATA = Path(__file__).resolve().parents[1] / "data"
STAMP = datetime(2026, 1, 1, 12, tzinfo=UTC)


class OrderFixture(TypedDict):
    customer: dict[str, object]
    items: list[dict[str, object]]
    currency: str
    tax_rate: str
    shipping_cost: str


def catalog() -> tuple[Product, ...]:
    return (
        Product("PROD-001", "SKU-001", "Mechanical Keyboard", Decimal(100)),
        Product("PROD-002", "SKU-002", "USB Mouse", Decimal(50)),
    )


def sample_order(identifier: str = "ORD-001") -> Order:
    entity = Order(
        identifier,
        Customer("CUST-001", "Demo Customer", "customer@example.com"),
        shipping_cost=Decimal(30),
        clock=lambda: STAMP,
    )
    first, second = catalog()
    entity.add_product(first, 2, Decimal("0.10"))
    entity.add_product(second, 1)
    return entity


@pytest.fixture
def order() -> Order:
    return sample_order()


@pytest.fixture
def payload() -> OrderFixture:
    # Checked-in example deliberately remains mutable for negative tests.
    return cast(
        OrderFixture,
        json.loads((DATA / "valid_order.json").read_text(encoding="utf-8")),
    )


@pytest.fixture
def output(payload: OrderFixture) -> OrderOut:
    return order_to_out(
        order_in_to_entity(
            validate_dict(payload), id_factory=lambda: "ORD-001", clock=lambda: STAMP
        )
    )
