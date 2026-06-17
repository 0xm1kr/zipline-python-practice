from __future__ import annotations

from typing import Protocol

from app.domain.delivery import (
    CreateDeliveryInput,
    Delivery,
    ListDeliveriesFilter,
    UpdateDeliveryInput,
)


class DeliveryRepository(Protocol):
    def create(self, input: CreateDeliveryInput) -> Delivery: ...

    def get_by_id(self, delivery_id: str) -> Delivery: ...

    def list(self, filter: ListDeliveriesFilter) -> list[Delivery]: ...

    def update(self, delivery_id: str, input: UpdateDeliveryInput) -> Delivery: ...

    def assign_operator(self, delivery_id: str, operator_id: str) -> Delivery: ...

    def delete(self, delivery_id: str) -> None: ...
