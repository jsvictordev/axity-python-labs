"""CLI for the first module of the Order Management System."""

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from dataclasses import asdict
from decimal import Decimal, DecimalException
from pathlib import Path
from uuid import UUID

from .config import load_settings
from .database import SessionFactory, make_engine, sessions
from .exceptions import (
    NotFoundError,
    OrderManagementError,
    PersistenceError,
    ValidationError,
)
from .models import Order, OrderStatus, User
from .performance_cli import add_commands, dispatch
from .queries import (
    orders_by_status,
    orders_by_user,
    top_products,
    total_units,
    totals_by_currency,
)
from .seed import seed
from .services import OrderService, UserService
from .validation import ItemInput

logger = logging.getLogger(__name__)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage users, orders and reports.")
    root = parser.add_subparsers(dest="command", required=True)
    users = root.add_parser("users").add_subparsers(dest="action", required=True)
    for action in ("create", "update"):
        edit = users.add_parser(action)
        if action == "update":
            edit.add_argument("id", type=UUID)
        edit.add_argument("--email", required=True)
        edit.add_argument("--first-name", required=True)
        edit.add_argument("--last-name", required=True)
    for action in ("get", "activate", "deactivate", "delete"):
        users.add_parser(action).add_argument("id", type=UUID)
    user_list = users.add_parser("list")
    user_list.add_argument(
        "--active", action=argparse.BooleanOptionalAction, default=None
    )
    user_list.add_argument("--limit", type=int, default=50)
    user_list.add_argument("--offset", type=int, default=0)

    orders = root.add_parser("orders").add_subparsers(dest="action", required=True)
    create = orders.add_parser("create")
    create.add_argument("--user-id", type=UUID, required=True)
    create.add_argument("--items-file", type=Path, required=True)
    create.add_argument("--currency", default="MXN")
    for action in ("get", "delete", "advance"):
        order = orders.add_parser(action)
        order.add_argument("id", type=UUID)
        if action == "advance":
            order.add_argument("status", type=OrderStatus, choices=list(OrderStatus))
    order_list = orders.add_parser("list")
    order_list.add_argument("--user-id", type=UUID)
    order_list.add_argument("--status", type=OrderStatus, choices=list(OrderStatus))
    order_list.add_argument("--limit", type=int, default=50)
    order_list.add_argument("--offset", type=int, default=0)

    reports = root.add_parser("reports")
    reports.add_argument(
        "action",
        choices=(
            "orders-by-status",
            "orders-by-user",
            "top-products",
            "units",
            "totals-by-currency",
        ),
    )
    root.add_parser("seed")
    add_commands(root)
    return parser


def _read_items(path: Path) -> list[ItemInput]:
    try:
        with path.open(encoding="utf-8") as stream:
            value: object = json.load(stream, parse_float=Decimal)
        if not isinstance(value, list):
            raise ValidationError("Items file must contain a JSON array.")
        items = []
        for row in value:
            if not isinstance(row, dict) or set(row) != {
                "product_id",
                "product_name",
                "quantity",
                "unit_price",
            }:
                raise ValidationError("Invalid item fields.")
            identifier, name, quantity, raw_price = (
                row["product_id"],
                row["product_name"],
                row["quantity"],
                row["unit_price"],
            )
            if (
                not isinstance(identifier, str)
                or not isinstance(name, str)
                or type(quantity) is not int
                or type(raw_price) not in {str, int, Decimal}
            ):
                raise ValidationError("Invalid item field types.")
            items.append(ItemInput(identifier, name, quantity, Decimal(raw_price)))
        return items
    except (OSError, UnicodeError, json.JSONDecodeError, DecimalException) as error:
        raise ValidationError("Could not read a valid items file.") from error


def _user(user: User) -> dict[str, object]:
    return {
        "id": str(user.id),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat(),
        "updated_at": user.updated_at.isoformat(),
    }


def _order(order: Order) -> dict[str, object]:
    return {
        "id": str(order.id),
        "order_number": order.order_number,
        "user_id": str(order.user_id),
        "status": order.status.value,
        "currency": order.currency,
        "subtotal": str(order.subtotal),
        "total": str(order.total),
        "total_units": order.total_units,
        "items": [
            {
                "id": str(item.id),
                "product_id": item.product_id,
                "product_name": item.product_name,
                "quantity": item.quantity,
                "unit_price": str(item.unit_price),
                "subtotal": str(item.subtotal),
            }
            for item in order.items
        ],
    }


def _users(args: argparse.Namespace, factory: SessionFactory) -> object:
    service = UserService(factory)
    match args.action:
        case "create":
            return _user(service.create(args.email, args.first_name, args.last_name))
        case "update":
            return _user(
                service.update(
                    args.id,
                    email=args.email,
                    first_name=args.first_name,
                    last_name=args.last_name,
                )
            )
        case "get":
            return _user(service.get(args.id))
        case "activate":
            return _user(service.activate(args.id))
        case "deactivate":
            return _user(service.deactivate(args.id))
        case "delete":
            service.delete(args.id)
            return {"deleted": True}
        case _:
            return [
                _user(item)
                for item in service.list(
                    active=args.active, limit=args.limit, offset=args.offset
                )
            ]


def _orders(args: argparse.Namespace, factory: SessionFactory) -> object:
    service = OrderService(factory)
    match args.action:
        case "create":
            return _order(
                service.create(
                    args.user_id, _read_items(args.items_file), currency=args.currency
                )
            )
        case "get":
            return _order(service.get(args.id))
        case "delete":
            service.delete(args.id)
            return {"deleted": True}
        case "advance":
            return _order(service.advance(args.id, args.status))
        case _:
            return [
                _order(item)
                for item in service.list(
                    status=args.status,
                    user_id=args.user_id,
                    limit=args.limit,
                    offset=args.offset,
                )
            ]


def _reports(args: argparse.Namespace, factory: SessionFactory) -> object:
    from .database import read_session

    with read_session(factory) as session:
        connection = session.connection()
        match args.action:
            case "orders-by-status":
                return [asdict(item) for item in orders_by_status(connection)]
            case "orders-by-user":
                return [asdict(item) for item in orders_by_user(connection)]
            case "top-products":
                return [asdict(item) for item in top_products(connection)]
            case "units":
                return {"units": total_units(connection)}
            case _:
                return [
                    {"currency": item.currency, "total": str(item.total)}
                    for item in totals_by_currency(connection)
                ]


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command, closing every connection before returning."""
    args = _parser().parse_args(argv)
    try:
        settings = load_settings()
        logging.basicConfig(
            level=settings.log_level, format="%(levelname)s %(name)s: %(message)s"
        )
        if args.command in {"inventory", "concurrency", "benchmark", "profile"}:
            logging.getLogger("httpx").setLevel(logging.WARNING)
            print(json.dumps(dispatch(args), ensure_ascii=False, indent=2))
            return 0
        engine = make_engine(settings)
        try:
            factory = sessions(engine)
            if args.command == "seed":
                users, orders = seed(factory)
                result: object = {"users_created": users, "orders_created": orders}
            else:
                commands = {"users": _users, "orders": _orders, "reports": _reports}
                result = commands[args.command](args, factory)
        finally:
            engine.dispose()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except NotFoundError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 3
    except PersistenceError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 4
    except OrderManagementError as error:
        logger.warning("Command rejected")
        print(f"Error: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
