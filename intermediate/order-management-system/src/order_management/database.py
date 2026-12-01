"""Declarative metadata, portable UTC timestamps, engines and sessions."""

import logging
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from sqlalchemy import DateTime, MetaData, create_engine, event
from sqlalchemy.engine import Dialect, Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import TypeDecorator

from .config import Settings
from .exceptions import OrderManagementError, PersistenceError

logger = logging.getLogger(__name__)
type SessionFactory = sessionmaker[Session]


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "ix": "ix_%(table_name)s_%(column_0_name)s",
        }
    )


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator[datetime]):
    """Persist UTC and restore timezone awareness on SQLite."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        if value is None:
            return None
        if value.utcoffset() is None:
            raise ValueError("A timezone-aware timestamp is required.")
        utc = value.astimezone(UTC)
        return utc.replace(tzinfo=None) if dialect.name == "sqlite" else utc

    def process_result_value(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        if value is None:
            return None
        return (
            value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        )


def _sqlite_foreign_keys(connection: sqlite3.Connection, _: object) -> None:
    cursor = connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def make_engine(settings: Settings) -> Engine:
    """Create a lazy engine with the appropriate pool and SQLite FK enforcement."""
    options = {"echo": settings.echo, "hide_parameters": True}
    url = settings.database_url
    if url.get_backend_name() == "sqlite":
        if url.database in (None, "", ":memory:"):
            engine = create_engine(
                url,
                poolclass=StaticPool,
                connect_args={"check_same_thread": False},
                **options,
            )
        else:
            engine = create_engine(url, **options)
        event.listen(engine, "connect", _sqlite_foreign_keys)
        return engine
    return create_engine(
        url,
        pool_size=settings.pool_size,
        max_overflow=settings.max_overflow,
        pool_pre_ping=True,
        **options,
    )


def sessions(engine: Engine) -> SessionFactory:
    """Return a factory, never a global or shared Session."""
    return sessionmaker(engine, expire_on_commit=False)


@contextmanager
def write_transaction(factory: SessionFactory) -> Iterator[Session]:
    """Commit once per use case and roll back expected failures."""
    try:
        with factory.begin() as session:
            connection = session.connection()
            if connection.dialect.name == "sqlite":
                connection.exec_driver_sql("BEGIN IMMEDIATE")
            yield session
    except OrderManagementError:
        logger.debug("Transaction rolled back after business rejection")
        raise
    except SQLAlchemyError as error:
        logger.error("Persistence failure. Transaction rolled back.")
        raise PersistenceError("Could not complete the database operation.") from error


@contextmanager
def read_session(factory: SessionFactory) -> Iterator[Session]:
    """Close read sessions and translate driver errors consistently."""
    try:
        with factory() as session:
            yield session
    except SQLAlchemyError as error:
        logger.error("Database query failed.")
        raise PersistenceError("Could not read from the database.") from error
