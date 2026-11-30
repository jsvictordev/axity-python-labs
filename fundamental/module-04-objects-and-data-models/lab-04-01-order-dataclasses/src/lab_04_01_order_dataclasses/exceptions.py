"""Errors raised by domain rules."""


class DomainError(ValueError):
    """Base class for invalid domain operations."""


class InvalidMoneyError(DomainError):
    """An amount or rate is outside the monetary contract."""


class InvalidOrderError(DomainError):
    """An order or one of its inputs violates a business rule."""


class InvalidOrderStatusTransitionError(InvalidOrderError):
    """The requested state change is unavailable."""


class OrderModificationNotAllowedError(InvalidOrderError):
    """The order is no longer editable."""


class OrderItemNotFoundError(InvalidOrderError):
    """The order has no line for the selected product."""
