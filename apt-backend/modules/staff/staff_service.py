"""Staff & Roles (FR-081, FR-085): invite, roles, deactivate/reactivate, resend, reset password. Owner/Admin only."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from utils.permission_util import INVENTORY_MANAGER, ORDER_MANAGER, OWNER_ADMIN, SUPPORT
from utils.security_util import AdminContext
from schemas.auth_schema import StaffMember
from modules.audit.audit_service import AuditService
from modules.auth.auth_service import StaffAuthService, norm_email
from modules.auth.auth_session_service import SessionService
from modules.auth.auth_token_service import AuthTokenService
from modules.catalogue.catalogue_admin_service import check_version
from modules.staff.staff_repo import StaffRepo
from modules.staff.staff_exceptions import CannotDeactivateSelf, InvalidRoles, InvalidStaffEmail, InvalidState, LastOwner, NotActive, NotInvited, StaffNotFound
from utils.exceptions import EmailTaken, ValidationFailed

ROLES = (OWNER_ADMIN, INVENTORY_MANAGER, ORDER_MANAGER, SUPPORT)

# State machine: invited -> active <-> deactivated ; invited -> deactivated
TRANSITIONS = {"invited": {"deactivated"}, "active": {"deactivated"}, "deactivated": {"active", "invited"}}


def assert_transition(src: str, dst: str) -> None:
    if dst not in TRANSITIONS.get(src, set()):
        raise InvalidState(f"A {src} staff account cannot become {dst}.")


def validate_roles(roles: list[str]) -> list[str]:
    unique = list(dict.fromkeys(roles))
    bad = [r for r in unique if r not in ROLES]
    if not unique or bad:
        raise InvalidRoles(details=[{"field": "roles", "code": "INVALID", "message": r} for r in (bad or ["at least one role is required"])])
    if OWNER_ADMIN in unique and len(unique) > 1:
        raise InvalidRoles("Owner/Admin is a standalone role and cannot be combined with others.", details=[{"field": "roles", "code": "OWNER_STANDALONE", "message": "Owner/Admin already includes every permission."}])
    return sorted(unique)


class StaffAdminService:
    def __init__(self, ctx: AdminContext) -> None:
        self.ctx = ctx
        self.s: Session = ctx.uow.session
        self.repo = StaffRepo(self.s)
        self.cfg = AppConfig.get()
        self.audit = AuditService(self.s)
        self.auth = StaffAuthService(ctx.uow)
        self.sessions = SessionService(self.s)
        self.tokens = AuthTokenService(self.s)

    # ── views ──
    def _view(self, st: StaffMember) -> dict[str, Any]:
        return {
            "id": st.id, "fullName": st.full_name, "email": st.email, "roles": self.repo.roles_of(st.id), "state": st.state,
            "invitedAt": st.invited_at, "invitedBy": st.invited_by, "passwordSetAt": st.password_set_at, "lastLoginAt": st.last_login_at,
            "lastActiveAt": st.last_active_at, "version": st.version,
            "setupLinkPending": self.repo.has_pending_setup_link(st.id, datetime.now(timezone.utc)),
        }

    def _get(self, staff_id: str) -> StaffMember:
        st = self.repo.get(staff_id)
        if not st:
            raise StaffNotFound()
        return st

    def _active_owner_count(self, excluding: str | None = None) -> int:
        return self.repo.active_owner_count(OWNER_ADMIN, excluding)

    def _send_invite(self, st: StaffMember) -> None:
        raw = self.tokens.issue(kind="staff_setup", realm="staff", email=st.email, subject_id=st.id)
        self.auth.notify.enqueue_email(
            "staff_invite", st.email,
            {"name": st.full_name.split(" ")[0], "email": st.email, "roles": self.repo.roles_of(st.id), "invitedBy": self.ctx.staff.name, "url": f"{self.cfg.admin_base_url.rstrip('/')}/setup-password?token={raw}"},
        )

    # ── queries ──
    def list(self, state: str | None, role: str | None, q: str | None) -> list[dict]:
        return [self._view(st) for st in self.repo.search(state, role, q)]

    def get(self, staff_id: str) -> dict:
        return self._view(self._get(staff_id))

    # ── commands ──
    def invite(self, full_name: str, email: str, roles: list[str]) -> dict:
        email = norm_email(email)
        domain = email.rsplit("@", 1)[-1]
        if domain not in [d.lower() for d in self.cfg.staff_email_domains]:
            raise InvalidStaffEmail(details=[{"field": "email", "code": "COMPANY_EMAIL_REQUIRED", "message": f"Allowed domain(s): {', '.join(self.cfg.staff_email_domains)}"}])
        roles = validate_roles(roles)
        if self.auth.by_email(email):
            raise EmailTaken("A staff member with this email already exists.", details=[{"field": "email", "code": "TAKEN", "message": "Email already registered."}])
        st = StaffMember(id=new_id("staff"), full_name=" ".join(full_name.split())[:100], email=email, state="invited", invited_by=self.ctx.staff.id, invited_at=datetime.now(timezone.utc))
        self.repo.add_member(st)  # a duplicate email becomes StaffEmailTaken in the app-level handler
        self.repo.add_roles(st.id, roles)
        self._send_invite(st)
        self.audit.record(self.ctx, module="staff", action="staff.invited", entity_type="staff", entity_id=st.id, entity_ref=st.email, after={"roles": roles, "state": st.state})
        return self._view(st)

    def resend_invitation(self, staff_id: str) -> None:
        st = self._get(staff_id)
        if st.state != "invited":
            raise NotInvited()
        self._send_invite(st)
        self.audit.record(self.ctx, module="staff", action="staff.invitation_resent", entity_type="staff", entity_id=st.id, entity_ref=st.email)

    def update(self, staff_id: str, full_name: str | None, roles: list[str] | None, if_match: str | None) -> dict:
        st = self._get(staff_id)
        check_version(if_match, st.version)
        before = {"fullName": st.full_name, "roles": self.repo.roles_of(st.id)}
        if full_name is not None:
            name = " ".join(full_name.split())
            if len(name) < 2:
                raise ValidationFailed("Full name is required.", details=[{"field": "fullName", "code": "REQUIRED", "message": "Enter a name."}])
            st.full_name = name[:100]
        if roles is not None:
            new = validate_roles(roles)
            if OWNER_ADMIN in before["roles"] and OWNER_ADMIN not in new and st.state == "active" and self._active_owner_count(excluding=st.id) == 0:
                raise LastOwner()
            current = set(before["roles"])
            for r in current - set(new):  # roles are added/removed individually (FR-085)
                self.repo.remove_role(st.id, r)
            self.repo.add_roles(st.id, sorted(set(new) - current))
        st.version += 1
        self.repo.flush()
        after = {"fullName": st.full_name, "roles": self.repo.roles_of(st.id)}
        self.audit.record(self.ctx, module="staff", action="staff.roles_changed" if before["roles"] != after["roles"] else "staff.updated", entity_type="staff", entity_id=st.id, entity_ref=st.email, before=before, after=after)
        return self._view(st)  # permissions are resolved per request, so the change applies on the staff member's next call

    def deactivate(self, staff_id: str) -> dict:
        st = self._get(staff_id)
        if st.id == self.ctx.staff.id:
            raise CannotDeactivateSelf()
        assert_transition(st.state, "deactivated")
        if st.state == "active" and OWNER_ADMIN in self.repo.roles_of(st.id) and self._active_owner_count(excluding=st.id) == 0:
            raise LastOwner()
        before = st.state
        st.state, st.version = "deactivated", st.version + 1
        self.sessions.revoke_all("staff", st.id)
        self.audit.record(self.ctx, module="staff", action="staff.deactivated", entity_type="staff", entity_id=st.id, entity_ref=st.email, before={"state": before}, after={"state": st.state})
        return self._view(st)

    def activate(self, staff_id: str) -> dict:
        st = self._get(staff_id)
        target = "active" if st.password_set_at else "invited"
        assert_transition(st.state, target)
        st.state, st.version = target, st.version + 1
        if target == "invited":
            self.repo.flush()
            self._send_invite(st)
        self.audit.record(self.ctx, module="staff", action="staff.activated", entity_type="staff", entity_id=st.id, entity_ref=st.email, before={"state": "deactivated"}, after={"state": st.state})
        return self._view(st)

    def reset_password(self, staff_id: str) -> None:
        st = self._get(staff_id)
        if st.state != "active":
            raise NotActive()
        self.auth.send_reset_link(st, template="staff_password_reset")
        self.audit.record(self.ctx, module="staff", action="staff.password_reset_requested", entity_type="staff", entity_id=st.id, entity_ref=st.email)
