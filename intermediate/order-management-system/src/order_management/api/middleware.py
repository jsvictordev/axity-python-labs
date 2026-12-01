"""Correlate requests and log timing without headers, bodies or query strings."""

import logging
from time import perf_counter
from uuid import UUID, uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .exception_handlers import error_response

logger = logging.getLogger("order_management.http")


def request_id(headers: Headers) -> str:
    incoming = headers.get("x-request-id")
    if incoming and len(incoming) == 36:
        try:
            return str(UUID(incoming))
        except ValueError:
            pass
    return str(uuid4())


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        identifier = request_id(Headers(scope=scope))
        scope.setdefault("state", {})["request_id"] = identifier
        started_at = perf_counter()
        status = 500

        async def send_response(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = identifier
            await send(message)

        try:
            await self.app(scope, receive, send_response)
        finally:
            logger.info(
                "method=%s status=%s duration_ms=%.2f request_id=%s",
                scope["method"],
                status,
                (perf_counter() - started_at) * 1000,
                identifier,
            )


class UnexpectedErrorMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = False

        async def track_response(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, track_response)
        except Exception as error:
            request = Request(scope)
            logger.error(
                "Unhandled %s request_id=%s",
                type(error).__name__,
                request.state.request_id,
            )
            if started:
                raise
            response = error_response(
                request, 500, "internal_error", "Internal server error."
            )
            await response(scope, receive, send)
