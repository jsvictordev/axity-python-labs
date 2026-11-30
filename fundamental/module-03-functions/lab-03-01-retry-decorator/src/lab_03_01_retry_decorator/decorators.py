import time
from functools import wraps

from lab_03_01_retry_decorator.backoff import (
    calculate_delay,
    validate_backoff_configuration,
)
from lab_03_01_retry_decorator.exceptions import InvalidRetryConfigurationError


def validate_retry_configuration(
    max_attempts,
    initial_delay,
    backoff_factor,
    max_delay,
    exceptions,
    sleep_function,
):
    """Validate retry decorator configuration."""

    if type(max_attempts) is not int or max_attempts < 1:
        raise InvalidRetryConfigurationError("max_attempts must be a positive integer.")

    validate_backoff_configuration(
        initial_delay,
        backoff_factor,
        max_delay,
    )

    if not isinstance(exceptions, tuple) or not exceptions:
        raise InvalidRetryConfigurationError("exceptions must be a non-empty tuple.")

    for exception in exceptions:
        if not isinstance(exception, type) or not issubclass(exception, Exception):
            raise InvalidRetryConfigurationError(
                "All retryable exceptions must inherit " "from Exception."
            )

    if not callable(sleep_function):
        raise InvalidRetryConfigurationError("sleep_function must be callable.")


def retry(
    *,
    max_attempts=3,
    initial_delay=1.0,
    backoff_factor=2.0,
    max_delay=60.0,
    exceptions=(ConnectionError, TimeoutError),
    sleep_function=time.sleep,
):
    """Retry a synchronous function using exponential backoff."""

    validate_retry_configuration(
        max_attempts,
        initial_delay,
        backoff_factor,
        max_delay,
        exceptions,
        sleep_function,
    )

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            for attempt in range(1, max_attempts + 1):
                try:
                    return function(*args, **kwargs)

                except exceptions:
                    if attempt == max_attempts:
                        raise

                    delay = calculate_delay(
                        attempt,
                        initial_delay=initial_delay,
                        backoff_factor=backoff_factor,
                        max_delay=max_delay,
                    )

                    sleep_function(delay)

        return wrapper

    return decorator
