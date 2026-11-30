"""Lazy batching, filtering, mapping, and chaining."""

from collections.abc import Callable, Iterable, Iterator

from .validators import validate_batch_size, validate_callable


def batch_generator[T](iterable: Iterable[T], batch_size: int) -> Iterator[list[T]]:
    """Validate size immediately and consume the source only on demand."""
    validate_batch_size(batch_size)

    def batches() -> Iterator[list[T]]:
        batch = []
        for item in iterable:
            batch.append(item)
            if len(batch) == batch_size:
                yield batch
                batch = []
        if batch:
            yield batch

    return batches()


def lazy_filter[T](source: Iterable[T], predicate: Callable[[T], bool]) -> Iterator[T]:
    """Yield items that satisfy the predicate."""
    validate_callable(predicate, "Predicate")
    return (item for item in source if predicate(item))


def lazy_map[T, U](source: Iterable[T], transform: Callable[[T], U]) -> Iterator[U]:
    """Apply a transformation to each consumed item."""
    validate_callable(transform, "Transform")
    return (transform(item) for item in source)


def chain_sources[T](*sources: Iterable[T]) -> Iterator[T]:
    """Delegate to each source in order."""
    for source in sources:
        yield from source
