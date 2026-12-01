"""Isolated in-memory SQLite fixtures."""

from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy.engine import Engine

from order_management.config import load_settings
from order_management.database import Base, SessionFactory, make_engine, sessions
from order_management.models import User
from order_management.services import UserService
from order_management.validation import ItemInput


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
