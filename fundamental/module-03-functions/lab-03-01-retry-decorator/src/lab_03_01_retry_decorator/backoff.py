import math

from lab_03_01_retry_decorator.exceptions import InvalidRetryConfigurationError


def validate_number(value, name, *, minimum=0):
    """Validate a finite numeric configuration value."""

    if (
        type(value) not in (int, float)
        or (isinstance(value, float) and not math.isfinite(value))
        or value < minimum
    ):
        raise InvalidRetryConfigurationError(
            f"{name} must be a finite number greater " f"than or equal to {minimum}."
        )


def validate_backoff_configuration(
    initial_delay,
    backoff_factor,
    max_delay,
):
    """Validate exponential backoff parameters."""

    validate_number(initial_delay, "initial_delay")
    validate_number(backoff_factor, "backoff_factor", minimum=1)
    validate_number(max_delay, "max_delay")

    if max_delay < initial_delay:
        raise InvalidRetryConfigurationError(
            "max_delay must be greater than or equal " "to initial_delay."
        )


def calculate_delay(
    attempt,
    *,
    initial_delay=1.0,
    backoff_factor=2.0,
    max_delay=60.0,
):
    """Calculate the delay after a failed attempt."""

    if type(attempt) is not int or attempt < 1:
        raise InvalidRetryConfigurationError("attempt must be a positive integer.")

    validate_backoff_configuration(
        initial_delay,
        backoff_factor,
        max_delay,
    )

    if initial_delay == 0:
        return 0

    if backoff_factor == 1 or initial_delay == max_delay:
        return initial_delay

    try:
        delay = initial_delay * (backoff_factor ** (attempt - 1))

    except OverflowError:
        return max_delay

    return min(delay, max_delay)
