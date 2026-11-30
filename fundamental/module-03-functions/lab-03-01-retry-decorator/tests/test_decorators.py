import inspect
from unittest.mock import Mock, call

import pytest

from lab_03_01_retry_decorator.decorators import retry
from lab_03_01_retry_decorator.exceptions import (
    InvalidRetryConfigurationError,
    PermanentServiceError,
    TransientServiceError,
)


def test_success_on_first_attempt(fake_sleep, recorded_delays):
    service = Mock(return_value="Success")

    decorated = retry(
        sleep_function=fake_sleep,
    )(service)

    assert decorated() == "Success"
    assert service.call_count == 1
    assert recorded_delays == []


def test_retry_after_transient_failure(
    fake_sleep,
    recorded_delays,
):
    service = Mock(
        side_effect=[
            ConnectionError("Temporary failure"),
            "Success",
        ]
    )

    decorated = retry(
        max_attempts=3,
        initial_delay=1,
        sleep_function=fake_sleep,
    )(service)

    assert decorated() == "Success"
    assert service.call_count == 2
    assert recorded_delays == [1]


def test_retry_multiple_exception_types(
    fake_sleep,
    recorded_delays,
):
    service = Mock(
        side_effect=[
            ConnectionError("Connection failed"),
            TimeoutError("Timeout"),
            "Success",
        ]
    )

    decorated = retry(
        max_attempts=4,
        initial_delay=1,
        backoff_factor=2,
        sleep_function=fake_sleep,
    )(service)

    assert decorated() == "Success"
    assert service.call_count == 3
    assert recorded_delays == [1, 2]


def test_retry_exhausted(fake_sleep, recorded_delays):
    service = Mock(side_effect=ConnectionError("Unavailable"))

    decorated = retry(
        max_attempts=4,
        initial_delay=1,
        backoff_factor=2,
        sleep_function=fake_sleep,
    )(service)

    with pytest.raises(ConnectionError, match="Unavailable"):
        decorated()

    assert service.call_count == 4
    assert recorded_delays == [1, 2, 4]


def test_non_retryable_exception(fake_sleep, recorded_delays):
    service = Mock(side_effect=ValueError("Invalid request"))

    decorated = retry(
        max_attempts=5,
        sleep_function=fake_sleep,
    )(service)

    with pytest.raises(ValueError, match="Invalid request"):
        decorated()

    assert service.call_count == 1
    assert recorded_delays == []


def test_permanent_service_error(fake_sleep, recorded_delays):
    service = Mock(side_effect=PermanentServiceError("Permanent failure"))

    decorated = retry(
        exceptions=(TransientServiceError,),
        sleep_function=fake_sleep,
    )(service)

    with pytest.raises(PermanentServiceError):
        decorated()

    assert service.call_count == 1
    assert recorded_delays == []


def test_custom_retryable_exception(
    fake_sleep,
    recorded_delays,
):
    service = Mock(
        side_effect=[
            TransientServiceError("Temporary failure"),
            "Success",
        ]
    )

    decorated = retry(
        exceptions=(TransientServiceError,),
        sleep_function=fake_sleep,
    )(service)

    assert decorated() == "Success"
    assert service.call_count == 2
    assert recorded_delays == [1.0]


def test_single_attempt(fake_sleep, recorded_delays):
    service = Mock(side_effect=ConnectionError("Unavailable"))

    decorated = retry(
        max_attempts=1,
        sleep_function=fake_sleep,
    )(service)

    with pytest.raises(ConnectionError):
        decorated()

    assert service.call_count == 1
    assert recorded_delays == []


def test_retry_respects_maximum_delay(
    fake_sleep,
    recorded_delays,
):
    service = Mock(side_effect=ConnectionError("Unavailable"))

    decorated = retry(
        max_attempts=6,
        initial_delay=1,
        backoff_factor=2,
        max_delay=5,
        sleep_function=fake_sleep,
    )(service)

    with pytest.raises(ConnectionError):
        decorated()

    assert service.call_count == 6
    assert recorded_delays == [1, 2, 4, 5, 5]


def test_retry_with_zero_delay(
    fake_sleep,
    recorded_delays,
):
    service = Mock(
        side_effect=[
            ConnectionError("Temporary failure"),
            "Success",
        ]
    )

    decorated = retry(
        initial_delay=0,
        sleep_function=fake_sleep,
    )(service)

    assert decorated() == "Success"
    assert recorded_delays == [0]


def test_forward_positional_and_keyword_arguments(fake_sleep):
    service = Mock(
        side_effect=[
            ConnectionError("Temporary failure"),
            "Success",
        ]
    )

    decorated = retry(
        sleep_function=fake_sleep,
    )(service)

    result = decorated(
        1001,
        "customer",
        timeout=30,
    )

    assert result == "Success"

    assert service.call_args_list == [
        call(1001, "customer", timeout=30),
        call(1001, "customer", timeout=30),
    ]


def test_preserve_function_metadata(fake_sleep):
    def calculate(quantity, price):
        """Calculate the total amount."""
        return quantity * price

    decorated = retry(
        sleep_function=fake_sleep,
    )(calculate)

    assert decorated.__name__ == calculate.__name__
    assert decorated.__doc__ == calculate.__doc__
    assert decorated.__wrapped__ is calculate

    assert inspect.signature(decorated) == inspect.signature(calculate)

    assert decorated(2, 100) == 200


def test_preserve_original_exception(fake_sleep):
    original_error = ConnectionError("Original error")

    service = Mock(side_effect=original_error)

    decorated = retry(
        max_attempts=2,
        sleep_function=fake_sleep,
    )(service)

    with pytest.raises(ConnectionError) as error:
        decorated()

    assert error.value is original_error


def test_attempt_counter_resets_on_each_invocation(
    fake_sleep,
    recorded_delays,
):
    service = Mock(
        side_effect=[
            ConnectionError("First failure"),
            "First success",
            ConnectionError("Second failure"),
            "Second success",
        ]
    )

    decorated = retry(
        max_attempts=2,
        initial_delay=1,
        sleep_function=fake_sleep,
    )(service)

    assert decorated() == "First success"
    assert decorated() == "Second success"

    assert service.call_count == 4
    assert recorded_delays == [1, 1]


def test_keyboard_interrupt_is_not_retried(
    fake_sleep,
    recorded_delays,
):
    service = Mock(side_effect=KeyboardInterrupt)

    decorated = retry(
        sleep_function=fake_sleep,
    )(service)

    with pytest.raises(KeyboardInterrupt):
        decorated()

    assert service.call_count == 1
    assert recorded_delays == []


@pytest.mark.parametrize(
    "configuration",
    [
        {"max_attempts": 0},
        {"max_attempts": -1},
        {"max_attempts": True},
        {"max_attempts": 2.5},
        {"initial_delay": -1},
        {"backoff_factor": 0.5},
        {"max_delay": -1},
        {"initial_delay": 10, "max_delay": 5},
        {"exceptions": ()},
        {"exceptions": [ConnectionError]},
        {"exceptions": (str,)},
        {"exceptions": (123,)},
        {"exceptions": (KeyboardInterrupt,)},
        {"sleep_function": None},
        {"sleep_function": "sleep"},
    ],
)
def test_invalid_retry_configuration(configuration):
    with pytest.raises(InvalidRetryConfigurationError):
        retry(**configuration)
