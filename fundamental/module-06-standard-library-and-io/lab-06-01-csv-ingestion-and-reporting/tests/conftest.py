"""CSV fixtures for isolated file-system tests."""

import shutil
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "data" / "input"


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    shutil.copytree(DATA, tmp_path / "data" / "input")
    return tmp_path
