"""Isolated in-memory SQLite fixtures."""

from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from os import environ

import pytest
from hypothesis import settings
from sqlalchemy.engine import Engine

from order_management.config import load_settings
from order_management.database import Base, SessionFactory, make_engine, sessions
from order_management.models import User
from order_management.services import UserService
from order_management.validation import ItemInput

settings.register_profile("dev", max_examples=100)
settings.register_profile("ci", max_examples=200, derandomize=True)
settings.load_profile(environ.get("HYPOTHESIS_PROFILE", "dev"))


@pytest.fixture
def engine() -> Iterator[Engine]:
    db = make_engine(load_settings({"DATABASE_URL": "sqlite+pysqlite:///:memory:"}))
    Base.metadata.create_all(db)
    try:
        yield db
    finally:
        db.dispose()


@pytest.fixture
def factory(engine: Engine) -> SessionFactory:
    return sessions(engine)


@pytest.fixture
def user(factory: SessionFactory) -> User:
    return UserService(factory).create(" Demo@Examples.com ", " Demo ", " Example ")


@pytest.fixture
def item() -> ItemInput:
    return ItemInput("KEYBOARD-1", "Keyboard", 2, Decimal("100.005"))


@pytest.fixture(scope="session")
def fixed_datetime() -> datetime:
    return datetime(2026, 1, 1, tzinfo=UTC)
