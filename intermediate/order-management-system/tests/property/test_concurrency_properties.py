from collections import Counter

import pytest
from hypothesis import given
from hypothesis import strategies as st

from order_management.analytics import (
    ScenarioBatch,
    analyze,
    calculate_batch,
    demo_orders,
)
from order_management.inventory.models import InventoryRequest, group_items

pytestmark = [pytest.mark.unit, pytest.mark.property]


@given(st.lists(st.tuples(st.integers(0, 12), st.integers(1, 10_000)), max_size=50))
def test_grouping_preserves_quantities(samples: list[tuple[int, int]]) -> None:
    items = tuple(InventoryRequest(f"P-{key}", count) for key, count in samples)
    expected: Counter[str] = Counter()
    for item in items:
        expected[item.product_id] += item.requested_quantity
    grouped = group_items(items, 13)
    assert len(grouped) == len(expected)
    assert {item.product_id: item.requested_quantity for item in grouped} == expected
    assert sum(item.requested_quantity for item in grouped) == sum(expected.values())
    assert set(grouped) == set(group_items(reversed(items), 13))


@given(st.integers(1, 40), st.integers(1, 40))
def test_chunking_preserves_scenario_results(count: int, chunk: int) -> None:
    orders = demo_orders()[:4]
    direct = calculate_batch(ScenarioBatch(orders, 0, count))
    assert direct.scenario_count == count
    assert direct.min_revenue_cents <= direct.max_revenue_cents
    assert analyze(orders, count, "sequential", batch_size=min(chunk, count)) == direct
