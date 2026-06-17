from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel, ConfigDict

from app.apperrors.errors import AppError, Code, new
from app.domain.delivery import (
    AssignOperatorInput,
    CreateDeliveryInput,
    DeliveryStatus,
    ListDeliveriesFilter,
    Priority,
    UpdateDeliveryInput,
)
from app.service.delivery import DeliveryService


class DeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    customer_id: str
    pickup_address: str
    dropoff_address: str
    status: str
    priority: str
    operator_id: Optional[str] = None
    notes: str = ""
    created_at: datetime
    updated_at: datetime


class CreateDeliveryRequest(BaseModel):
    customer_id: str
    pickup_address: str
    dropoff_address: str
    priority: str = Priority.STANDARD
    notes: str = ""


class UpdateDeliveryRequest(BaseModel):
    pickup_address: Optional[str] = None
    dropoff_address: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class AssignOperatorRequest(BaseModel):
    operator_id: str


class ErrorBody(BaseModel):
    code: Code
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


def _status_from_code(code: Code) -> int:
    mapping = {
        Code.NOT_FOUND: status.HTTP_404_NOT_FOUND,
        Code.INVALID_INPUT: status.HTTP_400_BAD_REQUEST,
        Code.CONFLICT: status.HTTP_409_CONFLICT,
        Code.UNAVAILABLE: status.HTTP_409_CONFLICT,
    }
    return mapping.get(code, status.HTTP_500_INTERNAL_SERVER_ERROR)


def _delivery_to_response(delivery) -> DeliveryResponse:
    return DeliveryResponse.model_validate(delivery)


def create_delivery_router(service: DeliveryService) -> APIRouter:
    router = APIRouter(prefix="/deliveries", tags=["deliveries"])

    @router.post("", status_code=status.HTTP_201_CREATED)
    def create_delivery(body: CreateDeliveryRequest) -> DeliveryResponse:
        delivery = service.create(
            CreateDeliveryInput(
                customer_id=body.customer_id,
                pickup_address=body.pickup_address,
                dropoff_address=body.dropoff_address,
                priority=body.priority,
                notes=body.notes,
            )
        )
        return _delivery_to_response(delivery)

    @router.get("")
    def list_deliveries(
        status_filter: Optional[str] = Query(None, alias="status"),
        customer_id: Optional[str] = None,
        priority: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> dict[str, Any]:
        filter = ListDeliveriesFilter(
            status=status_filter,
            customer_id=customer_id,
            priority=priority,
            limit=limit or 0,
            offset=offset or 0,
        )
        deliveries = service.list(filter)
        return {
            "data": [_delivery_to_response(d) for d in deliveries],
            "pagination": {
                "limit": filter.limit,
                "offset": filter.offset,
                "count": len(deliveries),
            },
        }

    @router.get("/{delivery_id}")
    def get_delivery(delivery_id: str) -> DeliveryResponse:
        return _delivery_to_response(service.get_by_id(delivery_id))

    @router.patch("/{delivery_id}")
    def update_delivery(
        delivery_id: str, body: UpdateDeliveryRequest
    ) -> DeliveryResponse:
        delivery = service.update(
            delivery_id,
            UpdateDeliveryInput(
                pickup_address=body.pickup_address,
                dropoff_address=body.dropoff_address,
                priority=body.priority,
                status=body.status,
                notes=body.notes,
            ),
        )
        return _delivery_to_response(delivery)

    @router.delete("/{delivery_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_delivery(delivery_id: str) -> Response:
        service.delete(delivery_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.post("/{delivery_id}/assign")
    def assign_operator(
        delivery_id: str, body: AssignOperatorRequest
    ) -> DeliveryResponse:
        delivery = service.assign_operator(
            delivery_id, AssignOperatorInput(operator_id=body.operator_id)
        )
        return _delivery_to_response(delivery)

    @router.post("/{delivery_id}/cancel")
    def cancel_delivery(delivery_id: str) -> DeliveryResponse:
        return _delivery_to_response(service.cancel(delivery_id))

    return router


def register_exception_handlers(app) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(_request, exc: AppError):
        from fastapi.responses import JSONResponse

        return JSONResponse(
            status_code=_status_from_code(exc.code),
            content=ErrorResponse(
                error=ErrorBody(code=exc.code, message=exc.message)
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    def handle_unexpected_error(_request, exc: Exception):
        from fastapi.responses import JSONResponse

        app_err = new(Code.INTERNAL_ERROR, "unexpected error", exc)
        return JSONResponse(
            status_code=_status_from_code(app_err.code),
            content=ErrorResponse(
                error=ErrorBody(code=app_err.code, message=app_err.message)
            ).model_dump(),
        )
