"""Public domain, configuration and persistence errors."""


class OrderManagementError(Exception):
    """Base error for expected OMS failures."""


class ConfigurationError(OrderManagementError):
    """Unsupported database or environment configuration."""


class ValidationError(OrderManagementError):
    """An input violates a business or format constraint."""


class NotFoundError(OrderManagementError):
    """The requested entity does not exist."""


class UserNotFoundError(NotFoundError):
    pass


class OrderNotFoundError(NotFoundError):
    pass


class OrderItemNotFoundError(NotFoundError):
    pass


class DuplicateUserError(OrderManagementError):
    pass


class InactiveUserError(OrderManagementError):
    pass


class UserHasOrdersError(OrderManagementError):
    pass


class InvalidOrderStateError(OrderManagementError):
    pass


class PersistenceError(OrderManagementError):
    """The database operation failed. Details are available through chaining."""


class AuthenticationError(OrderManagementError):
    """Credentials or bearer token are invalid."""
