"""Order states and the state transitions allowed by the lab."""

from enum import StrEnum


class OrderStatus(StrEnum):
    """Stage in the commercial life cycle."""

    DRAFT = "DRAFT"
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    PAID = "PAID"
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"
