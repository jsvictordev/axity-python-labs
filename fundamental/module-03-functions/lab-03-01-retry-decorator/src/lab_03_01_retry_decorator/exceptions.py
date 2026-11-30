class RetryError(Exception):
    """Base exception for retry-related errors."""


class InvalidRetryConfigurationError(RetryError):
    """Raised when the retry configuration is invalid."""


class ServiceError(Exception):
    """Base exception for simulated service errors."""


class TransientServiceError(ServiceError):
    """Raised when a temporary service failure occurs."""


class PermanentServiceError(ServiceError):
    """Raised when a non-recoverable service failure occurs."""
