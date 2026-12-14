"""Database access for sign-in (ORM): customers, staff, link tokens, sessions, OTP challenges, login throttling and social identities."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from schemas.auth_schema import AuthSession, AuthToken, Customer, LoginAttempt, OAuthIdentity, OtpChallenge, StaffMember, StaffRole


class AuthRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def flush(self) -> None:
        self.s.flush()

    def commit(self) -> None:
        """Persist now: failure counters must survive the error the request is about to raise."""
        self.s.commit()

    # ── customers and staff ──
    def get_customer(self, customer_id: str) -> Customer | None:
        return self.s.get(Customer, customer_id)

    def customer_by_email(self, email: str) -> Customer | None:
        return self.s.execute(select(Customer).where(func.lower(Customer.email) == email)).scalar_one_or_none()

    def add_customer(self, customer: Customer) -> Customer:
        """Insert and flush; raises IntegrityError when the email is already registered."""
        self.s.add(customer)
        self.s.flush()
        return customer

    def get_staff(self, staff_id: str) -> StaffMember | None:
        return self.s.get(StaffMember, staff_id)

    def staff_by_email(self, email: str) -> StaffMember | None:
        return self.s.execute(select(StaffMember).where(func.lower(StaffMember.email) == email)).scalar_one_or_none()

    def staff_roles(self, staff_id: str) -> list[str]:
        return sorted(self.s.execute(select(StaffRole.role).where(StaffRole.staff_id == staff_id)).scalars())

    # ── social identities ──
    def get_identity(self, provider: str, subject: str) -> OAuthIdentity | None:
        return self.s.get(OAuthIdentity, (provider, subject))

    def add_identity(self, identity: OAuthIdentity) -> None:
        self.s.add(identity)

    # ── link tokens ──
    def invalidate_unused_tokens(self, kind: str, realm: str, email: str, now: datetime) -> None:
        self.s.execute(update(AuthToken).where(AuthToken.kind == kind, AuthToken.realm == realm, AuthToken.email == email, AuthToken.used_at.is_(None)).values(used_at=now))

    def add_token(self, token: AuthToken) -> None:
        self.s.add(token)
        self.s.flush()

    def token_by_hash(self, token_hash: str, lock: bool = False) -> AuthToken | None:
        stmt = select(AuthToken).where(AuthToken.token_hash == token_hash)
        return self.s.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()

    # ── sessions ──
    def add_session(self, row: AuthSession) -> None:
        self.s.add(row)
        self.s.flush()

    def session_by_hash(self, token_hash: str) -> AuthSession | None:
        return self.s.execute(select(AuthSession).where(AuthSession.token_hash == token_hash)).scalar_one_or_none()

    def session_by_id(self, session_id: str) -> AuthSession | None:
        return self.s.get(AuthSession, session_id)

    def session_by_previous_hash(self, token_hash: str) -> AuthSession | None:
        return self.s.execute(select(AuthSession).where(AuthSession.previous_token_hash == token_hash)).scalar_one_or_none()

    def revoke_session(self, session_id: str, subject_id: str | None, now: datetime) -> bool:
        stmt = update(AuthSession).where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None))
        if subject_id:
            stmt = stmt.where(AuthSession.subject_id == subject_id)
        return bool(self.s.execute(stmt.values(revoked_at=now)).rowcount)

    def revoke_all_sessions(self, realm: str, subject_id: str, except_session_id: str | None, now: datetime) -> int:
        stmt = update(AuthSession).where(AuthSession.realm == realm, AuthSession.subject_id == subject_id, AuthSession.revoked_at.is_(None))
        if except_session_id:
            stmt = stmt.where(AuthSession.id != except_session_id)
        return self.s.execute(stmt.values(revoked_at=now)).rowcount

    def active_sessions(self, realm: str, subject_id: str, now: datetime) -> list[AuthSession]:
        stmt = (
            select(AuthSession).where(AuthSession.realm == realm, AuthSession.subject_id == subject_id, AuthSession.revoked_at.is_(None), AuthSession.expires_at > now, AuthSession.absolute_expires_at > now)
            .order_by(AuthSession.last_seen_at.desc())
        )
        return list(self.s.execute(stmt).scalars())

    # ── OTP challenges ──
    def challenges_since(self, email: str, since: datetime) -> int:
        return self.s.execute(select(func.count()).select_from(OtpChallenge).where(OtpChallenge.email == email, OtpChallenge.created_at > since)).scalar_one()

    def add_challenge(self, challenge: OtpChallenge) -> None:
        self.s.add(challenge)
        self.s.flush()

    def get_challenge(self, challenge_id: str, lock: bool = False) -> OtpChallenge | None:
        return self.s.get(OtpChallenge, challenge_id, with_for_update=lock)

    # ── login throttling ──
    def get_attempt(self, key: str, lock: bool = False) -> LoginAttempt | None:
        return self.s.get(LoginAttempt, key, with_for_update=lock)

    def add_attempt(self, attempt: LoginAttempt) -> None:
        self.s.add(attempt)

    def delete(self, row: object) -> None:
        self.s.delete(row)
