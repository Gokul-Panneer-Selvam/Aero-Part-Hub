"""One-time passwords (FR-019): 6 digits, 5-minute expiry, resend after 30 s, 3 wrong attempts → 60 s cooldown.

Failure counters are committed *before* the error is raised (the request transaction would otherwise roll them back).
Only an HMAC of the code is stored.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from schemas.auth_schema import OtpChallenge
from modules.auth.auth_repo import AuthRepo
from modules.notification.notification_service import NotificationService
from modules.auth.auth_exceptions import OtpCooldown, OtpExpired, OtpLocked
from utils.exceptions import OtpInvalid
from modules.auth.auth_exceptions import OtpRateLimited, OtpResendTooSoon
from utils.exceptions import AppException

OTP_TTL = timedelta(minutes=5)
RESEND_AFTER = timedelta(seconds=30)
COOLDOWN = timedelta(seconds=60)
MAX_ATTEMPTS = 3
MAX_TOTAL_FAILURES = 9
MAX_RESENDS = 5
MAX_CHALLENGES_PER_HOUR = 6


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(challenge_id: str, code: str) -> str:
    return hmac.new(AppConfig.get().otp_pepper.encode(), f"{challenge_id}:{code}".encode(), hashlib.sha256).hexdigest()


def _code() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def challenge_view(ch: OtpChallenge) -> dict[str, Any]:
    local, _, domain = ch.email.partition("@")
    return {
        "challengeId": ch.id,
        "channel": "email",
        "maskedRecipient": f"{local[:1]}{'*' * max(len(local) - 1, 2)}@{domain}",
        "expiresAt": ch.expires_at,
        "resendAvailableAt": ch.resend_available_at,
    }


def _fail(session: Session, error: AppException) -> AppException:
    AuthRepo(session).commit()  # persist counters even though the request is about to fail
    return error


class OtpService:
    def __init__(self, session: Session, notifications: NotificationService) -> None:
        self.s = session
        self.repo = AuthRepo(session)
        self.notify = notifications

    def issue(self, *, purpose: str, realm: str, email: str, subject_id: str | None = None, payload: dict | None = None, send: bool = True) -> OtpChallenge:
        email = email.lower()
        recent = self.repo.challenges_since(email, _now() - timedelta(hours=1))
        if recent >= MAX_CHALLENGES_PER_HOUR:
            raise _fail(self.s, OtpRateLimited(headers={"Retry-After": "3600"}))
        cid = new_id("otp")
        code = _code()
        ch = OtpChallenge(
            id=cid, purpose=purpose, realm=realm, subject_id=subject_id, email=email, code_hash=_hash(cid, code), payload=payload,
            expires_at=_now() + OTP_TTL, resend_available_at=_now() + RESEND_AFTER, decoy=not send,
        )
        self.repo.add_challenge(ch)
        if send:
            self.notify.enqueue_email("otp", email, {"code": code, "purpose": purpose, "expiresInMinutes": 5})
        return ch

    def resend(self, challenge_id: str, *, purposes: set[str] | None = None) -> OtpChallenge:
        ch = self.repo.get_challenge(challenge_id, lock=True)
        if not ch or ch.consumed_at or (purposes and ch.purpose not in purposes):
            raise OtpInvalid("This code request is no longer valid. Start again.")
        now = _now()
        if now < ch.resend_available_at:
            wait = max(1, int((ch.resend_available_at - now).total_seconds()))
            raise _fail(self.s, OtpResendTooSoon(f"You can request a new code in {wait} seconds.", headers={"Retry-After": str(wait)}))
        if ch.resend_count >= MAX_RESENDS:
            raise _fail(self.s, OtpRateLimited("Too many codes requested. Please start again later.", headers={"Retry-After": "3600"}))
        code = _code()
        ch.code_hash, ch.expires_at, ch.resend_available_at = _hash(ch.id, code), now + OTP_TTL, now + RESEND_AFTER
        ch.resend_count += 1
        ch.attempts = 0
        ch.cooldown_until = None
        if not ch.decoy:
            self.notify.enqueue_email("otp", ch.email, {"code": code, "purpose": ch.purpose, "expiresInMinutes": 5})
        self.repo.flush()
        return ch

    def verify(self, challenge_id: str, code: str, *, purposes: set[str] | None = None) -> OtpChallenge:
        invalid = OtpInvalid()
        ch = self.repo.get_challenge(challenge_id, lock=True)
        if not ch or ch.consumed_at or (purposes and ch.purpose not in purposes):
            raise invalid
        now = _now()
        if ch.cooldown_until and now < ch.cooldown_until:
            wait = max(1, int((ch.cooldown_until - now).total_seconds()))
            raise OtpCooldown(f"Too many incorrect attempts. Try again in {wait} seconds.", headers={"Retry-After": str(wait)}, details=[{"field": "code", "code": "COOLDOWN", "message": str(wait)}])
        if now > ch.expires_at:
            raise OtpExpired()
        if ch.total_failures >= MAX_TOTAL_FAILURES:
            raise OtpLocked()
        if ch.decoy or not hmac.compare_digest(ch.code_hash, _hash(ch.id, code.strip())):
            ch.attempts += 1
            ch.total_failures += 1
            remaining = MAX_ATTEMPTS - ch.attempts
            if ch.attempts >= MAX_ATTEMPTS:
                ch.cooldown_until, ch.attempts, remaining = now + COOLDOWN, 0, 0
            raise _fail(self.s, OtpInvalid(details=[{"field": "code", "code": "attemptsRemaining", "message": str(remaining)}] + ([{"field": "code", "code": "cooldownSeconds", "message": "60"}] if remaining == 0 else [])))
        ch.consumed_at = now
        self.repo.flush()
        return ch
