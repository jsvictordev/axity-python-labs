"""Typed ORM queries that use a caller-owned transaction."""

from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session, joinedload, selectinload

from .models import Order, OrderStatus, User
from .validation import page_bounds


class UserRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, user: User) -> User:
        self.session.add(user)
        return user

    def get_by_id(self, identifier: UUID, *, lock: bool = False) -> User | None:
        statement = select(User).where(User.id == identifier)
        return self.session.scalar(statement.with_for_update() if lock else statement)

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email))

    def list_all(
        self, *, active: bool | None = None, limit: int = 50, offset: int = 0
    ) -> list[User]:
        page_bounds(limit, offset)
        statement = (
            select(User).order_by(User.email, User.id).limit(limit).offset(offset)
        )
        if active is not None:
            statement = statement.where(User.is_active.is_(active))
        return list(self.session.scalars(statement))

    def update(
        self, user: User, *, email: str, first_name: str, last_name: str
    ) -> None:
        user.email = email
        user.first_name = first_name
        user.last_name = last_name

    def set_active(self, user: User, active: bool) -> None:
        user.is_active = active

    def delete(self, user: User) -> None:
        self.session.delete(user)


class OrderRepository:
    def __init__(self, session: Session):
        self.session = session

    def _query(self) -> Select[Order]:
        return select(Order).options(selectinload(Order.items), joinedload(Order.user))

    def create(self, order: Order) -> Order:
        self.session.add(order)
        return order

    def get_by_id(
        self, identifier: UUID, *, lock: bool = False, owner_id: UUID | None = None
    ) -> Order | None:
        statement = self._query().where(Order.id == identifier)
        if owner_id is not None:
            statement = statement.where(Order.user_id == owner_id)
        return self.session.scalar(
            statement.with_for_update(of=Order) if lock else statement
        )

    def get_by_order_number(self, number: str) -> Order | None:
        return self.session.scalar(self._query().where(Order.order_number == number))

    def list_all(
        self,
        *,
        user_id: UUID | None = None,
        status: OrderStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Order]:
        page_bounds(limit, offset)
        statement = (
            self._query()
            .order_by(Order.created_at.desc(), Order.id)
            .limit(limit)
            .offset(offset)
        )
        if user_id is not None:
            statement = statement.where(Order.user_id == user_id)
        if status is not None:
            statement = statement.where(Order.status == status)
        return list(self.session.scalars(statement))

    def has_user_orders(self, identifier: UUID) -> bool:
        return (
            self.session.scalar(
                select(Order.id).where(Order.user_id == identifier).limit(1)
            )
            is not None
        )

    def delete(self, order: Order) -> None:
        self.session.delete(order)
