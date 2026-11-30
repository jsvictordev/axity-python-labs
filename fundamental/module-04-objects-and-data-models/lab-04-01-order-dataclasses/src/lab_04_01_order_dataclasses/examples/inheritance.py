"""Polymorphic delivery quotes, separate from the order aggregate."""

from decimal import Decimal

from ..money import money


class StandardDelivery:
    """Quote a fixed standard delivery price."""

    BASE_COST = Decimal("30.00")

    def quote(self) -> Decimal:
        """Return the standard cost."""
        return self.BASE_COST


class ExpressDelivery(StandardDelivery):
    """Specialize the delivery quote with an express surcharge."""

    def __init__(self, surcharge: Decimal = Decimal("20.00")):
        self._surcharge = money(surcharge)

    def quote(self) -> Decimal:
        """Return the base cost plus the surcharge."""
        return super().quote() + self._surcharge
