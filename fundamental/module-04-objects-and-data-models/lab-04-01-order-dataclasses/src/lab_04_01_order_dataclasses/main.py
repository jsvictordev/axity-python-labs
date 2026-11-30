"""Interactive examples of composing and managing a commercial order."""

import sys
from dataclasses import asdict, replace

import attrs

from .enums import OrderStatus
from .examples.attrs_models import CatalogEntry, Price
from .examples.dataclass_comparison import (
    DataLabel,
    OrderRank,
    RegularLabel,
    sort_orders,
)
from .examples.inheritance import ExpressDelivery, StandardDelivery
from .exceptions import DomainError
from .models.order import Order
from .money import decimal_value
from .simulated_data import catalog, sample_order

MENU = """
AXITY PYTHON LABS · Order Domain Model - Dataclasses
1. Create sample order
2. Display current order
3. Add product to order
4. Remove order item
5. Update item quantity
6. Apply discount
7. Show order calculations
8. Change order status
9. Compare and sort orders
10. Demonstrate inheritance and composition
11. Demonstrate dunder methods
12. Compare regular classes and dataclasses
13. Demonstrate attrs
14. Update shipping cost
0. Exit
"""


def show_calculations(order: Order) -> None:
    """Display the domain's monetary results."""
    for label, value in (
        ("Subtotal", order.subtotal),
        ("Discount", order.discount_amount),
        ("Net subtotal", order.net_subtotal),
        ("Tax", order.tax_amount),
        ("Shipping", order.shipping_cost),
        ("Total", order.total),
    ):
        print(f"{label}: {value:.2f}")


def _add_product(order: Order) -> None:
    products = {product.id: product for product in catalog()}
    print("Products:", ", ".join(products))
    product = products.get(input("Product ID: ").strip())
    if product is None:
        raise DomainError("Unknown product.")
    order.add_product(product, int(input("Quantity: ")))


def _demonstrate_comparisons(order: Order) -> None:
    other = sample_order("ORD-002", day=2)
    print("Same ID:", order == sample_order(order.id))
    print("Same object:", order is other)
    print("Rank comparison:", OrderRank.from_order(order) < OrderRank.from_order(other))
    for key in ("total", "created_at", "total_quantity", "id"):
        print(key, [item.id for item in sort_orders([other, order], key)])


def _demonstrate_attrs() -> None:
    entry = CatalogEntry(" SKU-001 ", Price("12.345"))
    print("attrs:", attrs.asdict(entry))
    print("Evolved:", attrs.evolve(entry, price=Price("15")))


def main() -> int:
    """Run the educational menu and handle expected input errors."""
    order = sample_order()
    try:
        while True:
            print(MENU)
            try:
                match input("Select an option: ").strip():
                    case "0":
                        print("Goodbye.")
                        return 0
                    case "1":
                        order = sample_order()
                        print("Sample order created.")
                    case "2":
                        print(order)
                        for item in order:
                            print(
                                f"{item.product_id}: {item.quantity} × {item.unit_price:.2f}"
                            )
                    case "3":
                        _add_product(order)
                    case "4":
                        order.remove_item(input("Product ID: "))
                    case "5":
                        order.update_quantity(
                            input("Product ID: "), int(input("Quantity: "))
                        )
                    case "6":
                        order.apply_discount(
                            input("Product ID: "),
                            decimal_value(input("Discount (0 to 1): ")),
                        )
                    case "7":
                        show_calculations(order)
                    case "8":
                        print("States:", ", ".join(OrderStatus))
                        order.transition_to(
                            OrderStatus(input("New status: ").strip().upper())
                        )
                        print("Status:", order.status)
                    case "9":
                        _demonstrate_comparisons(order)
                    case "10":
                        for delivery in (StandardDelivery(), ExpressDelivery()):
                            print(f"{type(delivery).__name__}: {delivery.quote():.2f}")
                        print(
                            "Composition:",
                            order.customer.name,
                            order.item_count,
                            "lines",
                        )
                    case "11":
                        print(
                            repr(order),
                            str(order),
                            len(order),
                            list(order),
                            "PROD-001" in order,
                        )
                    case "12":
                        label = DataLabel("SKU-001")
                        print(
                            RegularLabel("SKU-001"),
                            label,
                            asdict(replace(label, code="SKU-002")),
                        )
                    case "13":
                        _demonstrate_attrs()
                    case "14":
                        order.update_shipping(decimal_value(input("Shipping cost: ")))
                    case _:
                        print("Invalid option.")
            except ValueError as error:
                print(f"Error: {error}")
    except EOFError:
        print("\nEnd of input. Goodbye.")
        return 0
    except KeyboardInterrupt:
        print("\nInterrupted. Goodbye.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
