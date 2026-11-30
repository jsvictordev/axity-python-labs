"""An explicit implementation of the iterator protocol."""

from collections.abc import Iterable

from .validators import validate_batch_size


class BatchIterator[T]:
    """Consume an iterable one batch at a time."""

    def __init__(self, iterable: Iterable[T], batch_size: int):
        self._batch_size = validate_batch_size(batch_size)
        self._source = iter(iterable)
        self._exhausted = False

    def __iter__(self) -> "BatchIterator[T]":
        """Return this iterator at its current position."""
        return self

    def __next__(self) -> list[T]:
        """Return the next nonempty batch or signal exhaustion."""
        if self._exhausted:
            raise StopIteration

        batch = []
        for _ in range(self._batch_size):
            try:
                batch.append(next(self._source))
            except StopIteration:
                self._exhausted = True
                break
        if not batch:
            raise StopIteration
        return batch
