"""Map transport and domain errors to a stable HTTP envelope."""

from collections.abc import Mapping

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from ..exceptions import (
    AuthenticationError,
    DuplicateUserError,
    InactiveUserError,
    InvalidOrderStateError,
    NotFoundError,
    OrderManagementError,
    PersistenceError,
    UserHasOrdersError,
    ValidationError,
)
from ..inventory.models import (
    InventoryDeadlineError,
    InventoryLimitError,
    InventoryUnavailableError,
)
from ..schemas.contracts import ErrorResponse

DOMAIN_ERRORS: dict[type[OrderManagementError], tuple[int, str]] = {
    InventoryLimitError: (422, "invalid_inventory_batch"),
    InventoryDeadlineError: (504, "inventory_deadline"),
    InventoryUnavailableError: (503, "inventory_unavailable"),
    AuthenticationError: (401, "unauthorized"),
    InactiveUserError: (403, "forbidden"),
    NotFoundError: (404, "not_found"),
    DuplicateUserError: (409, "duplicate_email"),
    InvalidOrderStateError: (409, "invalid_order_state"),
    UserHasOrdersError: (409, "user_has_orders"),
    ValidationError: (400, "business_validation"),
    PersistenceError: (503, "database_unavailable"),
}


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    *,
    headers: Mapping[str, str] | None = None,
    details: list[dict[str, str]] | None = None,
) -> JSONResponse:
    payload = ErrorResponse(
        code=code, message=message, request_id=request.state.request_id, details=details
    )
    return JSONResponse(
        payload.model_dump(exclude_none=True), status_code=status, headers=headers
    )


async def domain_error(request: Request, error: OrderManagementError) -> JSONResponse:
    for error_type, (status, code) in DOMAIN_ERRORS.items():
        if isinstance(error, error_type):
            headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
            return error_response(request, status, code, str(error), headers=headers)
    return error_response(request, 500, "internal_error", "Internal server error.")


async def invalid_request(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    # Pydantic errors can include raw request data and arbitrary unknown field names.
    details = []
    for issue in error.errors():
        kind = issue["type"]
        location = issue["loc"][:1] if kind == "extra_forbidden" else issue["loc"]
        details.append({"location": ".".join(map(str, location)), "type": kind})
    return error_response(
        request, 422, "validation_error", "Request validation failed.", details=details
    )


async def http_error(request: Request, error: HTTPException) -> JSONResponse:
    return error_response(
        request,
        error.status_code,
        "http_error",
        str(error.detail),
        headers=error.headers,
    )
