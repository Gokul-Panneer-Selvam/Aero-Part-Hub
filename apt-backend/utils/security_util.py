"""Authentication dependencies.

Every API call carries `Authorization: Bearer <access token>` (a short-lived JWT, see modules/auth/auth_session_service.py). The token
names a server-side session that is checked on each call, so logout and revoke take effect at once. Because the credential is a header
and not a cookie, there is no CSRF exposure. Routes depend only on `get_customer` / `require_permission(...)`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Request

from clients.db_client import UnitOfWork, get_uow
from utils.permission_util import permissions_for
from utils.exceptions import Forbidden, Unauthorized

REFRESH_COOKIE = "zp_refresh"  # web only: HttpOnly, SameSite=Strict, sent to /auth/refresh only


@dataclass(frozen=True)
class StaffContext:
    id: str
    name: str
    email: str
    roles: list[str]
    permissions: frozenset[str] = field(default_factory=frozenset)
    session_id: str = ""


@dataclass(frozen=True)
class CustomerContext:
    id: str
    email: str
    full_name: str
    session_id: str


@dataclass
class AdminContext:
    """Everything an admin operation needs: who, request metadata (for audit) and the unit of work."""

    staff: StaffContext
    uow: UnitOfWork
    request_id: str
    ip: str | None
    device: str | None


def bearer_token(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    return (auth[7:].strip() or None) if auth.lower().startswith("bearer ") else None


def _resolve(request: Request, uow: UnitOfWork):
    """The live session for the request's access token; None when no token was sent. A bad or expired token raises 401."""
    from modules.auth.auth_session_service import SessionService

    token = bearer_token(request)
    return SessionService(uow.session).resolve(token) if token else None


def _unauthorized() -> Unauthorized:
    return Unauthorized(headers={"WWW-Authenticate": "Bearer"})


def get_optional_customer(request: Request, uow: UnitOfWork = Depends(get_uow)) -> CustomerContext | None:
    from schemas.auth_schema import Customer

    row = _resolve(request, uow)
    if row is None or row.realm != "customer":
        return None
    c = uow.session.get(Customer, row.subject_id)
    if c is None or c.status != "active":
        return None
    return CustomerContext(c.id, c.email, c.full_name, row.id)


def get_customer(ctx: CustomerContext | None = Depends(get_optional_customer)) -> CustomerContext:
    if ctx is None:
        raise _unauthorized()
    return ctx


def get_staff(request: Request, uow: UnitOfWork = Depends(get_uow)) -> StaffContext:
    from sqlalchemy import select

    from schemas.auth_schema import StaffMember, StaffRole

    row = _resolve(request, uow)
    if row is None:
        raise _unauthorized()
    if row.realm != "staff":
        raise Forbidden("Customers cannot access the admin console.")  # FR-026
    staff = uow.session.get(StaffMember, row.subject_id)
    if staff is None or staff.state != "active":
        raise _unauthorized()
    roles = sorted(uow.session.execute(select(StaffRole.role).where(StaffRole.staff_id == staff.id)).scalars())
    now = datetime.now(timezone.utc)
    if staff.last_active_at is None or now - staff.last_active_at > timedelta(seconds=60):
        staff.last_active_at = now
    # permissions are resolved on every request, so a role change applies on the very next call (FR-026)
    return StaffContext(staff.id, staff.full_name, staff.email, roles, permissions_for(roles), row.id)


def require_permission(*permissions: str):
    """Dependency factory: default deny; all listed permissions must be held."""

    def dependency(request: Request, staff: StaffContext = Depends(get_staff), uow: UnitOfWork = Depends(get_uow)) -> AdminContext:
        missing = [p for p in permissions if p not in staff.permissions]
        if missing:
            raise Forbidden("You do not have permission to do this.", details=[{"field": "permission", "code": "REQUIRED", "message": m} for m in missing])
        return AdminContext(
            staff=staff,
            uow=uow,
            request_id=getattr(request.state, "request_id", "unknown"),
            ip=request.client.host if request.client else None,
            device=request.headers.get("user-agent"),
        )

    return dependency
