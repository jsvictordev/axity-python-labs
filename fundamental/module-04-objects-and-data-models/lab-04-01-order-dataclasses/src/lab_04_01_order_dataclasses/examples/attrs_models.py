"""A small catalog example implementing attrs conversions and validation."""

from decimal import Decimal

import attrs

from ..money import money


@attrs.frozen
class Price:
    """Store a normalized monetary value with a generated value contract."""

    amount: Decimal = attrs.field(converter=money)


@attrs.define
class CatalogEntry:
    """A mutable catalog label, immutable price, and independent tags."""

    sku: str = attrs.field(
        converter=lambda sku: sku.strip() if isinstance(sku, str) else sku,
        validator=[attrs.validators.instance_of(str), attrs.validators.min_len(1)],
    )
    price: Price = attrs.field(validator=attrs.validators.instance_of(Price))
    tags: list[str] = attrs.field(factory=list)
