"""Create the independent FastAPI application and expose the ASGI entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from secrets import token_urlsafe

import httpx
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from ..api_settings import APISettings
from ..database import make_engine, sessions
from ..exceptions import OrderManagementError
from ..inventory.clients import open_async_inventory_client
from ..inventory.fetch import AsyncInventoryFetcher
from ..schemas.contracts import ErrorResponse
from ..security.passwords import hash_password
from .dependencies import bearer
from .exception_handlers import domain_error, http_error, invalid_request
from .health import router as health_router
from .middleware import RequestContextMiddleware, UnexpectedErrorMiddleware
from .v1.router import router as v1_router


def create_app(
    settings: APISettings | None = None,
    *,
    inventory_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    settings = APISettings() if settings is None else settings

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        settings.signing_key()
        application.state.dummy_hash = await run_in_threadpool(
            hash_password, token_urlsafe(32)
        )
        engine = make_engine(settings.database)
        application.state.session_factory = sessions(engine)
        try:
            async with open_async_inventory_client(
                settings.inventory, inventory_transport
            ) as client:
                application.state.inventory_fetcher = AsyncInventoryFetcher(client)
                yield
        finally:
            await run_in_threadpool(engine.dispose)

    swagger_path = "/docs" if settings.swagger_enabled else None
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Order Management System · v1 HTTP contract",
        debug=settings.app_debug,
        docs_url=swagger_path,
        swagger_ui_oauth2_redirect_url=(
            "/docs/oauth2-redirect" if swagger_path else None
        ),
        redoc_url="/redoc" if settings.redoc_enabled else None,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.include_router(
        health_router,
        responses={
            503: {"model": ErrorResponse, "description": "Database unavailable"}
        },
    )
    app.include_router(
        v1_router,
        prefix=settings.api_v1_prefix,
        responses={
            400: {"model": ErrorResponse, "description": "Business validation"},
            401: {"model": ErrorResponse, "description": "Authentication required"},
            403: {"model": ErrorResponse, "description": "Forbidden"},
            404: {"model": ErrorResponse, "description": "Resource not visible"},
            409: {"model": ErrorResponse, "description": "Conflict"},
            422: {"model": ErrorResponse, "description": "Invalid request"},
            500: {"model": ErrorResponse, "description": "Internal error"},
            503: {"model": ErrorResponse, "description": "Database unavailable"},
        },
    )
    default_openapi = app.openapi

    def openapi() -> dict[str, object]:
        schema = default_openapi()
        password_flow = schema["components"]["securitySchemes"][bearer.scheme_name][
            "flows"
        ]["password"]
        password_flow["tokenUrl"] = f"{settings.api_v1_prefix.lstrip('/')}/auth/login"
        return schema

    app.openapi = openapi  # type: ignore[method-assign]
    app.add_exception_handler(OrderManagementError, domain_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, invalid_request)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, http_error)  # type: ignore[arg-type]
    app.add_middleware(UnexpectedErrorMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Location"],
    )
    app.add_middleware(RequestContextMiddleware)
    return app


app = create_app()
