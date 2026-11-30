"""Shared retry classification, monotonic budget and delay calculation."""

import math
import random
import re
import ssl
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from time import monotonic
from typing import Literal, Protocol

import httpx

from .config import RetryConfig
from .errors import (
    ApiError,
    AuthenticationFailure,
    ConnectionFailure,
    HttpFailure,
    IncompleteDownload,
    NotFound,
    RateLimited,
    RequestTimeout,
    RetryExhausted,
)

type HttpMethod = Literal["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
type AttemptError = httpx.RequestError | HttpFailure | IncompleteDownload


class SleepFunction(Protocol):
    def __call__(self, seconds: float, /) -> None: ...


def check_status(response: httpx.Response) -> None:
    """Translate non-success statuses without storing response bodies."""
    status = response.status_code
    if not 200 <= status < 300:
        error_type = {
            401: AuthenticationFailure,
            403: AuthenticationFailure,
            404: NotFound,
            429: RateLimited,
        }.get(status, HttpFailure)
        raise error_type(status, response.headers.get("retry-after"))


def retry_after(value: str | None, now: datetime) -> float | None:
    """Parse a bounded header value as seconds or an HTTP date."""
    if not value:
        return None
    value = value.strip()
    if re.fullmatch(r"[0-9]+", value):
        return float(value)
    try:
        target = parsedate_to_datetime(value)
        if target.tzinfo is None:
            target = target.replace(tzinfo=UTC)
        return max(0.0, (target - now).total_seconds())
    except (ValueError, TypeError, OverflowError):
        return None


def _certificate_failure(error: BaseException) -> bool:
    current: BaseException | None = error
    visited: set[int] = set()
    while current is not None and id(current) not in visited:
        if isinstance(current, ssl.SSLError) or "CERTIFICATE_VERIFY_FAILED" in str(
            current
        ):
            return True
        visited.add(id(current))
        current = current.__cause__ or current.__context__
    return False


def _retryable(error: AttemptError, policy: RetryConfig) -> bool:
    if isinstance(error, HttpFailure):
        return error.status in policy.retryable_status_codes
    return isinstance(
        error,
        (
            httpx.ConnectError,
            httpx.ConnectTimeout,
            httpx.ReadError,
            httpx.ReadTimeout,
            httpx.RemoteProtocolError,
            IncompleteDownload,
        ),
    ) and not _certificate_failure(error)


def map_transport(error: httpx.RequestError) -> ApiError:
    if isinstance(error, httpx.TimeoutException):
        return RequestTimeout("HTTP operation timed out.")
    return ConnectionFailure("HTTP transport failed.")


@dataclass
class RetryState:
    policy: RetryConfig
    clock: Callable[[], float] = monotonic
    wall_clock: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    random_value: Callable[[], float] = random.random
    started: float = field(init=False)
    backoff: float = field(init=False)

    def __post_init__(self) -> None:
        self.started = self.clock()
        self.backoff = self.policy.initial_delay

    def remaining(self) -> float:
        return self.policy.max_elapsed_seconds - (self.clock() - self.started)

    def delay(
        self, method: HttpMethod, attempt: int, error: AttemptError
    ) -> float | None:
        if (
            not self.policy.enabled
            or method not in ("GET", "HEAD")
            or not _retryable(error, self.policy)
        ):
            return None
        if attempt >= self.policy.max_attempts:
            raise RetryExhausted("Retry attempts exhausted.") from error
        delay = self.backoff * (self.random_value() if self.policy.jitter else 1.0)
        self.backoff = min(
            self.policy.max_delay, self.backoff * self.policy.backoff_factor
        )
        if self.policy.respect_retry_after and isinstance(error, HttpFailure):
            requested = retry_after(error.retry_after, self.wall_clock())
            if requested is not None:
                delay = max(delay, requested)
        if not math.isfinite(delay) or delay >= self.remaining():
            raise RetryExhausted(
                "Retry would exceed the remaining time budget."
            ) from error
        return delay
