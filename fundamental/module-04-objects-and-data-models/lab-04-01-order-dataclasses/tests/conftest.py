"""Shared reference order fixture."""

import pytest

from lab_04_01_order_dataclasses.simulated_data import sample_order


@pytest.fixture
def order():
    return sample_order()
