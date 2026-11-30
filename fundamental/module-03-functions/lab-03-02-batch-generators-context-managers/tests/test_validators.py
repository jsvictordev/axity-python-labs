import pytest

from lab_03_02_batch_generators_context_managers.exceptions import (
    ConfigurationError,
    InvalidBatchSizeError,
)
from lab_03_02_batch_generators_context_managers.validators import (
    STATUSES,
    ProcessingConfig,
    validate_batch_size,
    validate_callable,
    validate_integer,
    validate_record_count,
)


@pytest.mark.parametrize("value", [0, -1, True, False, 2.0, "2", None])
def test_invalid_batch_size(value):
    with pytest.raises(InvalidBatchSizeError, match="Batch size"):
        validate_batch_size(value)


@pytest.mark.parametrize("value", [-1, True, False, 2.0, "2", None])
def test_invalid_record_count(value):
    with pytest.raises(ConfigurationError, match="Record count"):
        validate_record_count(value)


def test_valid_numeric_boundaries():
    assert validate_batch_size(1) == 1
    assert validate_record_count(0) == 0
    assert validate_integer(0, "Price") == 0


@pytest.mark.parametrize("status", [None, *STATUSES])
def test_config_status(status):
    assert ProcessingConfig(status=status).status == status


@pytest.mark.parametrize("status", [False, "unknown", [], 5])
def test_invalid_status(status):
    with pytest.raises(ConfigurationError, match="Status"):
        ProcessingConfig(status=status)


def test_callable():
    assert validate_callable(len, "Length") is len
    with pytest.raises(ConfigurationError, match="Length"):
        validate_callable(None, "Length")
