"""Small in-process sliding-window rate limiter for unauthenticated auth endpoints.

With REDIS_URL set, counts live in Redis (fixed window) so every API instance shares them; otherwise this process keeps a sliding window.
Per-account protection (OTP attempts, login lockout) lives in the database and is shared across instances.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from clients.cache_client import get_cache
from config import AppConfig
from utils.exceptions import RateLimited

_lock = threading.Lock()
_hits: dict[str, deque[float]] = defaultdict(deque)


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()


def rate_limit(name: str, limit: int, window_seconds: int):
    def dependency(request: Request) -> None:
        if not AppConfig.get().rate_limit_enabled:
            return
        ip = request.client.host if request.client else "unknown"
        key, now = f"{name}:{ip}", time.monotonic()
        shared = get_cache().hit(key, window_seconds)
        if shared is not None:
            if shared > limit:
                raise RateLimited(headers={"Retry-After": str(window_seconds)})
            return
        with _lock:
            q = _hits[key]
            while q and now - q[0] > window_seconds:
                q.popleft()
            if len(q) >= limit:
                retry = max(1, int(window_seconds - (now - q[0])))
                raise RateLimited(headers={"Retry-After": str(retry)})
            q.append(now)

    return dependency
