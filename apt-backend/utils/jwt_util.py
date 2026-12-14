"""Minimal HS256 JSON Web Tokens (RFC 7519), standard library only.

Only HS256 is accepted: the header's `alg` is checked against that fixed value (never read from the token to pick an algorithm), so
`alg: none` and algorithm-confusion tokens are refused. The signature is compared in constant time, and `exp`, `iss` and `typ` are
required to match. Errors are raised as the module's own exceptions so the app-level handler answers 401 `token_expired` (the client
should refresh) or 401 `token_invalid` (the client must sign in again).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from utils.exceptions import TokenExpired, TokenInvalid

_HEADER = {"alg": "HS256", "typ": "JWT"}


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(signing_input: bytes, secret: str) -> str:
    return _b64(hmac.new(secret.encode(), signing_input, hashlib.sha256).digest())


def encode(claims: dict[str, Any], secret: str) -> str:
    head = _b64(json.dumps(_HEADER, separators=(",", ":")).encode())
    body = _b64(json.dumps(claims, separators=(",", ":"), default=str).encode())
    return f"{head}.{body}.{_sign(f'{head}.{body}'.encode(), secret)}"


def decode(token: str, secret: str, *, issuer: str, token_type: str = "access", leeway: int = 5) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise TokenInvalid()
    head_b64, body_b64, sig = parts
    try:
        header = json.loads(_unb64(head_b64))
        claims = json.loads(_unb64(body_b64))
    except (ValueError, UnicodeDecodeError):
        raise TokenInvalid()
    if not isinstance(header, dict) or header.get("alg") != "HS256" or not isinstance(claims, dict):
        raise TokenInvalid()
    if not hmac.compare_digest(sig, _sign(f"{head_b64}.{body_b64}".encode(), secret)):
        raise TokenInvalid()
    if claims.get("iss") != issuer or claims.get("typ") != token_type or not isinstance(claims.get("exp"), (int, float)):
        raise TokenInvalid()
    if time.time() > claims["exp"] + leeway:
        raise TokenExpired()
    return claims
