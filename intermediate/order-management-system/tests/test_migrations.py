import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, func, inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateSchema, DropSchema

from order_management.config import Settings, load_settings
from order_management.database import make_engine, sessions, write_transaction
from order_management.exceptions import DuplicateUserError, PersistenceError
from order_management.models import Order, OrderItem, OrderStatus, User
from order_management.queries import (
    ITEM_TABLE,
    ORDER_TABLE,
    USER_TABLE,
    CurrencyTotal,
    totals_by_currency,
)
from order_management.services import OrderService, UserService
from order_management.validation import ItemInput

pytestmark = [pytest.mark.integration, pytest.mark.regression]

INI = Path(__file__).resolve().parents[1] / "alembic.ini"
TABLES = {"users", "orders", "order_items"}


def assert_schema(engine: Engine) -> None:
    schema = inspect(engine)
    assert TABLES | {"alembic_version"} == set(schema.get_table_names())
    assert {c["name"] for c in schema.get_unique_constraints("users")} == {
        "uq_users_email"
    }
    assert {c["name"] for c in schema.get_unique_constraints("orders")} == {
        "uq_orders_order_number"
    }
    assert {c["name"] for c in schema.get_check_constraints("orders")} == {
        "ck_orders_cancellation_audit",
        "ck_orders_currency",
        "ck_orders_status",
    }
    assert {c["name"] for c in schema.get_check_constraints("order_items")} == {
        "ck_order_items_quantity",
        "ck_order_items_price",
    }
    assert {
        i["name"]
        for i in schema.get_indexes("orders")
        if not i.get("duplicates_constraint")
    } == {
        "ix_orders_status_created",
        "ix_orders_user_created",
    }
    assert {i["name"] for i in schema.get_indexes("order_items")} == {
        "ix_order_items_order_id"
    }
    assert (
        schema.get_foreign_keys("order_items")[0].get("options", {}).get("ondelete")
        == "CASCADE"
    )
    assert (
        schema.get_foreign_keys("orders")[0].get("options", {}).get("ondelete")
        == "RESTRICT"
    )


def test_sqlite_upgrade_check_downgrade_upgrade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = f"sqlite+pysqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(INI))
    engine = make_engine(load_settings())
    try:
        command.upgrade(config, "head")
        assert_schema(engine)
        command.check(config)
        command.downgrade(config, "base")
        assert TABLES.isdisjoint(inspect(engine).get_table_names())
        command.upgrade(config, "head")
        assert_schema(engine)
        command.check(config)
    finally:
        engine.dispose()


def test_offline_migration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite+pysqlite:///:memory:")
    out = StringIO()
    command.upgrade(Config(str(INI), output_buffer=out), "head", sql=True)
    assert "CREATE TABLE orders" in out.getvalue() and "080001" in out.getvalue()


@pytest.fixture
def postgres_engine() -> Iterator[Engine]:
    value = os.environ.get("OMS_TEST_DATABASE_URL")
    if not value:
        if os.environ.get("REQUIRE_POSTGRESQL") == "1":
            pytest.fail("OMS_TEST_DATABASE_URL is required for PostgreSQL CI.")
        pytest.skip(
            "Set OMS_TEST_DATABASE_URL to a separate PostgreSQL *_test database."
        )
    url = load_settings({"DATABASE_URL": value}).database_url
    if url.drivername != "postgresql+psycopg" or not (url.database or "").endswith(
        "_test"
    ):
        pytest.fail(
            "Use a dedicated PostgreSQL test database whose name ends in _test."
        )
    schema = f"oms_{uuid4().hex}"
    root = make_engine(Settings(url))
    try:
        with root.begin() as connection:
            connection.execute(CreateSchema(schema))
        scoped = make_engine(
            Settings(url.update_query_dict({"options": f"-csearch_path={schema}"}))
        )
        try:
            yield scoped
        finally:
            scoped.dispose()
            with root.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        root.dispose()


@pytest.mark.postgresql
def test_postgres_migrations_and_transaction_parity(postgres_engine: Engine) -> None:
    engine = postgres_engine
    cfg = Config(str(INI))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
        command.check(cfg)
    assert_schema(engine)
    factory = sessions(engine)
    users = UserService(factory)
    user = users.create("pg@example.org", "Postgres", "Fixture")
    assert isinstance(user.id, UUID)
    with pytest.raises(DuplicateUserError):
        users.create("PG@example.org", "Other", "Fixture")
    local = datetime(2026, 1, 1, 7, tzinfo=timezone(timedelta(hours=-6)))
    with write_transaction(factory) as session:
        session.get_one(User, user.id).created_at = local
    assert users.get(user.id).created_at == datetime(2026, 1, 1, 13, tzinfo=UTC)
    assert users.get(user.id).created_at.tzinfo is UTC
    with pytest.raises(PersistenceError), write_transaction(factory) as session:
        broken = Order(
            user_id=user.id,
            order_number="PG-ROLLBACK",
            items=[
                OrderItem(
                    product_id="P",
                    product_name="First",
                    quantity=1,
                    unit_price=Decimal(1),
                ),
            ],
        )
        session.add(broken)
        session.flush()
        assert broken.items[0].id
        broken.items.append(
            OrderItem(
                product_id="X", product_name="Second", quantity=0, unit_price=Decimal(1)
            )
        )
        session.flush()
    with engine.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(ORDER_TABLE)) == 0
        assert connection.scalar(select(func.count()).select_from(ITEM_TABLE)) == 0
    orders = OrderService(factory)
    created = orders.create(
        user.id, [ItemInput("P", "Example", 3, Decimal("0.105"))], currency="USD"
    )
    assert orders.get(created.id).total == Decimal("0.33")
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(delete(USER_TABLE).where(USER_TABLE.c.id == user.id))
    for status in (
        OrderStatus.CONFIRMED,
        OrderStatus.PROCESSING,
        OrderStatus.COMPLETED,
    ):
        orders.advance(created.id, status)
    with engine.connect() as connection:
        assert totals_by_currency(connection) == [CurrencyTotal("USD", Decimal("0.33"))]
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.downgrade(cfg, "base")
        assert TABLES.isdisjoint(inspect(connection).get_table_names())
        command.upgrade(cfg, "head")
        command.check(cfg)
    assert_schema(engine)


def test_password_migration_preserves_legacy_users(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy import text

    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'legacy.db'}")
    cfg = Config(str(INI))
    engine = make_engine(load_settings())
    identifier = uuid4()
    try:
        command.upgrade(cfg, "080001")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (id, email, first_name, last_name, "
                    "created_at, updated_at) "
                    "VALUES (:id, 'legacy@example.org', 'First', 'Last', "
                    "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                ),
                {"id": identifier.hex},
            )
        command.upgrade(cfg, "head")
        user = UserService(sessions(engine)).get(identifier)
        assert user.password_hash is None
        assert user.email == "legacy@example.org"
        command.downgrade(cfg, "080001")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT email FROM users")) == user.email
        assert "password_hash" not in {
            column["name"] for column in inspect(engine).get_columns("users")
        }
        command.upgrade(cfg, "head")
        assert UserService(sessions(engine)).get(identifier).id == identifier
    finally:
        engine.dispose()


@pytest.mark.postgresql
@pytest.mark.asyncio
async def test_postgres_api_auth_and_owned_order(postgres_engine: Engine) -> None:
    from httpx import ASGITransport, AsyncClient
    from pydantic import SecretStr

    from order_management.api.app import create_app
    from order_management.api_settings import APISettings

    engine = postgres_engine
    config = Config(str(INI))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    settings = APISettings(
        app_env="test",
        database=Settings(engine.url),
        jwt_secret_key=SecretStr("fixture-only.postgresql.0123456789"),
    )
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        assert (await client.get("/health/ready")).status_code == 200
        email = "postgres-api@example.org"
        password = "a fixture password phrase"
        user = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "first_name": "PostgreSQL",
                "last_name": "Fixture",
                "password": password,
            },
        )
        assert user.status_code == 201, user.text
        login = await client.post(
            "/api/v1/auth/login", data={"username": email, "password": password}
        )
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        payload = {
            "currency": "USD",
            "items": [
                {
                    "product_id": "P",
                    "product_name": "Product",
                    "quantity": 3,
                    "unit_price": "0.105",
                }
            ],
        }
        order = await client.post("/api/v1/orders", json=payload, headers=headers)
        assert order.status_code == 201, order.text
        assert order.json()["user_id"] == user.json()["id"]
        assert order.json()["total"] == "0.33"
        location = order.headers["Location"]
        updated = await client.put(
            location, json={**payload, "currency": "EUR"}, headers=headers
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["currency"] == "EUR"
        assert (await client.delete(location, headers=headers)).status_code == 204


@pytest.fixture(scope="module")
def migration_ini() -> Path:
    return INI


def test_cancellation_migration_preserves_legacy_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, migration_ini: Path
) -> None:
    from sqlalchemy import text

    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'cancel.db'}")
    config = Config(str(migration_ini))
    engine = make_engine(load_settings())
    owner, order, item = (uuid4() for _ in range(3))
    try:
        command.upgrade(config, "090001")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (id, email, first_name, last_name, "
                    "created_at, updated_at) "
                    "VALUES (:owner, 'legacy@example.org', 'A', 'B', "
                    "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                ),
                {"owner": owner.hex},
            )
            connection.execute(
                text(
                    "INSERT INTO orders (id, user_id, order_number, status, "
                    "created_at, updated_at) "
                    "VALUES (:order, :owner, 'LEGACY', 'cancelled', "
                    "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                ),
                {"order": order.hex, "owner": owner.hex},
            )
            connection.execute(
                text(
                    "INSERT INTO order_items "
                    "(id, order_id, product_id, product_name, "
                    "quantity, unit_price, created_at) "
                    "VALUES (:item, :order, 'P', 'Product', 2, 5, CURRENT_TIMESTAMP)"
                ),
                {"item": item.hex, "order": order.hex},
            )
        command.upgrade(config, "head")
        command.check(config)
        saved = OrderService(sessions(engine)).get(order)
        assert saved.status is OrderStatus.CANCELLED
        assert (
            saved.cancelled_at,
            saved.cancellation_reason,
            saved.cancelled_by_user_id,
        ) == (None, None, None)
        assert saved.items[0].id == item and saved.total == Decimal("10.00")
        command.downgrade(config, "090001")
        assert "cancelled_at" not in {
            column["name"] for column in inspect(engine).get_columns("orders")
        }
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT count(*) FROM users")) == 1
            assert connection.scalar(text("SELECT count(*) FROM orders")) == 1
            assert connection.scalar(text("SELECT count(*) FROM order_items")) == 1
    finally:
        engine.dispose()


@pytest.mark.postgresql
@pytest.mark.parametrize("same_reason", [True, False], ids=["same-reason", "conflict"])
def test_postgres_concurrent_cancellation(
    postgres_engine: Engine, same_reason: bool
) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from order_management.exceptions import InvalidOrderStateError

    engine = postgres_engine
    config = Config(str(INI))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    factory = sessions(engine)
    owner = UserService(factory).create("race@example.org", "Concurrent", "Fixture")
    orders = OrderService(factory)
    order = orders.create(owner.id, [ItemInput("P", "Product", 2, Decimal("5.00"))])
    gate = Barrier(2, timeout=5)

    def cancel(reason: str) -> Order | None:
        gate.wait()
        try:
            return orders.cancel_order(order.id, owner.id, reason)
        except InvalidOrderStateError:
            return None

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(cancel, "First reason")
        second = workers.submit(
            cancel, "First reason" if same_reason else "Second reason"
        )
        results = [first.result(timeout=10), second.result(timeout=10)]
    cancelled = [result for result in results if result is not None]
    assert len(cancelled) == (2 if same_reason else 1)
    saved = orders.get(order.id)
    assert saved.status is OrderStatus.CANCELLED and saved.cancelled_at is not None
    assert saved.cancelled_by_user_id == owner.id
    assert saved.total == order.total and saved.items[0].id == order.items[0].id
    assert all(
        (result.cancelled_at, result.cancellation_reason)
        == (saved.cancelled_at, saved.cancellation_reason)
        for result in cancelled
    )
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "090001")
        command.upgrade(config, "head")
        command.check(config)
    legacy = orders.get(order.id)
    assert legacy.status is OrderStatus.CANCELLED and legacy.cancelled_at is None
    assert legacy.items[0].id == order.items[0].id and legacy.total == order.total


@pytest.mark.postgresql
def test_postgres_cancel_rollback_and_audit_constraint(postgres_engine: Engine) -> None:
    from sqlalchemy import event, update
    from sqlalchemy.exc import SQLAlchemyError
    from sqlalchemy.orm import Session

    config = Config(str(INI))
    with postgres_engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    factory = sessions(postgres_engine)
    owner = UserService(factory).create("rollback@example.org", "Rollback", "Test")
    orders = OrderService(factory)
    order = orders.create(owner.id, [ItemInput("P", "Product", 2, Decimal("5.00"))])
    with pytest.raises(IntegrityError), postgres_engine.begin() as connection:
        connection.execute(
            update(Order)
            .where(Order.id == order.id)
            .values(cancellation_reason="Invalid partial audit")
        )

    def fail_after_flush(session: Session, _: object) -> None:
        status = session.scalar(select(Order.status).where(Order.id == order.id))
        assert status is OrderStatus.CANCELLED
        raise SQLAlchemyError("injected post-flush failure")

    event.listen(factory, "after_flush", fail_after_flush)
    try:
        with pytest.raises(PersistenceError):
            orders.cancel_order(order.id, owner.id, "Changed my mind")
    finally:
        event.remove(factory, "after_flush", fail_after_flush)
    saved = orders.get(order.id)
    assert saved.status is OrderStatus.PENDING
    assert (
        saved.cancelled_at,
        saved.cancellation_reason,
        saved.cancelled_by_user_id,
    ) == (None, None, None)
    assert saved.updated_at == order.updated_at
    assert saved.items[0].id == order.items[0].id and saved.total == order.total


@pytest.mark.postgresql
def test_postgres_cancel_races_order_replacement(postgres_engine: Engine) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from order_management.exceptions import InvalidOrderStateError

    config = Config(str(INI))
    with postgres_engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    factory = sessions(postgres_engine)
    owner = UserService(factory).create("update-race@example.org", "Race", "Test")
    orders = OrderService(factory)
    original = ItemInput("P", "Product", 2, Decimal("5.00"))
    replacement = ItemInput("Q", "Replacement", 3, Decimal("10.00"))
    order = orders.create(owner.id, [original])
    gate = Barrier(2, timeout=5)

    def cancel() -> Order:
        gate.wait()
        return orders.cancel_order(order.id, owner.id, "Changed my mind")

    def replace() -> bool:
        gate.wait()
        try:
            orders.replace(order.id, [replacement], currency="USD", owner_id=owner.id)
        except InvalidOrderStateError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as workers:
        cancel_result = workers.submit(cancel)
        replace_result = workers.submit(replace)
        cancelled = cancel_result.result(timeout=10)
        replaced = replace_result.result(timeout=10)

    saved = orders.get(order.id)
    expected = replacement if replaced else original
    assert saved.status is OrderStatus.CANCELLED
    assert saved.cancelled_at is not None and saved.cancelled_at.tzinfo is UTC
    assert saved.items[0].product_id == expected.product_id
    assert saved.total == cancelled.total == expected.quantity * expected.unit_price
    assert saved.items[0].id == cancelled.items[0].id
