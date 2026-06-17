from datetime import datetime, timezone

import pytest

from app.apperrors.errors import AppError, Code
from app.domain.delivery import (
    AssignOperatorInput,
    CreateDeliveryInput,
    Delivery,
    DeliveryStatus,
    ERR_NOT_FOUND,
    Priority,
    UpdateDeliveryInput,
)
from app.service.delivery import DeliveryService, InMemoryOperatorChecker


class MockDeliveryRepository:
    def __init__(self) -> None:
        now = datetime.now(timezone.utc)
        self.deliveries = {
            "delivery-1": Delivery(
                id="delivery-1",
                customer_id="cust-1",
                pickup_address="Hub A",
                dropoff_address="Main St",
                status=DeliveryStatus.PENDING,
                priority=Priority.STANDARD,
                created_at=now,
                updated_at=now,
            ),
            "delivery-2": Delivery(
                id="delivery-2",
                customer_id="cust-2",
                pickup_address="Hub B",
                dropoff_address="Oak Ave",
                status=DeliveryStatus.DELIVERED,
                priority=Priority.EXPRESS,
                created_at=now,
                updated_at=now,
            ),
        }

    def create(self, input: CreateDeliveryInput) -> Delivery:
        now = datetime.now(timezone.utc)
        delivery = Delivery(
            id="new-delivery",
            customer_id=input.customer_id,
            pickup_address=input.pickup_address,
            dropoff_address=input.dropoff_address,
            status=DeliveryStatus.PENDING,
            priority=input.priority,
            notes=input.notes,
            created_at=now,
            updated_at=now,
        )
        self.deliveries[delivery.id] = delivery
        return delivery

    def get_by_id(self, delivery_id: str) -> Delivery:
        delivery = self.deliveries.get(delivery_id)
        if delivery is None:
            raise ERR_NOT_FOUND
        return delivery

    def list(self, filter):
        return list(self.deliveries.values())

    def update(self, delivery_id: str, input: UpdateDeliveryInput) -> Delivery:
        delivery = self.get_by_id(delivery_id)
        if input.status is not None:
            delivery.status = input.status
        if input.priority is not None:
            delivery.priority = input.priority
        delivery.updated_at = datetime.now(timezone.utc)
        return delivery

    def assign_operator(self, delivery_id: str, operator_id: str) -> Delivery:
        delivery = self.get_by_id(delivery_id)
        delivery.operator_id = operator_id
        delivery.status = DeliveryStatus.ASSIGNED
        return delivery

    def delete(self, delivery_id: str) -> None:
        if delivery_id not in self.deliveries:
            raise ERR_NOT_FOUND
        del self.deliveries[delivery_id]


def test_delivery_service_create_validation():
    svc = DeliveryService(MockDeliveryRepository(), InMemoryOperatorChecker())

    with pytest.raises(AppError) as exc_info:
        svc.create(CreateDeliveryInput(customer_id="", pickup_address="", dropoff_address=""))

    assert exc_info.value.code == Code.INVALID_INPUT


def test_delivery_service_update_invalid_transition():
    svc = DeliveryService(MockDeliveryRepository(), InMemoryOperatorChecker())

    with pytest.raises(AppError) as exc_info:
        svc.update(
            "delivery-1",
            UpdateDeliveryInput(status=DeliveryStatus.DELIVERED),
        )

    assert exc_info.value.code == Code.CONFLICT


def test_delivery_service_assign_unavailable_operator():
    svc = DeliveryService(MockDeliveryRepository(), InMemoryOperatorChecker())

    with pytest.raises(AppError) as exc_info:
        svc.assign_operator(
            "delivery-1",
            AssignOperatorInput(operator_id="op-003"),
        )

    assert exc_info.value.code == Code.UNAVAILABLE


def test_delivery_service_delete_only_pending():
    svc = DeliveryService(MockDeliveryRepository(), InMemoryOperatorChecker())

    with pytest.raises(AppError):
        svc.delete("delivery-2")

    svc.delete("delivery-1")
