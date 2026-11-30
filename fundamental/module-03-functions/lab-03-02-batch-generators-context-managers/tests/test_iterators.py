import pytest

from lab_03_02_batch_generators_context_managers.exceptions import InvalidBatchSizeError
from lab_03_02_batch_generators_context_managers.generators import batch_generator
from lab_03_02_batch_generators_context_managers.iterators import BatchIterator


@pytest.mark.parametrize("values", [[], [1], [1, 2, 3, 4], [1, 1, 2, 3, 4]])
def test_equivalence(values):
    assert list(BatchIterator(iter(values), 2)) == list(batch_generator(values, 2))


def test_protocol_independent_state_and_exhaustion():
    source = iter(range(5))
    first = BatchIterator(source, 2)
    second = BatchIterator(range(5), 2)
    assert iter(first) is first
    assert next(first) == [0, 1]
    assert next(first) == [2, 3]
    assert next(second) == [0, 1]
    assert next(first) == [4]
    for _ in range(2):
        with pytest.raises(StopIteration):
            next(first)
    assert list(second) == [[2, 3], [4]]


def test_size_validated_at_construction():
    with pytest.raises(InvalidBatchSizeError):
        BatchIterator([], 0)
