from __future__ import annotations

from psycopg_pool import ConnectionPool

from app.config.config import Config


def create_pool(cfg: Config) -> ConnectionPool:
    pool = ConnectionPool(
        conninfo=cfg.database_url,
        min_size=cfg.max_idle_conns,
        max_size=cfg.max_open_conns,
        max_lifetime=cfg.conn_max_lifetime_seconds,
        open=True,
    )

    with pool.connection() as conn:
        conn.execute("SELECT 1")

    return pool
