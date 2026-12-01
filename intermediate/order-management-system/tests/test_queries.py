from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import delete, event, func, insert, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from order_management.database import SessionFactory
from order_management.models import Order, OrderStatus, User
from order_management.queries import (
    ITEM_TABLE,
    ORDER_TABLE,
    USER_TABLE,
    Count,
    CurrencyTotal,
    orders_by_status,
    orders_by_user,
    top_products,
    total_units,
    totals_by_currency,
)
from order_management.services import OrderService, UserService
from order_management.validation import ItemInput

pytestmark = [pytest.mark.integration, pytest.mark.regression]


def test_core_reports_and_crud(
    engine: Engine, factory: SessionFactory, user: User, item: ItemInput
) -> None:
    with engine.begin() as connection:
        assert orders_by_status(connection) == []
        assert orders_by_user(connection) == [Count(str(user.id), 0)]
        assert total_units(connection) == 0 and totals_by_currency(connection) == []
        assert top_products(connection) == []
        core = USER_TABLE
        identifier = uuid4()
        connection.execute(
            insert(core).values(
                id=identifier,
                email="core@example.com",
                first_name="Core",
                last_name="Example",
            )
        )
        connection.execute(
            update(core).where(core.c.id == identifier).values(first_name="Updated")
        )
        row = connection.execute(
            select(core.c.first_name).where(core.c.id == identifier)
        ).one()
        assert row[0] == "Updated"
        connection.execute(delete(core).where(core.c.id == identifier))
    service = OrderService(factory)
    usd = service.create(user.id, [item], currency="USD")
    mxn = service.create(user.id, [item], currency="MXN")
    service.create(user.id, [item])
    for order in (usd, mxn):
        for status in (
            OrderStatus.CONFIRMED,
            OrderStatus.PROCESSING,
            OrderStatus.COMPLETED,
        ):
            service.advance(order.id, status)
    with engine.connect() as connection:
        assert orders_by_status(connection) == [
            Count("completed", 2),
            Count("pending", 1),
        ]
        assert orders_by_user(connection) == [Count(str(user.id), 3)]
        assert total_units(connection) == 4
        assert totals_by_currency(connection) == [
            CurrencyTotal("MXN", Decimal("200.02")),
            CurrencyTotal("USD", Decimal("200.02")),
        ]
        assert top_products(connection, limit=1) == [Count("KEYBOARD-1", 4)]


def test_fk_cascade_restrict_and_check_constraints(
    engine: Engine, factory: SessionFactory, user: User, item: ItemInput
) -> None:
    service = OrderService(factory)
    order = service.create(user.id, [item])
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(delete(USER_TABLE).where(USER_TABLE.c.id == user.id))
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            insert(ITEM_TABLE).values(
                order_id=uuid4(),
                product_id="P",
                product_name="Name",
                unit_price=0,
                quantity=1,
            )
        )
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            update(ORDER_TABLE)
            .where(ORDER_TABLE.c.id == order.id)
            .values(currency="CAD")
        )
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            update(ITEM_TABLE)
            .where(ITEM_TABLE.c.order_id == order.id)
            .values(unit_price=-1)
        )
    with engine.begin() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        connection.execute(delete(ORDER_TABLE).where(ORDER_TABLE.c.id == order.id))
        assert connection.scalar(select(func.count()).select_from(ITEM_TABLE)) == 0


def test_n_plus_one_and_eager_loading(
    engine: Engine, factory: SessionFactory, user: User, item: ItemInput
) -> None:
    service = OrderService(factory)
    for _ in range(3):
        service.create(user.id, [item])
    statements: list[str] = []

    def count(
        _connection: object, _cursor: object, statement: str, *_args: object
    ) -> None:
        if statement.lstrip().startswith("SELECT"):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", count)
    try:
        with Session(engine) as session:
            lazy = list(session.scalars(select(Order)))
            assert sum(len(order.items) for order in lazy) == 3
        assert len(statements) == 4
        statements.clear()
        eager = service.list()
        assert sum(len(order.items) for order in eager) == 3
        assert all(order.user.id == user.id for order in eager)
        assert len(statements) == 2
    finally:
        event.remove(engine, "before_cursor_execute", count)


def test_orders_by_user_includes_zero(
    engine: Engine, factory: SessionFactory, user: User, item: ItemInput
) -> None:
    other = UserService(factory).create("without@example.com", "No", "Orders")
    OrderService(factory).create(user.id, [item])
    with engine.connect() as connection:
        assert orders_by_user(connection, limit=2) == [
            Count(str(user.id), 1),
            Count(str(other.id), 0),
        ]
