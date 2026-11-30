from dataclasses import asdict, replace
from decimal import Decimal

import attrs
import pytest

from lab_04_01_order_dataclasses.examples.attrs_models import CatalogEntry, Price
from lab_04_01_order_dataclasses.examples.dataclass_comparison import (
    DataLabel,
    OrderRank,
    RegularLabel,
    sort_orders,
)
from lab_04_01_order_dataclasses.examples.inheritance import (
    ExpressDelivery,
    StandardDelivery,
)
from lab_04_01_order_dataclasses.simulated_data import catalog, sample_order


def test_object_examples(order):
    regular, data = RegularLabel("ABC"), DataLabel("ABC")
    assert repr(regular) == "RegularLabel(code='ABC')"
    assert regular != RegularLabel("ABC")
    assert data == DataLabel("ABC")
    assert asdict(replace(data, code="NEW")) == {"code": "NEW"}
    deliveries = [StandardDelivery(), ExpressDelivery("5")]
    assert [item.quote() for item in deliveries] == [Decimal(30), Decimal(35)]
    assert isinstance(deliveries[1], StandardDelivery)
    assert order.customer.name == "Demo Customer"


def test_keys_and_orderable_values(order):
    other = sample_order("ORD-002", day=2)
    other.update_quantity("PROD-001", 3)
    for key in ("id", "total", "created_at", "total_quantity"):
        assert sort_orders([other, order], key) == [order, other]
    with pytest.raises(ValueError, match="sort key"):
        sort_orders([], "missing")
    rank = OrderRank.from_order(order)
    equivalent = replace(rank, label="different")
    assert (
        rank == equivalent and not rank < equivalent and hash(rank) == hash(equivalent)
    )
    assert rank < OrderRank.from_order(other)
    assert rank.__lt__(order) is NotImplemented
    with pytest.raises(TypeError):
        assert rank < order


def test_attrs_contracts():
    price = Price("1.005")
    first, second = CatalogEntry(" SKU ", price), CatalogEntry("SKU", Price("1.01"))
    assert first == second and first.tags is not second.tags
    first.tags.append("demo")
    assert not second.tags
    assert attrs.asdict(first) == {
        "sku": "SKU",
        "price": {"amount": Decimal("1.01")},
        "tags": ["demo"],
    }
    assert (
        attrs.evolve(first, price=Price(2)).price == Price("2.00")
        and first.price == price
    )
    with pytest.raises(attrs.exceptions.FrozenInstanceError):
        price.amount = Decimal(7)


@pytest.mark.parametrize(
    ("sku", "price", "error"),
    [
        ("  ", Price(1), ValueError),
        (3, Price(1), TypeError),
        ("SKU", 9, TypeError),
    ],
)
def test_attrs_validators(sku, price, error):
    with pytest.raises(error):
        CatalogEntry(sku, price)


def test_simulated_data():
    first, second = catalog(), catalog()
    assert first == second and first[0] is not second[0]
    assert sample_order().items == sample_order().items
