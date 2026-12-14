"""Shared cache: Redis when REDIS_URL is set and the `redis` package is installed, otherwise an in-process TTL cache.

Used for (1) read-through caching of public catalogue responses, (2) the cross-instance rate limiter counters.

Invalidation is by namespace version: every cache key embeds the current version of its namespace ("public"). An admin write bumps the
version (one atomic INCR in Redis), so every old key becomes unreachable at once and simply expires by TTL; nothing is scanned or deleted.
The cache never fails a request: any Redis error is logged and treated as a miss.
"""
from __future__ import annotations

import json
import threading
import time
from typing import Any

from config import AppConfig
from utils.logger_util import get_logger

log = get_logger("aeroparthub.cache")


class _Memory:
    kind = "memory"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._data: dict[str, tuple[float, str]] = {}
        self._counters: dict[str, tuple[float, int]] = {}

    def get(self, key: str) -> str | None:
        with self._lock:
            hit = self._data.get(key)
            if hit and hit[0] > time.monotonic():
                return hit[1]
            self._data.pop(key, None)
            return None

    def set(self, key: str, value: str, ttl: int) -> None:
        with self._lock:
            if len(self._data) > 5000:  # crude bound; entries are short-lived anyway
                now = time.monotonic()
                self._data = {k: v for k, v in self._data.items() if v[0] > now}
            self._data[key] = (time.monotonic() + ttl, value)

    def incr(self, key: str, ttl: int | None = None) -> int:
        with self._lock:
            now = time.monotonic()
            exp, n = self._counters.get(key, (0.0, 0))
            if exp and exp <= now:
                exp, n = 0.0, 0
            n += 1
            if not exp and ttl:
                exp = now + ttl
            self._counters[key] = (exp, n)
            return n

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
            self._counters.clear()


class _Redis:
    kind = "redis"

    def __init__(self, url: str) -> None:
        import redis  # optional dependency

        self.r = redis.Redis.from_url(url, socket_timeout=0.25, socket_connect_timeout=0.25, decode_responses=True)

    def get(self, key: str) -> str | None:
        return self.r.get(key)

    def set(self, key: str, value: str, ttl: int) -> None:
        self.r.set(key, value, ex=ttl)

    def incr(self, key: str, ttl: int | None = None) -> int:
        n = int(self.r.incr(key))
        if n == 1 and ttl:
            self.r.expire(key, ttl)
        return n

    def clear(self) -> None:
        self.r.flushdb()


class Cache:
    def __init__(self) -> None:
        cfg = AppConfig.get()
        self.enabled = cfg.cache_enabled
        self.prefix = cfg.cache_prefix
        self.backend: _Memory | _Redis = _Memory()
        if cfg.redis_url:
            try:
                self.backend = _Redis(cfg.redis_url)
                self.backend.r.ping()
            except Exception as exc:  # noqa: BLE001 - missing package or server: fall back, say so once
                log.warning("redis unavailable, using the in-process cache", extra={"reason": str(exc)[:200]})
                self.backend = _Memory()

    def _k(self, key: str) -> str:
        return f"{self.prefix}:{key}"

    def version(self, namespace: str) -> int:
        try:
            raw = self.backend.get(self._k(f"v:{namespace}"))
            return int(raw) if raw else 1
        except Exception:  # noqa: BLE001
            return 1

    def bump(self, namespace: str) -> None:
        """Invalidate everything cached under the namespace."""
        try:
            if isinstance(self.backend, _Redis):
                self.backend.r.incr(self._k(f"v:{namespace}"))
            else:
                self.backend.set(self._k(f"v:{namespace}"), str(self.version(namespace) + 1), 10**9)
        except Exception as exc:  # noqa: BLE001
            log.warning("cache bump failed", extra={"namespace": namespace, "reason": str(exc)[:200]})

    def get_json(self, namespace: str, key: str) -> Any | None:
        if not self.enabled:
            return None
        try:
            raw = self.backend.get(self._k(f"{namespace}:{self.version(namespace)}:{key}"))
            return json.loads(raw) if raw else None
        except Exception as exc:  # noqa: BLE001
            log.warning("cache read failed", extra={"reason": str(exc)[:200]})
            return None

    def set_json(self, namespace: str, key: str, value: Any, ttl: int) -> None:
        if not self.enabled:
            return
        try:
            self.backend.set(self._k(f"{namespace}:{self.version(namespace)}:{key}"), json.dumps(value, separators=(",", ":")), ttl)
        except Exception as exc:  # noqa: BLE001
            log.warning("cache write failed", extra={"reason": str(exc)[:200]})

    def hit(self, key: str, window_seconds: int) -> int | None:
        """Counts one event in a fixed window; None when the shared store is not usable (caller falls back to its own limiter)."""
        if not isinstance(self.backend, _Redis):
            return None
        try:
            return self.backend.incr(self._k(f"rl:{key}"), window_seconds)
        except Exception:  # noqa: BLE001
            return None

    def ping(self) -> bool:
        try:
            return bool(self.backend.r.ping()) if isinstance(self.backend, _Redis) else True
        except Exception:  # noqa: BLE001
            return False

    def clear(self) -> None:
        self.backend.clear()


_cache: Cache | None = None


def get_cache() -> Cache:
    global _cache
    if _cache is None:
        _cache = Cache()
    return _cache


def reset_cache() -> None:
    global _cache
    _cache = None
