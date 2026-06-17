from contextlib import contextmanager
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.domain.delivery import (
    CreateDeliveryInput,
    Delivery,
    DeliveryStatus,
    ERR_NOT_FOUND,
    Priority,
    UpdateDeliveryInput,
)
from app.main import create_app
from app.service.delivery import DeliveryService, InMemoryOperatorChecker


class HandlerMockRepo:
    def __init__(self) -> None:
        self.delivery: Delivery | None = None

    def create(self, input: CreateDeliveryInput) -> Delivery:
        self.delivery = Delivery(
            id="created-1",
            customer_id=input.customer_id,
            pickup_address=input.pickup_address,
            dropoff_address=input.dropoff_address,
            status=DeliveryStatus.PENDING,
            priority=input.priority,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        return self.delivery

    def get_by_id(self, delivery_id: str) -> Delivery:
        if self.delivery is None or self.delivery.id != delivery_id:
            raise ERR_NOT_FOUND
        return self.delivery

    def list(self, filter):
        if self.delivery is None:
            return []
        return [self.delivery]

    def update(self, delivery_id: str, input: UpdateDeliveryInput) -> Delivery:
        return self.get_by_id(delivery_id)

    def assign_operator(self, delivery_id: str, operator_id: str) -> Delivery:
        return self.get_by_id(delivery_id)

    def delete(self, delivery_id: str) -> None:
        raise ERR_NOT_FOUND


class FakePool:
    @contextmanager
    def connection(self):
        yield self

    def execute(self, *_args, **_kwargs):
        return None

    def close(self) -> None:
        return None


def _test_client() -> TestClient:
    repo = HandlerMockRepo()
    svc = DeliveryService(repo, InMemoryOperatorChecker())
    app = create_app(delivery_service=svc, pool=FakePool())
    return TestClient(app)


def test_delivery_handler_create():
    client = _test_client()
    response = client.post(
        "/api/v1/deliveries",
        json={
            "customer_id": "cust-1",
            "pickup_address": "Hub",
            "dropoff_address": "Customer",
            "priority": "standard",
        },
    )
    assert response.status_code == 201


def test_delivery_handler_get_not_found():
    client = _test_client()
    response = client.get("/api/v1/deliveries/missing")
    assert response.status_code == 404
