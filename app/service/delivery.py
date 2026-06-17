from __future__ import annotations

from typing import Protocol

from app.domain.delivery import AssignOperatorInput, CreateDeliveryInput, Delivery, ListDeliveriesFilter, UpdateDeliveryInput


class OperatorChecker(Protocol):
    def is_available(self, operator_id: str) -> bool: ...


class InMemoryOperatorChecker:
    """Intentionally naive operator availability checker for interview discussion."""

    def __init__(self) -> None:
        self._available = {
            "op-001": True,
            "op-002": True,
            "op-003": False,
        }

    def is_available(self, operator_id: str) -> bool:
        return self._available.get(operator_id, False)


DEFAULT_LIST_LIMIT = 50
MAX_LIST_LIMIT = 200


class DeliveryService:
    def __init__(self, repo, operators: OperatorChecker) -> None:
        self._repo = repo
        self._operators = operators

    def create(self, input: CreateDeliveryInput) -> Delivery:
        from app.apperrors.errors import Code, new

        _validate_create_input(input)

        try:
            return self._repo.create(input)
        except Exception as exc:
            raise new(Code.INTERNAL_ERROR, "failed to create delivery", exc) from exc

    def get_by_id(self, delivery_id: str) -> Delivery:
        from app.apperrors.errors import Code, new
        from app.domain.delivery import ERR_INVALID_INPUT

        if not delivery_id.strip():
            raise new(Code.INVALID_INPUT, "id is required", ERR_INVALID_INPUT)

        return _map_repository_error(lambda: self._repo.get_by_id(delivery_id))

    def list(self, filter: ListDeliveriesFilter) -> list[Delivery]:
        from app.apperrors.errors import Code, new
        from app.domain.delivery import ERR_INVALID_INPUT

        if filter.limit <= 0:
            filter.limit = DEFAULT_LIST_LIMIT
        if filter.limit > MAX_LIST_LIMIT:
            filter.limit = MAX_LIST_LIMIT

        if filter.status is not None and not DeliveryStatus.is_valid(filter.status):
            raise new(Code.INVALID_INPUT, "invalid status filter", ERR_INVALID_INPUT)
        if filter.priority is not None and not Priority.is_valid(filter.priority):
            raise new(Code.INVALID_INPUT, "invalid priority filter", ERR_INVALID_INPUT)

        try:
            return self._repo.list(filter)
        except Exception as exc:
            raise new(Code.INTERNAL_ERROR, "failed to list deliveries", exc) from exc

    def update(self, delivery_id: str, input: UpdateDeliveryInput) -> Delivery:
        from app.apperrors.errors import Code, new
        from app.domain.delivery import (
            ERR_ALREADY_CANCELLED,
            ERR_ALREADY_DELIVERED,
            ERR_INVALID_INPUT,
            ERR_INVALID_TRANSITION,
            DeliveryStatus,
        )

        if not delivery_id.strip():
            raise new(Code.INVALID_INPUT, "id is required", ERR_INVALID_INPUT)

        current = _map_repository_error(lambda: self._repo.get_by_id(delivery_id))

        if current.status == DeliveryStatus.CANCELLED:
            raise new(
                Code.CONFLICT, "cannot update cancelled delivery", ERR_ALREADY_CANCELLED
            )
        if current.status == DeliveryStatus.DELIVERED:
            raise new(
                Code.CONFLICT, "cannot update delivered delivery", ERR_ALREADY_DELIVERED
            )

        if input.priority is not None and not Priority.is_valid(input.priority):
            raise new(Code.INVALID_INPUT, "invalid priority", ERR_INVALID_INPUT)

        if input.status is not None:
            if not DeliveryStatus.is_valid(input.status):
                raise new(Code.INVALID_INPUT, "invalid status", ERR_INVALID_INPUT)
            if not current.can_transition_to(input.status):
                raise new(
                    Code.CONFLICT,
                    "invalid status transition",
                    ERR_INVALID_TRANSITION,
                )

        return _map_repository_error(
            lambda: self._repo.update(delivery_id, input)
        )

    def assign_operator(
        self, delivery_id: str, input: AssignOperatorInput
    ) -> Delivery:
        from app.apperrors.errors import Code, new
        from app.domain.delivery import (
            ERR_CONFLICT,
            ERR_INVALID_INPUT,
            ERR_OPERATOR_UNAVAILABLE,
            DeliveryStatus,
        )

        if not delivery_id.strip() or not input.operator_id.strip():
            raise new(
                Code.INVALID_INPUT,
                "delivery id and operator id are required",
                ERR_INVALID_INPUT,
            )

        current = _map_repository_error(lambda: self._repo.get_by_id(delivery_id))

        if current.status in (DeliveryStatus.CANCELLED, DeliveryStatus.DELIVERED):
            raise new(Code.CONFLICT, "delivery cannot be assigned", ERR_CONFLICT)

        try:
            available = self._operators.is_available(input.operator_id)
        except Exception as exc:
            raise new(
                Code.INTERNAL_ERROR, "failed to check operator availability", exc
            ) from exc

        if not available:
            raise new(
                Code.UNAVAILABLE, "operator is not available", ERR_OPERATOR_UNAVAILABLE
            )

        # Note: this is a classic race window — two requests could assign different
        # operators to the same delivery unless we use a transaction or optimistic locking.
        return _map_repository_error(
            lambda: self._repo.assign_operator(delivery_id, input.operator_id)
        )

    def cancel(self, delivery_id: str) -> Delivery:
        from app.domain.delivery import DeliveryStatus

        return self.update(
            delivery_id, UpdateDeliveryInput(status=DeliveryStatus.CANCELLED)
        )

    def delete(self, delivery_id: str) -> None:
        from app.apperrors.errors import Code, new
        from app.domain.delivery import ERR_CONFLICT, ERR_INVALID_INPUT, DeliveryStatus

        if not delivery_id.strip():
            raise new(Code.INVALID_INPUT, "id is required", ERR_INVALID_INPUT)

        current = _map_repository_error(lambda: self._repo.get_by_id(delivery_id))

        if current.status != DeliveryStatus.PENDING:
            raise new(
                Code.CONFLICT, "only pending deliveries can be deleted", ERR_CONFLICT
            )

        _map_repository_error(lambda: self._repo.delete(delivery_id))


def _validate_create_input(input: CreateDeliveryInput) -> None:
    from app.apperrors.errors import Code, new
    from app.domain.delivery import ERR_INVALID_INPUT, Priority

    if not input.customer_id.strip():
        raise new(Code.INVALID_INPUT, "customer_id is required", ERR_INVALID_INPUT)
    if not input.pickup_address.strip():
        raise new(Code.INVALID_INPUT, "pickup_address is required", ERR_INVALID_INPUT)
    if not input.dropoff_address.strip():
        raise new(Code.INVALID_INPUT, "dropoff_address is required", ERR_INVALID_INPUT)
    if not input.priority:
        input.priority = Priority.STANDARD
    if not Priority.is_valid(input.priority):
        raise new(Code.INVALID_INPUT, "invalid priority", ERR_INVALID_INPUT)


def _map_repository_error(fn):
    from app.apperrors.errors import Code, new
    from app.domain.delivery import DomainError, NotFoundError

    try:
        return fn()
    except NotFoundError as exc:
        raise new(Code.NOT_FOUND, "delivery not found", exc) from exc
    except DomainError as exc:
        raise new(Code.INTERNAL_ERROR, "database operation failed", exc) from exc
    except Exception as exc:
        raise new(Code.INTERNAL_ERROR, "database operation failed", exc) from exc
