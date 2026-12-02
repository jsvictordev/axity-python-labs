"""Authenticated order and item operations."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response

from ...inventory.fetch import AsyncInventoryFetcher
from ...inventory.models import InventoryCheckResult
from ...inventory.service import InventoryService
from ...models import OrderStatus
from ...schemas.contracts import (
    ErrorResponse,
    OrderCancelRequest,
    OrderCreate,
    OrderItemCreate,
    OrderItemUpdate,
    OrderListResponse,
    OrderResponse,
    OrderSummaryResponse,
    OrderUpdate,
)
from ..dependencies import ActiveUser, Orders

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("", status_code=201)
def create_order(
    data: OrderCreate,
    user: ActiveUser,
    orders: Orders,
    request: Request,
    response: Response,
) -> OrderResponse:
    order = orders.create(user.id, data.item_inputs(), currency=data.currency)
    response.headers["Location"] = str(
        request.url_for("get_order", order_id=order.id).path
    )
    return OrderResponse.model_validate(order)


@router.get("")
def list_orders(
    user: ActiveUser,
    orders: Orders,
    status: OrderStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
) -> OrderListResponse:
    rows = orders.list(user_id=user.id, status=status, limit=limit, offset=offset)
    return OrderListResponse(
        items=[OrderSummaryResponse.model_validate(order) for order in rows],
        limit=limit,
        offset=offset,
    )


@router.get("/{order_id}")
def get_order(order_id: UUID, user: ActiveUser, orders: Orders) -> OrderResponse:
    return OrderResponse.model_validate(orders.get(order_id, owner_id=user.id))


@router.put("/{order_id}")
def replace_order(
    order_id: UUID, data: OrderUpdate, user: ActiveUser, orders: Orders
) -> OrderResponse:
    return OrderResponse.model_validate(
        orders.replace(
            order_id, data.item_inputs(), currency=data.currency, owner_id=user.id
        )
    )


@router.delete("/{order_id}", status_code=204)
def delete_order(order_id: UUID, user: ActiveUser, orders: Orders) -> Response:
    orders.delete(order_id, owner_id=user.id)
    return Response(status_code=204)


@router.post("/{order_id}/items", status_code=201)
def add_item(
    order_id: UUID, data: OrderItemCreate, user: ActiveUser, orders: Orders
) -> OrderResponse:
    return OrderResponse.model_validate(
        orders.add_item(order_id, data.as_input(), owner_id=user.id)
    )


@router.patch("/{order_id}/items/{item_id}")
def patch_item(
    order_id: UUID,
    item_id: UUID,
    data: OrderItemUpdate,
    user: ActiveUser,
    orders: Orders,
) -> OrderResponse:
    return OrderResponse.model_validate(
        orders.patch_item(
            order_id,
            item_id,
            product_id=data.product_id,
            product_name=data.product_name,
            quantity=data.quantity,
            unit_price=data.unit_price,
            owner_id=user.id,
        )
    )


@router.delete("/{order_id}/items/{item_id}", status_code=204)
def delete_item(
    order_id: UUID, item_id: UUID, user: ActiveUser, orders: Orders
) -> Response:
    orders.remove_item(order_id, item_id, owner_id=user.id)
    return Response(status_code=204)


@router.post(
    "/{order_id}/cancel",
    operation_id="cancel_order",
    summary="Cancel an owned order",
    description=(
        "Cancel an owned pending or confirmed order and preserve its items. "
        "Repeating the same trimmed reason returns the original cancellation. "
        "A different reason or an ineligible state returns 409."
    ),
)
def cancel_order(
    order_id: UUID, data: OrderCancelRequest, user: ActiveUser, orders: Orders
) -> OrderResponse:
    return OrderResponse.model_validate(
        orders.cancel_order(order_id, user.id, data.reason)
    )


@router.get(
    "/{order_id}/inventory",
    operation_id="check_order_inventory",
    summary="Verify inventory for an owned order",
    description=(
        "Read stock without reserving it. HTTP 200 may include unverified items. "
        "A total failure returns 503, or 504 if the batch deadline was exceeded."
    ),
    responses={
        503: {
            "model": ErrorResponse,
            "description": "Provider or database unavailable",
        },
        504: {
            "model": ErrorResponse,
            "description": "Deadline exceeded without useful results",
        },
    },
)
async def check_inventory(
    order_id: UUID, user: ActiveUser, orders: Orders, request: Request
) -> InventoryCheckResult:
    fetcher = cast(AsyncInventoryFetcher, request.app.state.inventory_fetcher)
    return await InventoryService(orders, fetcher).check_order_inventory(
        order_id, user.id, request_id=request.state.request_id
    )
