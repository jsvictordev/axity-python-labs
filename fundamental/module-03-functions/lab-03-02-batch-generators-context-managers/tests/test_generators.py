from itertools import count, islice

import pytest

from lab_03_02_batch_generators_context_managers.exceptions import (
    ConfigurationError,
    InvalidBatchSizeError,
)
from lab_03_02_batch_generators_context_managers.generators import (
    batch_generator,
    chain_sources,
    lazy_filter,
    lazy_map,
)


@pytest.mark.parametrize(
    ("values", "size", "expected"),
    [
        ([], 3, []),
        ([1], 1, [[1]]),
        ([1, 2, 3], 1, [[1], [2], [3]]),
        ([1, 2, 3, 4], 2, [[1, 2], [3, 4]]),
        ([1, 2, 3, 4, 5], 2, [[1, 2], [3, 4], [5]]),
        ([1, 1, 2], 99, [[1, 1, 2]]),
    ],
)
@pytest.mark.parametrize(
    "factory", [list, tuple, iter, lambda values: (x for x in values)]
)
def test_batch_contents(values, size, expected, factory):
    batches = batch_generator(factory(values), size)
    assert list(batches) == expected
    assert list(batches) == []


@pytest.mark.parametrize("size", [0, -1, True, 2.0, None])
def test_size_validated_at_call_time(size):
    with pytest.raises(InvalidBatchSizeError):
        batch_generator([], size)


def test_range():
    assert list(batch_generator(range(5), 3)) == [[0, 1, 2], [3, 4]]


def test_lazy_one_pass_and_no_extra_reads():
    class OnePass:
        def __init__(self):
            self.opened = False
            self.read = []

        def __iter__(self):
            assert not self.opened
            self.opened = True
            return self

        def __next__(self):
            self.read.append(len(self.read))
            return self.read[-1]

    source = OnePass()
    batches = batch_generator(source, 3)
    assert not source.opened
    assert next(batches) == [0, 1, 2]
    assert source.read == [0, 1, 2]
    assert next(batches) == [3, 4, 5]
    assert source.read == list(range(6))


def test_infinite_stream():
    assert list(islice(batch_generator(count(), 2), 2)) == [[0, 1], [2, 3]]


def test_source_error_is_propagated():
    error = OSError("source read failed")

    def source():
        yield 1
        raise error

    batches = batch_generator(source(), 1)
    assert next(batches) == [1]
    with pytest.raises(OSError) as caught:
        next(batches)
    assert caught.value is error


def test_pipeline_is_lazy_and_ordered():
    read = []

    def source():
        read.append("opened")
        yield from [2, 3, 4]

    chained = chain_sources([1], [], source())
    selected = lazy_filter(chained, lambda value: value % 2)
    mapped = lazy_map(selected, lambda value: value * 10)
    assert not read
    assert next(mapped) == 10
    assert not read
    assert list(mapped) == [30]
    assert read == ["opened"]


@pytest.mark.parametrize("operation", [lazy_filter, lazy_map])
def test_pipeline_requires_callable(operation):
    with pytest.raises(ConfigurationError):
        operation([], None)
