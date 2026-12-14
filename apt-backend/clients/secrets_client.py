"""AWS Secrets Manager as the source of keys.

If AWS_SECRET_NAME is set (plus AWS_REGION, and credentials from the usual AWS chain: role, profile or access keys), every setting found
in that secret overrides the environment value at start-up. If it is not set, nothing is fetched and the environment / .env file is used.

The secret is one JSON object whose keys are setting names, e.g.
    {"DATABASE_URL": "...", "JWT_SECRET": "...", "OTP_PEPPER": "...", "SIGNING_SECRET": "...", "RAZORPAY_KEY_SECRET": "...", "R2_SECRET_ACCESS_KEY": "..."}
Values are never logged; only the names that were loaded.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger("aeroparthub.secrets")

# Tests replace this to avoid AWS: a callable (secret_name, region, endpoint_url) -> JSON text.
fetcher: Callable[[str, str, str | None], str] | None = None


def _bootstrap(name: str) -> str:
    """The value of a bootstrap variable from the environment, else from the .env file."""
    if os.environ.get(name):
        return os.environ[name]
    env_file = Path(".env")
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip().upper() == name:
                return value.strip().strip("'\"")
    return ""


def _fetch(secret_name: str, region: str, endpoint_url: str | None) -> str:
    if fetcher is not None:
        return fetcher(secret_name, region, endpoint_url)
    import boto3  # only needed when a secret name is configured

    client = boto3.client("secretsmanager", region_name=region, endpoint_url=endpoint_url or None)
    return client.get_secret_value(SecretId=secret_name)["SecretString"]


def load_secret_values() -> dict[str, Any]:
    """{lower-case setting name: value} from Secrets Manager, or {} when it is not configured."""
    name = _bootstrap("AWS_SECRET_NAME")
    if not name:
        return {}
    region = _bootstrap("AWS_REGION") or _bootstrap("AWS_DEFAULT_REGION")
    if not region:
        raise RuntimeError("AWS_SECRET_NAME is set but AWS_REGION is not")
    try:
        data = json.loads(_fetch(name, region, _bootstrap("AWS_ENDPOINT_URL") or None))
        if not isinstance(data, dict):
            raise ValueError("the secret must be a JSON object")
    except Exception as exc:  # noqa: BLE001
        if (_bootstrap("APP_ENV") or "development").lower() == "production":
            raise RuntimeError(f"Could not load secrets from AWS Secrets Manager ({type(exc).__name__}: {str(exc)[:160]})") from exc
        log.warning("Secrets Manager is configured but could not be read; using the environment instead (%s)", type(exc).__name__)
        return {}
    values = {str(k).lower(): v for k, v in data.items()}
    log.info("Loaded %d keys from AWS Secrets Manager: %s", len(values), ", ".join(sorted(values)))
    return values
