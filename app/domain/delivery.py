from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


class DeliveryStatus:
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"

    _VALID = {PENDING, ASSIGNED, IN_TRANSIT, DELIVERED, CANCELLED}

    @classmethod
    def is_valid(cls, value: str) -> bool:
        return value in cls._VALID


class Priority:
    STANDARD = "standard"
    EXPRESS = "express"
    CRITICAL = "critical"

    _VALID = {STANDARD, EXPRESS, CRITICAL}

    @classmethod
    def is_valid(cls, value: str) -> bool:
        return value in cls._VALID


TRANSITIONS: dict[str, list[str]] = {
    DeliveryStatus.PENDING: [DeliveryStatus.ASSIGNED, DeliveryStatus.CANCELLED],
    DeliveryStatus.ASSIGNED: [DeliveryStatus.IN_TRANSIT, DeliveryStatus.CANCELLED],
    DeliveryStatus.IN_TRANSIT: [DeliveryStatus.DELIVERED, DeliveryStatus.CANCELLED],
    DeliveryStatus.DELIVERED: [],
    DeliveryStatus.CANCELLED: [],
}


class DomainError(Exception):
    """Base class for domain-level errors."""


class NotFoundError(DomainError):
    pass


class InvalidTransitionError(DomainError):
    pass


class AlreadyCancelledError(DomainError):
    pass


class AlreadyDeliveredError(DomainError):
    pass


class InvalidInputError(DomainError):
    pass


class ConflictError(DomainError):
    pass


class OperatorUnavailableError(DomainError):
    pass


ERR_NOT_FOUND = NotFoundError("delivery not found")
ERR_INVALID_TRANSITION = InvalidTransitionError("invalid status transition")
ERR_ALREADY_CANCELLED = AlreadyCancelledError("delivery is already cancelled")
ERR_ALREADY_DELIVERED = AlreadyDeliveredError("delivery is already delivered")
ERR_INVALID_INPUT = InvalidInputError("invalid input")
ERR_CONFLICT = ConflictError("resource conflict")
ERR_OPERATOR_UNAVAILABLE = OperatorUnavailableError("operator is not available")


@dataclass
class Delivery:
    """Represents a drone delivery request in the system."""

    id: str
    customer_id: str
    pickup_address: str
    dropoff_address: str
    status: str
    priority: str
    created_at: datetime
    updated_at: datetime
    operator_id: Optional[str] = None
    notes: str = ""

    def can_transition_to(self, next_status: str) -> bool:
        if self.status == next_status:
            return True

        allowed = TRANSITIONS.get(self.status)
        if allowed is None:
            return False

        return next_status in allowed


@dataclass
class CreateDeliveryInput:
    customer_id: str
    pickup_address: str
    dropoff_address: str
    priority: str = Priority.STANDARD
    notes: str = ""


@dataclass
class UpdateDeliveryInput:
    pickup_address: Optional[str] = None
    dropoff_address: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class AssignOperatorInput:
    operator_id: str


@dataclass
class ListDeliveriesFilter:
    status: Optional[str] = None
    customer_id: Optional[str] = None
    priority: Optional[str] = None
    limit: int = 0
    offset: int = 0
