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
