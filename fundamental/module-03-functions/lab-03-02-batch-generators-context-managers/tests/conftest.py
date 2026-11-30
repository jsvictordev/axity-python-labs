"""Shared fixtures for the batch processing lab."""

import pytest

from lab_03_02_batch_generators_context_managers.simulated_data import generate_orders


@pytest.fixture
def orders():
    return list(generate_orders(5))
