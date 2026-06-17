from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Optional


class Code(StrEnum):
    NOT_FOUND = "not_found"
    INVALID_INPUT = "invalid_input"
    CONFLICT = "conflict"
    INTERNAL_ERROR = "internal_error"
    UNAVAILABLE = "unavailable"


@dataclass
class AppError(Exception):
    """Wraps domain and infrastructure errors with HTTP-friendly metadata."""

    code: Code
    message: str
    err: Optional[Exception] = None

    def __str__(self) -> str:
        if self.err is not None:
            return f"{self.message}: {self.err}"
        return self.message


def new(code: Code, message: str, err: Optional[Exception] = None) -> AppError:
    return AppError(code=code, message=message, err=err)
