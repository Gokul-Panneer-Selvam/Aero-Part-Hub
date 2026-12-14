"""Single-use link tokens (password reset 1 h, staff setup 72 h, registration continuation 30 min) and login throttling."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from schemas.auth_schema import AuthToken, LoginAttempt
from modules.auth.auth_repo import AuthRepo
from modules.auth.auth_session_service import sha256
from modules.auth.auth_exceptions import TokenExpired, TokenInvalid, TooManyAttempts

TTL = {"password_reset": timedelta(hours=1), "staff_setup": timedelta(hours=72), "registration": timedelta(minutes=30)}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class AuthTokenService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = AuthRepo(session)

    def issue(self, *, kind: str, realm: str, email: str, subject_id: str | None = None) -> str:
        """Invalidates earlier unused tokens of the same kind for the same subject/email, then returns the raw token (shown once)."""
        email = email.lower()
        self.repo.invalidate_unused_tokens(kind, realm, email, _now())
        raw = secrets.token_urlsafe(32)
        self.repo.add_token(AuthToken(id=new_id("token"), kind=kind, realm=realm, subject_id=subject_id, email=email, token_hash=sha256(raw), expires_at=_now() + TTL[kind]))
        return raw

    def consume(self, *, raw: str, kind: str, realm: str) -> AuthToken:
        row = self.repo.token_by_hash(sha256(raw), lock=True)
        if not row or row.kind != kind or row.realm != realm or row.used_at is not None:
            raise TokenInvalid()
        if _now() > row.expires_at:
            raise TokenExpired()
        row.used_at = _now()
        self.repo.flush()
        return row

    def peek(self, *, raw: str, kind: str, realm: str) -> AuthToken | None:
        row = self.repo.token_by_hash(sha256(raw))
        if not row or row.kind != kind or row.realm != realm or row.used_at is not None or _now() > row.expires_at:
            return None
        return row


class LoginThrottle:
    """FR-021: 5 consecutive failures lock the identifier for 15 minutes. Keyed by hash(realm:email), so unknown emails
    lock too and the behaviour reveals nothing about which accounts exist."""

    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = AuthRepo(session)
        self.cfg = AppConfig.get()

    @staticmethod
    def key(realm: str, email: str) -> str:
        return hashlib.sha256(f"{realm}:{email.strip().lower()}".encode()).hexdigest()

    def check(self, realm: str, email: str) -> None:
        row = self.repo.get_attempt(self.key(realm, email))
        if row and row.locked_until and _now() < row.locked_until:
            wait = max(1, int((row.locked_until - _now()).total_seconds()))
            raise TooManyAttempts(headers={"Retry-After": str(wait)})

    def failure(self, realm: str, email: str) -> bool:
        """Records a failure (committed immediately). Returns True when this failure triggered the lock."""
        key = self.key(realm, email)
        row = self.repo.get_attempt(key, lock=True)
        now = _now()
        if not row:
            row = LoginAttempt(key=key, failures=0)
            self.repo.add_attempt(row)
        if row.locked_until and now >= row.locked_until:
            row.failures, row.locked_until = 0, None  # lock served; start counting again
        row.failures += 1
        row.last_failure_at = now
        locked = False
        if row.failures >= self.cfg.login_max_failures:
            row.locked_until = now + timedelta(minutes=self.cfg.login_lock_minutes)
            locked = True
        self.repo.commit()
        return locked

    def success(self, realm: str, email: str) -> None:
        row = self.repo.get_attempt(self.key(realm, email))
        if row:
            self.repo.delete(row)
