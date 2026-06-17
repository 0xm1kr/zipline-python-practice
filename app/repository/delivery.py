from __future__ import annotations

import uuid
from typing import Any

from psycopg import errors as pg_errors
from psycopg_pool import ConnectionPool

from app.domain.delivery import (
    CreateDeliveryInput,
    Delivery,
    DeliveryStatus,
    ERR_NOT_FOUND,
    ListDeliveriesFilter,
    Priority,
    UpdateDeliveryInput,
)


class PostgresDeliveryRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def create(self, input: CreateDeliveryInput) -> Delivery:
        delivery_id = str(uuid.uuid4())
        query = """
            INSERT INTO deliveries (
                id, customer_id, pickup_address, dropoff_address, status, priority, notes
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id, customer_id, pickup_address, dropoff_address, status, priority,
                      operator_id, notes, created_at, updated_at
        """
        with self._pool.connection() as conn:
            row = conn.execute(
                query,
                (
                    delivery_id,
                    input.customer_id,
                    input.pickup_address,
                    input.dropoff_address,
                    DeliveryStatus.PENDING,
                    input.priority,
                    input.notes,
                ),
            ).fetchone()
        return _scan_delivery(row)

    def get_by_id(self, delivery_id: str) -> Delivery:
        query = """
            SELECT id, customer_id, pickup_address, dropoff_address, status, priority,
                   operator_id, notes, created_at, updated_at
            FROM deliveries
            WHERE id = %s
        """
        with self._pool.connection() as conn:
            row = conn.execute(query, (delivery_id,)).fetchone()

        if row is None:
            raise ERR_NOT_FOUND
        return _scan_delivery(row)

    def list(self, filter: ListDeliveriesFilter) -> list[Delivery]:
        query = """
            SELECT id, customer_id, pickup_address, dropoff_address, status, priority,
                   operator_id, notes, created_at, updated_at
            FROM deliveries
            WHERE 1=1
        """
        args: list[Any] = []

        if filter.status is not None:
            args.append(filter.status)
            query += f" AND status = %s"
        if filter.customer_id is not None:
            args.append(filter.customer_id)
            query += f" AND customer_id = %s"
        if filter.priority is not None:
            args.append(filter.priority)
            query += f" AND priority = %s"

        query += " ORDER BY created_at DESC"

        if filter.limit > 0:
            args.append(filter.limit)
            query += f" LIMIT %s"
        if filter.offset > 0:
            args.append(filter.offset)
            query += f" OFFSET %s"

        with self._pool.connection() as conn:
            rows = conn.execute(query, args).fetchall()

        return [_scan_delivery(row) for row in rows]

    def update(self, delivery_id: str, input: UpdateDeliveryInput) -> Delivery:
        set_clauses: list[str] = []
        args: list[Any] = []

        if input.pickup_address is not None:
            args.append(input.pickup_address)
            set_clauses.append(f"pickup_address = %s")
        if input.dropoff_address is not None:
            args.append(input.dropoff_address)
            set_clauses.append(f"dropoff_address = %s")
        if input.priority is not None:
            args.append(input.priority)
            set_clauses.append(f"priority = %s")
        if input.status is not None:
            args.append(input.status)
            set_clauses.append(f"status = %s")
        if input.notes is not None:
            args.append(input.notes)
            set_clauses.append(f"notes = %s")

        if not set_clauses:
            return self.get_by_id(delivery_id)

        args.append(delivery_id)
        query = f"""
            UPDATE deliveries
            SET {", ".join(set_clauses)}, updated_at = NOW()
            WHERE id = %s
            RETURNING id, customer_id, pickup_address, dropoff_address, status, priority,
                      operator_id, notes, created_at, updated_at
        """

        with self._pool.connection() as conn:
            try:
                row = conn.execute(query, args).fetchone()
            except pg_errors.NoData:
                raise ERR_NOT_FOUND from None

        if row is None:
            raise ERR_NOT_FOUND
        return _scan_delivery(row)

    def assign_operator(self, delivery_id: str, operator_id: str) -> Delivery:
        query = """
            UPDATE deliveries
            SET operator_id = %s, status = %s, updated_at = NOW()
            WHERE id = %s
            RETURNING id, customer_id, pickup_address, dropoff_address, status, priority,
                      operator_id, notes, created_at, updated_at
        """
        with self._pool.connection() as conn:
            row = conn.execute(
                query, (operator_id, DeliveryStatus.ASSIGNED, delivery_id)
            ).fetchone()

        if row is None:
            raise ERR_NOT_FOUND
        return _scan_delivery(row)

    def delete(self, delivery_id: str) -> None:
        with self._pool.connection() as conn:
            result = conn.execute(
                "DELETE FROM deliveries WHERE id = %s", (delivery_id,)
            )

        if result.rowcount == 0:
            raise ERR_NOT_FOUND


def _scan_delivery(row: tuple[Any, ...] | Any) -> Delivery:
    if isinstance(row, dict):
        data = row
    else:
        (
            delivery_id,
            customer_id,
            pickup_address,
            dropoff_address,
            status,
            priority,
            operator_id,
            notes,
            created_at,
            updated_at,
        ) = row
        data = {
            "id": delivery_id,
            "customer_id": customer_id,
            "pickup_address": pickup_address,
            "dropoff_address": dropoff_address,
            "status": status,
            "priority": priority,
            "operator_id": operator_id,
            "notes": notes,
            "created_at": created_at,
            "updated_at": updated_at,
        }

    return Delivery(
        id=data["id"],
        customer_id=data["customer_id"],
        pickup_address=data["pickup_address"],
        dropoff_address=data["dropoff_address"],
        status=data["status"],
        priority=data["priority"],
        operator_id=data["operator_id"],
        notes=data["notes"] or "",
        created_at=data["created_at"],
        updated_at=data["updated_at"],
    )
