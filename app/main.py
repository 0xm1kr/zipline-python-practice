from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from psycopg_pool import ConnectionPool

from app.config.config import Config, load
from app.database.postgres import create_pool
from app.handler.delivery import create_delivery_router, register_exception_handlers
from app.handler.health import create_health_router
from app.middleware.logging import RequestLoggerMiddleware
from app.repository.delivery import PostgresDeliveryRepository
from app.service.delivery import DeliveryService, InMemoryOperatorChecker


def _configure_logging() -> logging.Logger:
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        stream=sys.stdout,
        force=True,
    )
    return logging.getLogger("zipline-delivery-api")


def create_app(
    delivery_service: Optional[DeliveryService] = None,
    pool: Optional[ConnectionPool] = None,
    config: Optional[Config] = None,
) -> FastAPI:
    cfg = config
    owns_pool = pool is None
    db_pool = pool

    if delivery_service is None:
        cfg = cfg or load()
        if db_pool is None:
            db_pool = create_pool(cfg)
        delivery_repo = PostgresDeliveryRepository(db_pool)
        operator_checker = InMemoryOperatorChecker()
        delivery_service = DeliveryService(delivery_repo, operator_checker)

    if db_pool is None:
        raise ValueError("pool is required when injecting delivery_service")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.pool = db_pool
        app.state.config = cfg
        logger = _configure_logging()
        logger.info(
            "server starting port=%s env=%s",
            getattr(cfg, "port", "8080"),
            getattr(cfg, "env", "development"),
        )
        yield
        if owns_pool:
            db_pool.close()
        logger.info("server stopped")

    app = FastAPI(title="Zipline Delivery API", lifespan=lifespan)
    app.add_middleware(RequestLoggerMiddleware)
    register_exception_handlers(app)
    app.include_router(create_health_router(db_pool))
    app.include_router(create_delivery_router(delivery_service), prefix="/api/v1")
    return app
