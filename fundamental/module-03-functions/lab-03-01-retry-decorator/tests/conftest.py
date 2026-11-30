import pytest

from lab_03_01_retry_decorator.main import DEFAULT_CONFIGURATION


@pytest.fixture
def retry_configuration():
    """Return an independent retry configuration."""
    return DEFAULT_CONFIGURATION.copy()


@pytest.fixture
def recorded_delays():
    """Return a collection for recording retry delays."""
    return []


@pytest.fixture
def fake_sleep(recorded_delays):
    """Return a sleep function without real waiting."""
    return recorded_delays.append
