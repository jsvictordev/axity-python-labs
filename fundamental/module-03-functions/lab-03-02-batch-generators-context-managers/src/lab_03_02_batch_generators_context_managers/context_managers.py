"""Class-based and generator-based execution timers."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from time import perf_counter

from .validators import validate_callable


@dataclass
class Timing:
    """The label, clock readings, and duration of a timed block."""

    label: str
    started: float | None = None
    finished: float | None = None
    elapsed: float | None = None

    def _start(self, clock: Callable[[], float]) -> None:
        self.started = clock()
        self.finished = self.elapsed = None

    def _finish(
        self, clock: Callable[[], float], block_error: BaseException | None
    ) -> None:
        try:
            self.finished = clock()
            self.elapsed = self.finished - self.started
        except Exception as clock_error:
            if block_error is None:
                raise
            block_error.add_note(f"Could not finish timing {self.label}: {clock_error}")


class Timer:
    """Time a block and support sequential reuse of the same instance."""

    def __init__(self, label: str, *, clock: Callable[[], float] = perf_counter):
        self._clock = validate_callable(clock, "Clock")
        self._timing = Timing(label)
        self._active = False

    def __enter__(self) -> Timing:
        """Start timing and return the measurement object."""
        if self._active:
            raise RuntimeError("The same timer cannot be nested.")
        self._timing._start(self._clock)
        self._active = True
        return self._timing

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        """Finish timing and let any exception from the block propagate."""
        try:
            self._timing._finish(self._clock, exc_value)
        finally:
            self._active = False


@contextmanager
def execution_timer(
    label: str, *, clock: Callable[[], float] = perf_counter
) -> Iterator[Timing]:
    """Time a block using a fresh, single-use context manager."""
    timing = Timing(label)
    timing._start(validate_callable(clock, "Clock"))
    block_error = None
    try:
        yield timing
    except BaseException as error:
        block_error = error
        raise
    finally:
        timing._finish(clock, block_error)
