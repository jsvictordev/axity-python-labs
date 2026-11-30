"""Errors exposed by the client without sensitive request diagnostics."""


class ApiError(Exception):
    exit_code = 4


class ConnectionFailure(ApiError):
    pass


class RequestTimeout(ApiError):
    exit_code = 5


class HttpFailure(ApiError):
    exit_code = 6

    def __init__(self, status: int, retry_after: str | None = None):
        self.status = status
        self.retry_after = retry_after
        super().__init__(f"HTTP request failed with status {status}.")


class NotFound(HttpFailure):
    pass


class AuthenticationFailure(HttpFailure):
    pass


class RateLimited(HttpFailure):
    pass


class RetryExhausted(ApiError):
    exit_code = 7


class DownloadFailure(ApiError):
    exit_code = 8


class DownloadTooLarge(DownloadFailure):
    pass


class IntegrityFailure(DownloadFailure):
    exit_code = 9


class ResponseValidationError(ApiError):
    exit_code = 10


class IncompleteDownload(DownloadFailure):
    """A response closed before all declared bytes arrived."""
