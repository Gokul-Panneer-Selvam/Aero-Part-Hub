"""Answers of the health endpoints."""
from __future__ import annotations

from dto.base_dto import CamelModel


class HealthOut(CamelModel):
    status: str


class ReadyOut(CamelModel):
    status: str
    database: bool
    redis: bool | None = None  # None: Redis is not configured (in-process cache)
