"""Pooled synchronous and asynchronous HTTPX clients."""

import asyncio
import logging
from collections import Counter
from collections.abc import Awaitable, Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from random import random
from time import monotonic, sleep
from typing import Self
from urllib.parse import unquote, urlsplit
from uuid import uuid4

import httpx

from .config import ConfigurationError, Settings
from .errors import (
    ApiError,
    HttpFailure,
    IncompleteDownload,
    RequestTimeout,
    ResponseValidationError,
    RetryExhausted,
)
from .resilience import (
    AttemptError,
    HttpMethod,
    RetryState,
    SleepFunction,
    check_status,
    map_transport,
)

LOGGER = logging.getLogger("http_client")
type Query = Mapping[str, str | int]


def endpoint(base: str, path: str) -> str:
    """Resolve only slash-prefixed endpoints at the configured origin."""
    decoded = unquote(path)
    if (
        not path.startswith("/")
        or decoded.startswith("//")
        or any(c in decoded for c in ("\\", "#", "?"))
        or any(ord(c) < 32 or ord(c) == 127 for c in decoded)
        or any(part in {".", ".."} for part in decoded.split("/"))
        or urlsplit(path).netloc
    ):
        raise ConfigurationError("Expected a safe relative API endpoint.")
    return base + path


def phases(settings: Settings, remaining: float) -> httpx.Timeout:
    t = settings.http.timeout
    return httpx.Timeout(
        connect=min(t.connect, remaining),
        read=min(t.read, remaining),
        write=min(t.write, remaining),
        pool=min(t.pool, remaining),
    )


def _limits(settings: Settings) -> httpx.Limits:
    return httpx.Limits(**settings.http.limits.model_dump())


def json_body(response: httpx.Response) -> object:
    if response.status_code == 204:
        return None
    content_type = (
        response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    if content_type != "application/json" and not content_type.endswith("+json"):
        raise ResponseValidationError("Expected a JSON content type.")
    try:
        payload: object = response.json()
        return payload
    except (ValueError, UnicodeError) as error:
        raise ResponseValidationError("Response body is not valid JSON.") from error


class _ClientPolicy:
    def __init__(
        self,
        settings: Settings,
        clock: Callable[[], float],
        random_value: Callable[[], float],
        wall_clock: Callable[[], datetime],
    ):
        self.settings = settings
        self.clock = clock
        self.random_value = random_value
        self.wall_clock = wall_clock
        self.execution_id = str(uuid4())
        self.metrics: Counter[str] = Counter()
        self.duration_seconds = 0.0

    def observe(self, response: httpx.Response) -> None:
        self.metrics[f"protocol_{response.http_version}"] += 1
        if not response.is_success:
            self.metrics["http_errors"] += 1

    @contextmanager
    def _operation(self, method: HttpMethod) -> Iterator[RetryState]:
        state = self._state()
        self.metrics["logical_requests"] += 1
        extra = {"execution_id": self.execution_id, "method": method}
        LOGGER.debug(
            "HTTP operation started", extra={**extra, "event": "request_started"}
        )
        try:
            yield state
        except (ApiError, httpx.RequestError) as error:
            LOGGER.error(
                "HTTP operation failed",
                extra={
                    **extra,
                    "event": "request_failed",
                    "error": type(error).__name__,
                },
            )
            raise
        else:
            self.metrics["completed_requests"] += 1
        finally:
            self.duration_seconds += self.clock() - state.started

    def _report_metrics(self) -> None:
        LOGGER.info(
            "HTTP client summary",
            extra={
                "event": "client_summary",
                "execution_id": self.execution_id,
                "metrics": dict(self.metrics),
                "duration_seconds": self.duration_seconds,
            },
        )

    def _state(self) -> RetryState:
        return RetryState(
            self.settings.retry, self.clock, self.wall_clock, self.random_value
        )

    def url(self, path: str) -> str:
        return endpoint(self.settings.http.base_url, path)

    def _retry(
        self, state: RetryState, method: HttpMethod, attempt: int, error: AttemptError
    ) -> float:
        if isinstance(error, httpx.RequestError):
            self.metrics["transport_errors"] += 1
            if isinstance(error, httpx.TimeoutException):
                self.metrics["timeouts"] += 1
        delay = state.delay(method, attempt, error)
        if delay is None:
            if isinstance(error, httpx.RequestError):
                raise map_transport(error) from error
            raise error
        self.metrics["retries"] += 1
        LOGGER.warning(
            "Retry scheduled",
            extra={
                "event": "retry",
                "execution_id": self.execution_id,
                "attempt": attempt,
                "delay_seconds": delay,
                "error": type(error).__name__,
                "method": method,
                "status": error.status if isinstance(error, HttpFailure) else None,
            },
        )
        return delay

    def _attempt(self, state: RetryState, attempt: int) -> httpx.Timeout:
        remaining = state.remaining()
        if remaining <= 0:
            raise RetryExhausted("Time budget expired before next attempt.")
        self.metrics["attempts"] += 1
        LOGGER.debug(
            "HTTP attempt",
            extra={
                "event": "attempt",
                "execution_id": self.execution_id,
                "attempt": attempt,
            },
        )
        return phases(self.settings, remaining)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ResilientHttpClient(_ClientPolicy):
    """Own one HTTPX client and retry full operations only in this layer."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
        wait: SleepFunction = sleep,
        clock: Callable[[], float] = monotonic,
        random_value: Callable[[], float] = random,
        wall_clock: Callable[[], datetime] = _utc_now,
    ):
        super().__init__(settings, clock, random_value, wall_clock)
        self.wait = wait
        self.http = httpx.Client(
            transport=transport,
            verify=settings.http.verify_tls,
            http2=settings.http.http2,
            limits=_limits(settings),
            follow_redirects=False,
            trust_env=False,
            headers={
                "User-Agent": "axity-http-client/0.1",
                "X-Correlation-ID": self.execution_id,
            },
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        self.http.close()
        self._report_metrics()

    def execute[T](
        self, method: HttpMethod, operation: Callable[[int, httpx.Timeout], T]
    ) -> T:
        with self._operation(method) as state:
            attempt = 1
            while True:
                timeout = self._attempt(state, attempt)
                try:
                    return operation(attempt, timeout)
                except (httpx.RequestError, HttpFailure, IncompleteDownload) as error:
                    self.wait(self._retry(state, method, attempt, error))
                attempt += 1

    def request(
        self,
        method: HttpMethod,
        path: str,
        *,
        params: Query | None = None,
        headers: Mapping[str, str] | None = None,
        json_data: object = None,
    ) -> httpx.Response:
        url = self.url(path)

        def operation(attempt: int, timeout: httpx.Timeout) -> httpx.Response:
            with self.http.stream(
                method,
                url,
                params=params,
                timeout=timeout,
                headers=headers,
                json=json_data,
            ) as response:
                self.observe(response)
                check_status(response)
                response.read()
                return response

        return self.execute(method, operation)

    def get_json(self, path: str, *, params: Query | None = None) -> object:
        return json_body(self.request("GET", path, params=params))


class AsyncResilientHttpClient(_ClientPolicy):
    """Use the shared retry policy with asynchronous waits and a hard deadline."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        wait: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = monotonic,
        random_value: Callable[[], float] = random,
        wall_clock: Callable[[], datetime] = _utc_now,
    ):
        super().__init__(settings, clock, random_value, wall_clock)
        self.wait = wait
        self.http = httpx.AsyncClient(
            transport=transport,
            verify=settings.http.verify_tls,
            http2=settings.http.http2,
            limits=_limits(settings),
            follow_redirects=False,
            trust_env=False,
            headers={
                "User-Agent": "axity-http-client/0.1",
                "X-Correlation-ID": self.execution_id,
            },
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self.http.aclose()
        self._report_metrics()

    async def execute[T](
        self,
        method: HttpMethod,
        operation: Callable[[int, httpx.Timeout], Awaitable[T]],
    ) -> T:
        with self._operation(method) as state:
            attempt = 1
            deadline = asyncio.timeout(self.settings.retry.max_elapsed_seconds)
            try:
                async with deadline:
                    while True:
                        timeout = self._attempt(state, attempt)
                        try:
                            return await operation(attempt, timeout)
                        except (
                            httpx.RequestError,
                            HttpFailure,
                            IncompleteDownload,
                        ) as error:
                            await self.wait(self._retry(state, method, attempt, error))
                        attempt += 1
            except TimeoutError as error:
                if deadline.expired():
                    raise RequestTimeout("Asynchronous deadline expired.") from error
                raise

    async def get_json(self, path: str, *, params: Query | None = None) -> object:
        url = self.url(path)

        async def operation(attempt: int, timeout: httpx.Timeout) -> httpx.Response:
            async with self.http.stream(
                "GET", url, params=params, timeout=timeout
            ) as response:
                self.observe(response)
                check_status(response)
                await response.aread()
                return response

        return json_body(await self.execute("GET", operation))
