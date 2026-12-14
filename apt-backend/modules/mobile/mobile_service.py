"""What the iOS and Android apps ask the server at start-up (FR-087/088/090): the minimum and latest version, where to update, and whether the shop is in maintenance.

The owner sets it from the admin console; it is kept in `site_settings`. Enforcement is off until the owner turns it on, so a wrong version number cannot lock everyone out."""
from __future__ import annotations

import re
import time
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from modules.mobile.mobile_repo import MobileRepo
from modules.mobile.mobile_deeplink_util import web_link
from modules.mobile.mobile_exceptions import InvalidAppSettings

KEY = "mobile_app"
PLATFORMS = ("ios", "android")
VERSION_RE = re.compile(r"^\d{1,4}\.\d{1,4}(\.\d{1,4})?$")
DEFAULTS: dict[str, Any] = {
    "ios": {"minVersion": "1.0.0", "latestVersion": "1.0.0", "storeUrl": ""},
    "android": {"minVersion": "1.0.0", "latestVersion": "1.0.0", "storeUrl": ""},
    "enforceMinVersion": False,
    "maintenance": {"enabled": False, "message": ""},
}
_cache: dict[str, Any] = {"at": 0.0, "value": None}
CACHE_SECONDS = 30


def parse_version(v: str | None) -> tuple[int, ...] | None:
    if not v or not VERSION_RE.match(v.strip()):
        return None
    parts = [int(p) for p in v.strip().split(".")]
    return tuple(parts + [0] * (3 - len(parts)))


def clear_cache() -> None:
    _cache.update(at=0.0, value=None)


def load(session: Session) -> dict[str, Any]:
    v = MobileRepo(session).get_setting(KEY)
    return {**DEFAULTS, **v, "ios": {**DEFAULTS["ios"], **v.get("ios", {})}, "android": {**DEFAULTS["android"], **v.get("android", {})}, "maintenance": {**DEFAULTS["maintenance"], **v.get("maintenance", {})}}


def cached() -> dict[str, Any]:
    """For the request gate: at most one database read every 30 seconds per process."""
    if _cache["value"] is None or time.monotonic() - _cache["at"] > CACHE_SECONDS:
        from clients.db_client import Database

        with Database.get_instance().session() as s:
            _cache.update(value=load(s), at=time.monotonic())
    return _cache["value"]


def validate(value: dict[str, Any]) -> dict[str, Any]:
    errs = []
    out = {**DEFAULTS, **value}
    for p in PLATFORMS:
        cfg = {**DEFAULTS[p], **(value.get(p) or {})}
        lo, hi = parse_version(cfg["minVersion"]), parse_version(cfg["latestVersion"])
        if lo is None:
            errs.append({"field": f"{p}.minVersion", "code": "INVALID", "message": "Use a version like 1.4.0."})
        if hi is None:
            errs.append({"field": f"{p}.latestVersion", "code": "INVALID", "message": "Use a version like 1.4.0."})
        if lo and hi and lo > hi:
            errs.append({"field": f"{p}.minVersion", "code": "ABOVE_LATEST", "message": "The minimum version cannot be newer than the latest."})
        if cfg["storeUrl"] and not str(cfg["storeUrl"]).startswith("https://"):
            errs.append({"field": f"{p}.storeUrl", "code": "INVALID", "message": "Use the https store link."})
        out[p] = cfg
    m = {**DEFAULTS["maintenance"], **(value.get("maintenance") or {})}
    if not isinstance(m["enabled"], bool) or not isinstance(m["message"], str) or len(m["message"]) > 300:
        errs.append({"field": "maintenance", "code": "INVALID", "message": "enabled true/false and a message up to 300 characters."})
    if m["enabled"] and not m["message"].strip():
        errs.append({"field": "maintenance.message", "code": "REQUIRED", "message": "Tell customers what is happening."})
    out["maintenance"] = m
    if not isinstance(out["enforceMinVersion"], bool):
        errs.append({"field": "enforceMinVersion", "code": "INVALID", "message": "true or false."})
    if errs:
        raise InvalidAppSettings(details=errs)
    return {"ios": out["ios"], "android": out["android"], "enforceMinVersion": out["enforceMinVersion"], "maintenance": m}


def save(session: Session, value: dict[str, Any]) -> dict[str, Any]:
    clean = validate(value)
    MobileRepo(session).save_setting(KEY, clean)
    clear_cache()
    return clean


def status_for(settings: dict[str, Any], platform: str | None, version: str | None) -> dict[str, Any]:
    plat = platform if platform in PLATFORMS else None
    p = settings[plat] if plat else None
    have, lo, hi = parse_version(version), parse_version(p["minVersion"]) if p else None, parse_version(p["latestVersion"]) if p else None
    return {
        "platform": plat, "version": version if have else None,
        "minVersion": p["minVersion"] if p else None, "latestVersion": p["latestVersion"] if p else None, "storeUrl": (p["storeUrl"] or None) if p else None,
        "updateRequired": bool(have and lo and have < lo), "updateAvailable": bool(have and hi and have < hi), "enforced": settings["enforceMinVersion"],
    }


def public_config(session: Session, platform: str | None, version: str | None) -> dict[str, Any]:
    from clients.push_client import PushChannelFactory

    s = load(session)
    cfg = AppConfig.get()
    return {
        **status_for(s, (platform or "").lower() or None, version),
        "maintenance": s["maintenance"], "deepLinkScheme": cfg.app_scheme, "apiVersion": "v1", "webUrl": web_link(""),
        "features": {"push": PushChannelFactory.create().configured, "chatAssistant": True, "bulkQuotes": True, "guestCart": True},
        "policies": {slug: web_link(f"policies/{slug}") for slug in ("privacy", "returns", "shipping")},
    }
