"""GSTIN details (FR-074). What can be read from the number itself (state, PAN) is always returned; legal name and address need a GST-portal
API provider, which is not configured, so `details` stays empty until an adapter is registered in `GstinLookupFactory`."""
from __future__ import annotations

from typing import Any, Callable, Protocol

from config import AppConfig
from utils.india_util import GST_STATES, is_valid_gstin


class GstinLookup(Protocol):
    available: bool

    def lookup(self, gstin: str) -> dict[str, Any] | None: ...


class NoGstinLookup:
    available = False

    def lookup(self, gstin: str) -> dict[str, Any] | None:
        return None


class MemoryGstinLookup:
    """Test double: `registry[gstin] = {"legalName": ..., "address": {...}}`."""

    available = True
    registry: dict[str, dict[str, Any]] = {}
    down = False

    def lookup(self, gstin: str) -> dict[str, Any] | None:
        if MemoryGstinLookup.down:
            raise ConnectionError("GST portal unavailable")
        return MemoryGstinLookup.registry.get(gstin)

    @classmethod
    def reset(cls) -> None:
        cls.registry, cls.down = {}, False


class GstinLookupFactory:
    _makers: dict[str, Callable[[], GstinLookup]] = {"none": NoGstinLookup, "memory": MemoryGstinLookup}

    @classmethod
    def create(cls) -> GstinLookup:
        cfg = AppConfig.get()
        name = (cfg.gstin_provider or "none").lower()
        if name not in cls._makers:
            raise RuntimeError(f"Unknown GSTIN_PROVIDER '{name}'. Use one of: {', '.join(sorted(cls._makers))}.")
        if name == "memory" and cfg.app_env == "production":
            raise RuntimeError("GSTIN_PROVIDER=memory is not allowed in production.")
        return cls._makers[name]()


_STATE_BY_CODE = {v: k for k, v in GST_STATES.items()}


def describe(gstin: str) -> dict[str, Any]:
    g = (gstin or "").strip().upper()
    ok = is_valid_gstin(g)
    out: dict[str, Any] = {"gstin": g, "valid": ok, "stateCode": None, "stateName": None, "pan": None, "lookupAvailable": False, "details": None}
    if not ok:
        return out
    out.update(stateCode=g[:2], stateName=_STATE_BY_CODE.get(g[:2]), pan=g[2:12])
    lookup = GstinLookupFactory.create()
    out["lookupAvailable"] = lookup.available
    if lookup.available:
        try:
            out["details"] = lookup.lookup(g)
        except Exception:  # the portal being down must never block checkout
            out["details"] = None
            out["lookupError"] = "unavailable"
    return out
