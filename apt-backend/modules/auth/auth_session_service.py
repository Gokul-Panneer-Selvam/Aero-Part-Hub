"""Sessions (FR-025): a short-lived signed access token (JWT) plus a rotating opaque refresh token.

Every API call carries `Authorization: Bearer <access token>`. The access token names the session (`sid`) and is checked against the
session row on each call, so logging out or revoking a session takes effect at once. The refresh token is random, stored only as a
SHA-256 hash, and replaced by a new one on every use; presenting an already-replaced one closes the session (theft signal), except for a
short grace window that covers a double submit. The idle timeout slides with each refresh and the absolute lifetime caps it."""
from __future__ import annotations

import hashlib
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from config import AppConfig
from utils import jwt_util
from utils.id_util import new_id
from utils.exceptions import TokenInvalid
from modules.auth.auth_exceptions import RefreshTokenInvalid, RefreshTokenReused
from schemas.auth_schema import AuthSession
from modules.auth.auth_repo import AuthRepo

TOUCH_EVERY = timedelta(seconds=60)


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class IssuedSession:
    id: str
    token: str  # the refresh token (shown once)
    expires_at: datetime
    remember: bool
    client: str
    max_age_seconds: int | None  # None => browser-session cookie
    access_token: str = ""
    expires_in: int = 0  # seconds the access token is valid


def policy(realm: str, client: str, remember: bool) -> tuple[timedelta, timedelta]:
    s = AppConfig.get()
    if realm == "staff":
        return timedelta(minutes=s.staff_idle_minutes), timedelta(hours=s.staff_absolute_hours)
    if client == "mobile":
        return timedelta(minutes=s.customer_mobile_idle_minutes), timedelta(days=s.customer_absolute_days)
    idle = s.customer_remember_idle_minutes if remember else s.customer_idle_minutes
    return timedelta(minutes=idle), timedelta(days=s.customer_absolute_days)


class SessionService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = AuthRepo(session)

    def create(self, *, realm: str, subject_id: str, client: str = "web", remember: bool = False, ip: str | None = None, user_agent: str | None = None) -> IssuedSession:
        idle, absolute = policy(realm, client, remember)
        now = _now()
        token = secrets.token_urlsafe(48)
        row = AuthSession(
            id=new_id("session"), realm=realm, subject_id=subject_id, token_hash=sha256(token), client=client, remember=remember,
            ip=ip, user_agent=(user_agent or "")[:300], last_seen_at=now, expires_at=now + idle, absolute_expires_at=now + absolute,
        )
        self.repo.add_session(row)
        persistent = realm == "customer" and (remember or client == "mobile")
        access, expires_in = self.access_token(row)
        return IssuedSession(row.id, token, row.expires_at, remember, client, int(idle.total_seconds()) if persistent else None, access, expires_in)

    def access_token(self, row: AuthSession) -> tuple[str, int]:
        cfg = AppConfig.get()
        now = int(time.time())
        ttl = cfg.access_token_minutes * 60
        claims = {"iss": cfg.jwt_issuer, "typ": "access", "sub": row.subject_id, "sid": row.id, "realm": row.realm, "iat": now, "exp": now + ttl, "jti": secrets.token_urlsafe(8)}
        return jwt_util.encode(claims, cfg.jwt_secret), ttl

    def resolve(self, token: str, realm: str | None = None) -> AuthSession | None:
        """The live session behind an access token, or None. A bad or expired token raises (401 token_invalid / token_expired)."""
        cfg = AppConfig.get()
        claims = jwt_util.decode(token, cfg.jwt_secret, issuer=cfg.jwt_issuer, token_type="access")
        row = self.repo.session_by_id(str(claims.get("sid", "")))
        if not row or row.revoked_at is not None or row.subject_id != claims.get("sub") or row.realm != claims.get("realm"):
            raise TokenInvalid()
        now = _now()
        if now >= row.absolute_expires_at or now >= row.expires_at:
            raise TokenInvalid()
        if now - row.last_seen_at > TOUCH_EVERY:
            row.last_seen_at = now
        return row

    def refresh(self, refresh_token: str) -> tuple[AuthSession, str, str, int]:
        """Rotates the refresh token. Returns (session, new refresh token, new access token, access lifetime in seconds)."""
        presented = sha256(refresh_token)
        row = self.repo.session_by_hash(presented)
        now = _now()
        if row is None:
            old = self.repo.session_by_previous_hash(presented)
            if old is not None and old.revoked_at is None:
                grace = AppConfig.get().refresh_reuse_grace_seconds
                if old.rotated_at is None or (now - old.rotated_at).total_seconds() > grace:
                    self.repo.revoke_session(old.id, None, now)  # an old token came back: assume it leaked and end the session
                    self.repo.commit()
                    raise RefreshTokenReused()
            raise RefreshTokenInvalid()
        if row.revoked_at is not None or now >= row.expires_at or now >= row.absolute_expires_at:
            raise RefreshTokenInvalid()
        idle, _ = policy(row.realm, row.client, row.remember)
        new_token = secrets.token_urlsafe(48)
        row.previous_token_hash, row.token_hash, row.rotated_at = row.token_hash, sha256(new_token), now
        row.last_seen_at, row.expires_at = now, min(now + idle, row.absolute_expires_at)
        self.repo.flush()
        access, ttl = self.access_token(row)
        return row, new_token, access, ttl

    def revoke(self, session_id: str, subject_id: str | None = None) -> bool:
        return self.repo.revoke_session(session_id, subject_id, _now())

    def revoke_all(self, realm: str, subject_id: str, except_session_id: str | None = None) -> int:
        return self.repo.revoke_all_sessions(realm, subject_id, except_session_id, _now())

    def list_active(self, realm: str, subject_id: str) -> list[AuthSession]:
        return self.repo.active_sessions(realm, subject_id, _now())
