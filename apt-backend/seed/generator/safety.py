"""Where the generator may run. Every command (seed, dry-run, validate, reset) passes through `check_environment` first.

APP_ENV defaults to "development", so it is not trusted alone: a database that is not on this machine, or credentials that
come from a secrets manager, also require the operator to type the database name (`--confirm-target`).
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from sqlalchemy.engine import make_url

from config import Settings

ALLOWED_ENVS = ("development", "test", "staging")
LOCAL_HOSTS = ("", "localhost", "127.0.0.1", "::1")


class SeedRefused(Exception):
    """The run is not allowed here. Nothing has been changed."""


@dataclass(frozen=True)
class Target:
    app_env: str
    host: str
    database: str

    def __str__(self) -> str:
        return f"APP_ENV={self.app_env} database={self.database} host={self.host or '(local socket)'}"


def target_of(cfg: Settings) -> Target:
    url = make_url(cfg.database_url)
    host = url.host or str(url.query.get("host", ""))
    return Target(cfg.app_env.lower(), "" if host.startswith("/") else host, url.database or "")


def check_environment(cfg: Settings, *, confirm_target: str | None = None, destructive: bool = False, allow_r2_upload: bool = False) -> Target:
    target = target_of(cfg)
    if cfg.is_production or target.app_env not in ALLOWED_ENVS:
        raise SeedRefused(f"Seeding runs only when APP_ENV is one of {', '.join(ALLOWED_ENVS)} (it is {cfg.app_env!r}).")
    if "prod" in target.database.lower() or "prod" in target.host.lower():
        raise SeedRefused(f"The database target looks like production ({target}).")
    if cfg.razorpay_key_id.startswith("rzp_live") or cfg.payment_provider not in ("mock", "razorpay"):
        raise SeedRefused("Live payment credentials are configured. Use PAYMENT_PROVIDER=mock.")
    # The generator sends nothing itself, but scheduled jobs act on seeded rows (abandoned carts, reminders)
    if cfg.email_provider == "smtp" or cfg.push_provider == "expo":
        raise SeedRefused("Real email or push delivery is configured. Set EMAIL_PROVIDER=console and PUSH_PROVIDER=console before seeding.")
    if cfg.storage_backend != "local" and not allow_r2_upload:
        raise SeedRefused("STORAGE_BACKEND is not local, so images would be written to a remote bucket. Pass --allow-r2-upload if that is intended.")
    needs_confirmation = destructive or target.app_env == "staging" or target.host not in LOCAL_HOSTS or bool(os.environ.get("AWS_SECRET_NAME"))
    if needs_confirmation and confirm_target != target.database:
        raise SeedRefused(f"Confirm the target by adding --confirm-target {target.database}   ({target})")
    return target
