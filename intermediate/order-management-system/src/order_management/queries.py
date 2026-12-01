"""Bound and grouped SQLAlchemy Core reports over the mapped tables."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Numeric, cast, func, select
from sqlalchemy.engine import Connection

from .database import Base
from .models import CENT, OrderStatus
from .validation import page_bounds

ORDER_TABLE = Base.metadata.tables["orders"]
USER_TABLE = Base.metadata.tables["users"]
ITEM_TABLE = Base.metadata.tables["order_items"]


@dataclass(frozen=True, slots=True)
class Count:
    key: str
    count: int


@dataclass(frozen=True, slots=True)
class CurrencyTotal:
    currency: str
    total: Decimal


def orders_by_status(connection: Connection) -> list[Count]:
    result = connection.execute(
        select(ORDER_TABLE.c.status, func.count())
        .group_by(ORDER_TABLE.c.status)
        .order_by(ORDER_TABLE.c.status)
    )
    return [Count(str(status), int(count)) for status, count in result]


def orders_by_user(connection: Connection, *, limit: int = 50) -> list[Count]:
    page_bounds(limit, 0)
    order_count = func.count(ORDER_TABLE.c.id)
    result = connection.execute(
        select(USER_TABLE.c.id, order_count)
        .select_from(
            USER_TABLE.outerjoin(ORDER_TABLE, USER_TABLE.c.id == ORDER_TABLE.c.user_id)
        )
        .group_by(USER_TABLE.c.id)
        .order_by(order_count.desc(), USER_TABLE.c.id)
        .limit(limit)
    )
    return [Count(str(identifier), int(count)) for identifier, count in result]


def total_units(connection: Connection) -> int:
    statement = (
        select(func.sum(ITEM_TABLE.c.quantity))
        .select_from(
            ITEM_TABLE.join(ORDER_TABLE, ITEM_TABLE.c.order_id == ORDER_TABLE.c.id)
        )
        .where(ORDER_TABLE.c.status == OrderStatus.COMPLETED)
    )
    return int(connection.scalar(statement) or 0)


def totals_by_currency(connection: Connection) -> list[CurrencyTotal]:
    amount = cast(
        func.sum(ITEM_TABLE.c.quantity * ITEM_TABLE.c.unit_price), Numeric(38, 2)
    )
    statement = (
        select(ORDER_TABLE.c.currency, amount)
        .select_from(
            ORDER_TABLE.join(ITEM_TABLE, ORDER_TABLE.c.id == ITEM_TABLE.c.order_id)
        )
        .where(ORDER_TABLE.c.status == OrderStatus.COMPLETED)
        .group_by(ORDER_TABLE.c.currency)
        .order_by(ORDER_TABLE.c.currency)
    )
    return [
        CurrencyTotal(
            str(currency), Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)
        )
        for currency, value in connection.execute(statement)
    ]


def top_products(connection: Connection, *, limit: int = 5) -> list[Count]:
    page_bounds(limit, 0)
    quantity = func.sum(ITEM_TABLE.c.quantity)
    statement = (
        select(ITEM_TABLE.c.product_id, quantity)
        .select_from(
            ITEM_TABLE.join(ORDER_TABLE, ITEM_TABLE.c.order_id == ORDER_TABLE.c.id)
        )
        .where(ORDER_TABLE.c.status == OrderStatus.COMPLETED)
        .group_by(ITEM_TABLE.c.product_id)
        .order_by(quantity.desc(), ITEM_TABLE.c.product_id)
        .limit(limit)
    )
    return [
        Count(str(product), int(count))
        for product, count in connection.execute(statement)
    ]
