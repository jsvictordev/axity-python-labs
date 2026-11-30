"""Accumulate monetary dimensions without comparing distinct currencies."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from zoneinfo import ZoneInfo

from .contracts import Sale, cents

ZERO = Decimal("0.00")


@dataclass
class Totals:
    records: int = 0
    units: int = 0
    gross_amount: Decimal = ZERO
    discount_amount: Decimal = ZERO
    net_amount: Decimal = ZERO
    minimum_net: Decimal | None = None
    maximum_net: Decimal | None = None
    orders: set[str] = field(default_factory=set)

    def add(self, sale: Sale, gross: Decimal, discount: Decimal, net: Decimal) -> None:
        self.records += 1
        self.units += sale.quantity
        self.gross_amount += gross
        self.discount_amount += discount
        self.net_amount += net
        self.minimum_net = (
            net if self.minimum_net is None else min(net, self.minimum_net)
        )
        self.maximum_net = (
            net if self.maximum_net is None else max(net, self.maximum_net)
        )
        self.orders.add(sale.order_id)

    def snapshot(self) -> dict[str, object]:
        return {
            "records": self.records,
            "units": self.units,
            "unique_orders": len(self.orders),
            "gross_amount": self.gross_amount,
            "discount_amount": self.discount_amount,
            "net_amount": self.net_amount,
            "average_order_value": cents(self.net_amount / len(self.orders)),
            "average_record_value": cents(self.net_amount / self.records),
            "average_unit_value": cents(self.net_amount / self.units),
            "minimum_record_value": self.minimum_net,
            "maximum_record_value": self.maximum_net,
        }


class Aggregator:
    """Collect global counts and currency-specific grouped totals."""

    def __init__(self, timezone: str, limit: int):
        self.zone = ZoneInfo(timezone)
        self.limit = limit
        self.currency: dict[str, Totals] = defaultdict(Totals)
        self.groups: dict[str, dict[str, dict[str, Totals]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(Totals))
        )
        self.orders: set[str] = set()
        self.products: Counter[str] = Counter()
        self.stores: set[str] = set()
        self.categories: Counter[str] = Counter()
        self.payments: Counter[str] = Counter()
        self.units = 0

    def add(self, sale: Sale) -> None:
        day = sale.sale_date.astimezone(self.zone).date()
        self.orders.add(sale.order_id)
        self.products[sale.product_id] += sale.quantity
        self.stores.add(sale.store_id)
        self.categories[sale.category] += sale.quantity
        self.payments[sale.payment_method.value] += 1
        self.units += sale.quantity
        amounts = (sale.gross_amount, sale.discount_amount, sale.net_amount)
        self.currency[sale.currency].add(sale, *amounts)
        for name, key in (
            ("store", sale.store_id),
            ("product", sale.product_id),
            ("category", sale.category),
            ("payment_method", sale.payment_method.value),
            ("day", day.isoformat()),
            ("month", f"{day:%Y-%m}"),
            ("year", f"{day:%Y}"),
        ):
            self.groups[name][key][sale.currency].add(sale, *amounts)

    def build(self) -> dict[str, object]:
        return {
            "unique_orders": len(self.orders),
            "unique_products": len(self.products),
            "unique_stores": len(self.stores),
            "total_units": self.units,
            "totals_by_currency": {
                key: value.snapshot() for key, value in self.currency.items()
            },
        }

    def groupings(self) -> dict[str, object]:
        return {
            group: {
                key: {code: total.snapshot() for code, total in currencies.items()}
                for key, currencies in rows.items()
            }
            for group, rows in self.groups.items()
        }

    def _rank(
        self, values: dict[str, int] | dict[str, Decimal]
    ) -> list[dict[str, object]]:
        keys = sorted(values, key=lambda key: (-values[key], key))
        return [{"key": key, "value": values[key]} for key in keys[: self.limit]]

    def _rank_money(self, name: str) -> dict[str, object]:
        return {
            currency: self._rank(
                {
                    key: totals[currency].net_amount
                    for key, totals in self.groups.get(name, {}).items()
                    if currency in totals
                }
            )
            for currency in self.currency
        }

    def rankings(self) -> dict[str, object]:
        return {
            "products_by_units": self._rank(self.products),
            "products_by_net": self._rank_money("product"),
            "stores_by_net": self._rank_money("store"),
            "categories_by_units": self._rank(self.categories),
            "payment_methods_by_records": self._rank(self.payments),
        }
