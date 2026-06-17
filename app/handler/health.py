from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from psycopg_pool import ConnectionPool


def create_health_router(pool: ConnectionPool) -> APIRouter:
    health = APIRouter(tags=["health"])

    @health.get("/healthz")
    def liveness() -> dict[str, str]:
        return {"status": "ok"}

    @health.get("/readyz")
    def readiness():
        try:
            with pool.connection() as conn:
                conn.execute("SELECT 1")
        except Exception:
            return JSONResponse(
                status_code=503,
                content={"status": "unavailable", "reason": "database unreachable"},
            )
        return {"status": "ready"}

    return health
