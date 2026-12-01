"""Small transactional seed using stable fictional identifiers."""

from decimal import Decimal

from .database import SessionFactory, write_transaction
from .models import Order, OrderStatus, User
from .repositories import OrderRepository, UserRepository
from .validation import ItemInput, build_item


def seed(factory: SessionFactory) -> tuple[int, int]:
    """Insert missing fixture rows and leave every existing row untouched."""
    users_created = orders_created = 0
    with write_transaction(factory) as session:
        users, orders = UserRepository(session), OrderRepository(session)
        for number, email, name, status, code, quantity in (
            (1, "ana@example.com", "Ana", OrderStatus.PENDING, "MXN", 2),
            (2, "sam@example.com", "Sam", OrderStatus.COMPLETED, "USD", 3),
            (3, "sam@example.com", "Sam", OrderStatus.PROCESSING, "USD", 1),
        ):
            user = users.get_by_email(email)
            if user is None:
                user = users.create(
                    User(email=email, first_name=name, last_name="Demo")
                )
                users_created += 1
            external_id = f"OMS-DEMO-{number:03}"
            if orders.get_by_order_number(external_id) is None and user.is_active:
                orders.create(
                    Order(
                        user=user,
                        order_number=external_id,
                        status=status,
                        currency=code,
                        items=[
                            build_item(
                                ItemInput(
                                    "KEYBOARD", "Keyboard", quantity, Decimal("100.00")
                                )
                            ),
                            build_item(
                                ItemInput("CABLE", "USB cable", 1, Decimal("12.50"))
                            ),
                        ],
                    )
                )
                orders_created += 1
    return users_created, orders_created
