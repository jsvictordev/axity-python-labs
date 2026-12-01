"""Business rules and transactional application operations."""

import logging
from collections.abc import Sequence
from decimal import Decimal
from operator import attrgetter
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import SessionFactory, read_session, utc_now, write_transaction
from .exceptions import (
    DuplicateUserError,
    InactiveUserError,
    InvalidOrderStateError,
    OrderItemNotFoundError,
    OrderNotFoundError,
    UserHasOrdersError,
    UserNotFoundError,
    ValidationError,
)
from .models import Order, OrderItem, OrderStatus, User
from .repositories import OrderRepository, UserRepository
from .validation import (
    ItemInput,
    build_item,
    clean_text,
    currency_code,
    normalize_email,
)

logger = logging.getLogger(__name__)
_item_snapshot = attrgetter("product_id", "product_name", "quantity", "unit_price")
_NEXT_STATUS = {
    OrderStatus.PENDING: OrderStatus.CONFIRMED,
    OrderStatus.CONFIRMED: OrderStatus.PROCESSING,
    OrderStatus.PROCESSING: OrderStatus.COMPLETED,
}


def _require_user(user: User | None) -> User:
    if user is None:
        raise UserNotFoundError("User not found.")
    return user


def _require_order(order: Order | None) -> Order:
    if order is None:
        raise OrderNotFoundError("Order not found.")
    return order


def _flush_user(session: Session) -> None:
    # The unique constraint also covers concurrent requests across sessions.
    try:
        session.flush()
    except IntegrityError as error:
        original = error.orig
        diagnostic = getattr(original, "diag", None)
        if (
            getattr(diagnostic, "constraint_name", None) == "uq_users_email"
            or str(original) == "UNIQUE constraint failed: users.email"
        ):
            raise DuplicateUserError("Email is already registered.") from error
        raise


class UserService:
    def __init__(self, factory: SessionFactory):
        self.factory = factory

    def create(
        self,
        email: str,
        first_name: str,
        last_name: str,
        *,
        password_hash: str | None = None,
    ) -> User:
        with write_transaction(self.factory) as session:
            user = UserRepository(session).create(
                User(
                    email=normalize_email(email),
                    password_hash=password_hash,
                    first_name=clean_text(first_name, 100, "First name"),
                    last_name=clean_text(last_name, 100, "Last name"),
                )
            )
            _flush_user(session)
            session.refresh(user)
        logger.info("User created")
        return user

    def get(self, identifier: UUID) -> User:
        with read_session(self.factory) as session:
            return _require_user(UserRepository(session).get_by_id(identifier))

    def get_by_email(self, email: str) -> User:
        with read_session(self.factory) as session:
            return _require_user(
                UserRepository(session).get_by_email(normalize_email(email))
            )

    def list(
        self, *, active: bool | None = None, limit: int = 50, offset: int = 0
    ) -> list[User]:
        with read_session(self.factory) as session:
            return UserRepository(session).list_all(
                active=active, limit=limit, offset=offset
            )

    def update(
        self,
        identifier: UUID,
        *,
        email: str | None = None,
        first_name: str | None = None,
        last_name: str | None = None,
    ) -> User:
        with write_transaction(self.factory) as session:
            repository = UserRepository(session)
            user = _require_user(repository.get_by_id(identifier, lock=True))
            repository.update(
                user,
                email=user.email if email is None else normalize_email(email),
                first_name=(
                    user.first_name
                    if first_name is None
                    else clean_text(first_name, 100, "First name")
                ),
                last_name=(
                    user.last_name
                    if last_name is None
                    else clean_text(last_name, 100, "Last name")
                ),
            )
            _flush_user(session)
            session.refresh(user)
        return user

    def activate(self, identifier: UUID) -> User:
        return self._set_active(identifier, True)

    def deactivate(self, identifier: UUID) -> User:
        return self._set_active(identifier, False)

    def _set_active(self, identifier: UUID, active: bool) -> User:
        with write_transaction(self.factory) as session:
            repository = UserRepository(session)
            user = _require_user(repository.get_by_id(identifier, lock=True))
            repository.set_active(user, active)
            session.flush()
            session.refresh(user)
        logger.info("User activated" if active else "User deactivated")
        return user

    def delete(self, identifier: UUID) -> None:
        with write_transaction(self.factory) as session:
            repository = UserRepository(session)
            user = _require_user(repository.get_by_id(identifier, lock=True))
            if OrderRepository(session).has_user_orders(identifier):
                raise UserHasOrdersError("A user with order history cannot be deleted.")
            repository.delete(user)


class OrderService:
    def __init__(self, factory: SessionFactory):
        self.factory = factory

    def create(
        self,
        user_id: UUID,
        items: Sequence[ItemInput],
        *,
        currency: str = "MXN",
        order_number: str | None = None,
    ) -> Order:
        if not items:
            raise ValidationError("An order requires at least one item.")
        with write_transaction(self.factory) as session:
            user = _require_user(UserRepository(session).get_by_id(user_id, lock=True))
            if not user.is_active:
                raise InactiveUserError("Inactive users cannot place orders.")
            number = (
                f"ORD-{uuid4().hex.upper()}"
                if order_number is None
                else clean_text(order_number, 64, "Order number")
            )
            order = OrderRepository(session).create(
                Order(
                    user=user,
                    order_number=number,
                    currency=currency_code(currency),
                    status=OrderStatus.PENDING,
                    items=[build_item(item) for item in items],
                )
            )
            session.flush()
        logger.info("Order created")
        return order

    def get(self, identifier: UUID, *, owner_id: UUID | None = None) -> Order:
        with read_session(self.factory) as session:
            return _require_order(
                OrderRepository(session).get_by_id(identifier, owner_id=owner_id)
            )

    def get_by_number(self, number: str) -> Order:
        with read_session(self.factory) as session:
            return _require_order(OrderRepository(session).get_by_order_number(number))

    def list(
        self,
        *,
        user_id: UUID | None = None,
        status: OrderStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Order]:
        with read_session(self.factory) as session:
            return OrderRepository(session).list_all(
                user_id=user_id,
                status=status,
                limit=limit,
                offset=offset,
            )

    def _pending(
        self, session: Session, identifier: UUID, owner_id: UUID | None
    ) -> Order:
        order = _require_order(
            OrderRepository(session).get_by_id(identifier, lock=True, owner_id=owner_id)
        )
        if order.status is not OrderStatus.PENDING:
            raise InvalidOrderStateError(
                "Only pending orders may be edited or deleted."
            )
        return order

    @staticmethod
    def _item(order: Order, item_id: UUID) -> OrderItem:
        found = next((item for item in order.items if item.id == item_id), None)
        if found is None:
            raise OrderItemNotFoundError("Order item not found.")
        return found

    def replace(
        self,
        identifier: UUID,
        items: Sequence[ItemInput],
        *,
        currency: str,
        owner_id: UUID,
    ) -> Order:
        if not items:
            raise ValidationError("An order requires at least one item.")
        with write_transaction(self.factory) as session:
            order = self._pending(session, identifier, owner_id)
            code = currency_code(currency)
            replacement = [build_item(item) for item in items]
            if list(map(_item_snapshot, order.items)) != list(
                map(_item_snapshot, replacement)
            ):
                order.items = replacement
                order.updated_at = utc_now()
            order.currency = code
            session.flush()
        return order

    def add_item(
        self, identifier: UUID, data: ItemInput, *, owner_id: UUID | None = None
    ) -> Order:
        with write_transaction(self.factory) as session:
            order = self._pending(session, identifier, owner_id)
            order.items.append(build_item(data))
            order.updated_at = utc_now()
            session.flush()
        logger.info("Order item added")
        return order

    def update_item(
        self,
        identifier: UUID,
        item_id: UUID,
        data: ItemInput,
        *,
        owner_id: UUID | None = None,
    ) -> Order:
        return self.patch_item(
            identifier,
            item_id,
            product_id=data.product_id,
            product_name=data.product_name,
            quantity=data.quantity,
            unit_price=data.unit_price,
            owner_id=owner_id,
        )

    def patch_item(
        self,
        identifier: UUID,
        item_id: UUID,
        *,
        product_id: str | None = None,
        product_name: str | None = None,
        quantity: int | None = None,
        unit_price: Decimal | None = None,
        owner_id: UUID | None = None,
    ) -> Order:
        with write_transaction(self.factory) as session:
            order = self._pending(session, identifier, owner_id)
            item = self._item(order, item_id)
            replacement = build_item(
                ItemInput(
                    item.product_id if product_id is None else product_id,
                    item.product_name if product_name is None else product_name,
                    item.quantity if quantity is None else quantity,
                    item.unit_price if unit_price is None else unit_price,
                )
            )
            item.product_id = replacement.product_id
            item.product_name = replacement.product_name
            item.quantity = replacement.quantity
            item.unit_price = replacement.unit_price
            order.updated_at = utc_now()
        logger.info("Order item updated")
        return order

    def remove_item(
        self, identifier: UUID, item_id: UUID, *, owner_id: UUID | None = None
    ) -> Order:
        with write_transaction(self.factory) as session:
            order = self._pending(session, identifier, owner_id)
            item = self._item(order, item_id)
            if len(order.items) == 1:
                raise ValidationError("An order must retain at least one item.")
            order.items.remove(item)
            order.updated_at = utc_now()
        logger.info("Order item removed")
        return order

    def cancel_order(self, order_id: UUID, user_id: UUID, reason: str) -> Order:
        with write_transaction(self.factory) as session:
            order = _require_order(
                OrderRepository(session).get_by_id(
                    order_id, lock=True, owner_id=user_id
                )
            )
            order.cancel(reason, utc_now())
        return order

    def advance(self, identifier: UUID, target: OrderStatus) -> Order:
        with write_transaction(self.factory) as session:
            order = _require_order(
                OrderRepository(session).get_by_id(identifier, lock=True)
            )
            if (
                not isinstance(target, OrderStatus)
                or _NEXT_STATUS.get(order.status) is not target
            ):
                raise InvalidOrderStateError("Order status transition is not allowed.")
            order.status = target
            order.updated_at = utc_now()
        logger.info("Order status advanced")
        return order

    def delete(self, identifier: UUID, *, owner_id: UUID | None = None) -> None:
        with write_transaction(self.factory) as session:
            OrderRepository(session).delete(
                self._pending(session, identifier, owner_id)
            )
        logger.info("Order deleted")
