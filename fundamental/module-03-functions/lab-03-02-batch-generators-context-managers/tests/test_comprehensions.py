from lab_03_02_batch_generators_context_managers.comprehensions import (
    completed_ids,
    order_amounts,
    quantities_by_id,
    unique_customers,
)


def test_eager_comprehensions(orders):
    duplicate = dict(orders[0], quantity=20)
    source = [*orders, duplicate]
    assert completed_ids(iter(source)) == [2]
    assert quantities_by_id(iter(source)) == {1: 20, 2: 2, 3: 3, 4: 4, 5: 5}
    assert unique_customers(iter(source)) == set(range(1001, 1006))


def test_amount_expression_is_lazy(orders):
    source = iter(orders)
    amounts = order_amounts(source)
    assert next(source) is orders[0]
    assert next(amounts) == 546
    assert list(amounts) == [1338, 2476, 3960]
