from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


def _parse_duration(value: str, fallback_seconds: float) -> float:
    value = value.strip()
    if not value:
        return fallback_seconds

    if value.endswith("ms"):
        return float(value[:-2]) / 1000
    if value.endswith("s"):
        return float(value[:-1])
    if value.endswith("m"):
        return float(value[:-1]) * 60
    if value.endswith("h"):
        return float(value[:-1]) * 3600

    try:
        return float(value)
    except ValueError:
        return fallback_seconds


@dataclass
class Config:
    port: str
    env: str
    database_url: str
    max_open_conns: int
    max_idle_conns: int
    conn_max_lifetime_seconds: float
    read_timeout_seconds: float
    write_timeout_seconds: float
    shutdown_timeout_seconds: float


def load() -> Config:
    # Load .env in development; production should rely on real env vars.
    load_dotenv()

    database_url = os.getenv("DATABASE_URL", "")
    if not database_url:
        raise ValueError("DATABASE_URL is required")

    return Config(
        port=os.getenv("PORT", "8080"),
        env=os.getenv("ENV", "development"),
        database_url=database_url,
        max_open_conns=int(os.getenv("DB_MAX_OPEN_CONNS", "25")),
        max_idle_conns=int(os.getenv("DB_MAX_IDLE_CONNS", "5")),
        conn_max_lifetime_seconds=_parse_duration(
            os.getenv("DB_CONN_MAX_LIFETIME", "5m"), 300
        ),
        read_timeout_seconds=_parse_duration(os.getenv("READ_TIMEOUT", "10s"), 10),
        write_timeout_seconds=_parse_duration(os.getenv("WRITE_TIMEOUT", "30s"), 30),
        shutdown_timeout_seconds=_parse_duration(
            os.getenv("SHUTDOWN_TIMEOUT", "15s"), 15
        ),
    )
