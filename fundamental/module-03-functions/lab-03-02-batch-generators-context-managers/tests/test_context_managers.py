import pytest

from lab_03_02_batch_generators_context_managers.context_managers import (
    Timer,
    Timing,
    execution_timer,
)
from lab_03_02_batch_generators_context_managers.exceptions import ConfigurationError


@pytest.mark.parametrize("factory", [Timer, execution_timer])
def test_clock_and_state(factory):
    clock = iter([2.0, 3.25])
    assert Timing("before").started is None
    context = factory("work", clock=clock.__next__)
    with context as timing:
        assert timing.label == "work"
        assert timing.started == 2.0
        assert timing.finished is None
        assert timing.elapsed is None
    assert timing.finished == 3.25
    assert timing.elapsed == pytest.approx(1.25)


@pytest.mark.parametrize("factory", [Timer, execution_timer])
def test_exception_propagates_and_timing_finishes(factory):
    clock = iter([5.0, 6.5])
    original = RuntimeError("original")
    with pytest.raises(RuntimeError) as caught, factory(
        "error", clock=clock.__next__
    ) as timing:
        raise original
    assert caught.value is original
    assert timing.elapsed == 1.5


@pytest.mark.parametrize("factory", [Timer, execution_timer])
def test_independent_nested_timers(factory):
    clock = iter([0.0, 1.0, 2.0, 4.0])
    with factory("outer", clock=clock.__next__) as outer:
        with factory("inner", clock=clock.__next__) as inner:
            assert outer is not inner
        assert inner.elapsed == 1.0
        assert outer.elapsed is None
    assert outer.elapsed == 4.0


def test_class_reuses_instance_sequentially():
    clock = iter([1.0, 2.0, 3.0, 5.0])
    timer = Timer("repeat", clock=clock.__next__)
    with timer as first, pytest.raises(RuntimeError, match="cannot be nested"):
        timer.__enter__()
    assert first.elapsed == 1.0
    with timer as second:
        assert second is first
        assert second.elapsed is None
    assert second.elapsed == 2.0


def test_bad_clocks():
    with pytest.raises(ConfigurationError):
        Timer("bad", clock=None)
    with pytest.raises(ConfigurationError), execution_timer("bad", clock=None):
        pytest.fail("Clock validation should fail before entering")


@pytest.mark.parametrize("factory", [Timer, execution_timer])
def test_clock_failure_preserves_original_block_error(factory):
    clock = iter([1.0])
    original = ValueError("body")
    with pytest.raises(ValueError) as caught, factory(
        "work", clock=clock.__next__
    ) as timing:
        raise original
    assert caught.value is original
    assert caught.value.__notes__[0].startswith("Could not finish timing work:")
    assert timing.elapsed is None


@pytest.mark.parametrize("factory", [Timer, execution_timer])
def test_clock_failure_is_reported_on_normal_exit(factory):
    def clock():
        if started:
            raise OSError("Clock failed")
        return 0.0

    started = False
    with pytest.raises(OSError, match="Clock failed"), factory("work", clock=clock):
        started = True
