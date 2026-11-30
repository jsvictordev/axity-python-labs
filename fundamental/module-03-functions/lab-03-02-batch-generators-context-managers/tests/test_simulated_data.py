import random
from itertools import islice

import pytest

from lab_03_02_batch_generators_context_managers.exceptions import ConfigurationError
from lab_03_02_batch_generators_context_managers.simulated_data import generate_orders
from lab_03_02_batch_generators_context_managers.validators import STATUSES


def test_schema_and_determinism():
    state = random.getstate()
    first = list(generate_orders(8))
    assert first == list(generate_orders(8))
    assert random.getstate() == state
    assert first[0] == {
        "id": 1,
        "customer_id": 1001,
        "product_id": 2001,
        "quantity": 1,
        "unit_price_cents": 100,
        "status": "pending",
    }
    assert [order["id"] for order in first] == list(range(1, 9))
    assert {order["status"] for order in first} == set(STATUSES)


def test_empty_and_large_prefix():
    assert list(generate_orders(0)) == []
    assert list(islice(generate_orders(1_000_000), 2)) == list(generate_orders(2))


def test_invalid_count_at_consumption():
    with pytest.raises(ConfigurationError):
        next(generate_orders(-1))
