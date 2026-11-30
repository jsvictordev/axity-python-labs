import pytest

from lab_03_01_retry_decorator.backoff import (
    calculate_delay,
    validate_backoff_configuration,
    validate_number,
)
from lab_03_01_retry_decorator.exceptions import InvalidRetryConfigurationError


@pytest.mark.parametrize(
    "attempt,expected",
    [
        (1, 1),
        (2, 2),
        (3, 4),
        (4, 8),
        (5, 10),
        (6, 10),
    ],
)
def test_calculate_exponential_delay(attempt, expected):
    result = calculate_delay(
        attempt,
        initial_delay=1,
        backoff_factor=2,
        max_delay=10,
    )

    assert result == expected


def test_calculate_zero_delay():
    assert (
        calculate_delay(
            5,
            initial_delay=0,
        )
        == 0
    )


def test_calculate_constant_delay():
    assert (
        calculate_delay(
            5,
            initial_delay=2,
            backoff_factor=1,
        )
        == 2
    )


def test_initial_delay_equals_max_delay():
    assert (
        calculate_delay(
            5,
            initial_delay=10,
            max_delay=10,
        )
        == 10
    )


def test_calculate_fractional_delay():
    result = calculate_delay(
        3,
        initial_delay=0.5,
        backoff_factor=1.5,
    )

    assert result == pytest.approx(1.125)


def test_calculate_delay_overflow():
    result = calculate_delay(
        10000,
        initial_delay=1.0,
        backoff_factor=2.0,
        max_delay=60.0,
    )

    assert result == 60.0


@pytest.mark.parametrize(
    "attempt",
    [0, -1, True, 1.5, "1", None],
)
def test_invalid_attempt(attempt):
    with pytest.raises(
        InvalidRetryConfigurationError,
        match="attempt must be a positive integer",
    ):
        calculate_delay(attempt)


@pytest.mark.parametrize(
    "value",
    [
        -1,
        True,
        False,
        "10",
        None,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_validate_invalid_number(value):
    with pytest.raises(InvalidRetryConfigurationError):
        validate_number(value, "test_value")


@pytest.mark.parametrize(
    "value",
    [0, 1, 10, 0.5, 2.5],
)
def test_validate_valid_number(value):
    validate_number(value, "test_value")


def test_validate_number_custom_minimum():
    with pytest.raises(InvalidRetryConfigurationError):
        validate_number(
            0.5,
            "backoff_factor",
            minimum=1,
        )


@pytest.mark.parametrize(
    "initial_delay,backoff_factor,max_delay",
    [
        (-1, 2, 10),
        (1, 0.5, 10),
        (1, 2, -1),
        (10, 2, 5),
        (float("nan"), 2, 10),
        (1, float("inf"), 10),
    ],
)
def test_invalid_backoff_configuration(
    initial_delay,
    backoff_factor,
    max_delay,
):
    with pytest.raises(InvalidRetryConfigurationError):
        validate_backoff_configuration(
            initial_delay,
            backoff_factor,
            max_delay,
        )


def test_valid_backoff_configuration():
    validate_backoff_configuration(
        initial_delay=1,
        backoff_factor=2,
        max_delay=10,
    )
