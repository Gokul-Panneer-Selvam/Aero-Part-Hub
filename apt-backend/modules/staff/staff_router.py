"""Admin: staff & roles, staff activity (audit), customer directory. Owner/Admin only (see permissions matrix)."""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.security_util import AdminContext, require_permission
from schemas.catalogue_schema import AuditEvent
from modules.audit.audit_service import AuditService
from modules.staff.staff_service import StaffAdminService
from utils.route_util import TypedRoute
from modules.staff.staff_dto import ActivateOut, DeactivateOut, GetAuditOut, GetStaffMemberOut, InviteOut, ListStaffOut, PatchStaffOut, SearchAuditOut
from modules.staff.staff_dto import StaffInvite, StaffPatch
from modules.staff.staff_exceptions import AuditEventNotFound, InvalidDate

router = APIRouter(route_class=TypedRoute, prefix="/admin")
Role = Literal["owner_admin", "inventory_manager", "order_manager", "support"]


def _json(data: Any, status: int = 200, etag: int | None = None) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    if etag is not None:
        resp.headers["ETag"] = f'"{etag}"'
    return resp


# ───────────── staff ─────────────
@router.get("/staff", tags=["Admin Staff"], response_model=ListStaffOut)
def list_staff(state: Literal["invited", "active", "deactivated"] | None = None, role: Role | None = None, q: str | None = None, ctx: AdminContext = Depends(require_permission("staff.manage"))):
    return _json({"data": StaffAdminService(ctx).list(state, role, q)})


@router.get("/staff/{staff_id}", tags=["Admin Staff"], response_model=GetStaffMemberOut)
def get_staff_member(staff_id: str, ctx: AdminContext = Depends(require_permission("staff.manage"))):
    v = StaffAdminService(ctx).get(staff_id)
    return _json(v, etag=v["version"])


@router.post("/staff/invitations", tags=["Admin Staff"], status_code=201, summary="Invite a staff member (welcome email with a 72-hour set-password link)", response_model=InviteOut)
def invite(dto: StaffInvite, ctx: AdminContext = Depends(require_permission("staff.manage"))):
    v = StaffAdminService(ctx).invite(dto.full_name, dto.email, dto.roles)
    return _json(v, 201, v["version"])


@router.post("/staff/{staff_id}/resend-invitation", tags=["Admin Staff"], status_code=204)
def resend(staff_id: str, ctx: AdminContext = Depends(require_permission("staff.manage"))):
    StaffAdminService(ctx).resend_invitation(staff_id)
    return Response(status_code=204)


@router.patch("/staff/{staff_id}", tags=["Admin Staff"], summary="Rename / change roles (each role added or removed independently)", response_model=PatchStaffOut)
def patch_staff(staff_id: str, dto: StaffPatch, if_match: str | None = Header(default=None), ctx: AdminContext = Depends(require_permission("staff.manage"))):
    v = StaffAdminService(ctx).update(staff_id, dto.full_name, dto.roles, if_match)
    return _json(v, etag=v["version"])


@router.post("/staff/{staff_id}/deactivate", tags=["Admin Staff"], summary="Deactivate (signs the person out everywhere)", response_model=DeactivateOut)
def deactivate(staff_id: str, ctx: AdminContext = Depends(require_permission("staff.manage"))):
    v = StaffAdminService(ctx).deactivate(staff_id)
    return _json(v, etag=v["version"])


@router.post("/staff/{staff_id}/activate", tags=["Admin Staff"], response_model=ActivateOut)
def activate(staff_id: str, ctx: AdminContext = Depends(require_permission("staff.manage"))):
    v = StaffAdminService(ctx).activate(staff_id)
    return _json(v, etag=v["version"])


@router.post("/staff/{staff_id}/reset-password", tags=["Admin Staff"], status_code=204, summary="Email the staff member a password-reset link")
def reset_password(staff_id: str, ctx: AdminContext = Depends(require_permission("staff.manage"))):
    StaffAdminService(ctx).reset_password(staff_id)
    return Response(status_code=204)


# ───────────── staff activity (audit log) ─────────────
def _audit_view(e: AuditEvent) -> dict[str, Any]:
    return {
        "id": e.id, "at": e.at, "actor": {"id": e.actor_id, "name": e.actor_name}, "roleAtTime": [r for r in (e.actor_roles or "").split(",") if r],
        "module": e.module, "action": e.action, "entity": {"type": e.entity_type, "id": e.entity_id, "reference": e.entity_ref}, "outcome": e.outcome,
        "before": e.before, "after": e.after, "requestId": e.request_id, "ip": e.ip, "device": e.device,
    }


@router.get("/audit", tags=["Admin Audit"], summary="Staff activity: every staff/role change and security event", response_model=SearchAuditOut)
def search_audit(
    request: Request, actor: str | None = None, module: str | None = None, action: str | None = None, entityType: str | None = None, entityId: str | None = None,
    outcome: Literal["success", "failed"] | None = None, q: str | None = None, limit: int | None = None, cursor: str | None = None,
    ctx: AdminContext = Depends(require_permission("staff_activity.read")),
):
    qp = request.query_params
    equals = {"actor_id": actor, "module": module, "action": action, "entity_type": entityType, "entity_id": entityId, "outcome": outcome}
    bounds: dict[str, datetime | None] = {"from": None, "to": None}
    for key in bounds:
        if qp.get(key):
            try:
                d = datetime.fromisoformat(qp[key]).date()
            except ValueError:
                raise InvalidDate(f"'{key}' must be a date (YYYY-MM-DD).")
            bounds[key] = datetime.combine(d if key == "from" else d + timedelta(days=1), time.min, tzinfo=timezone.utc)
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    rows = AuditService(ctx.uow.session).search(equals=equals, since=bounds["from"], until=bounds["to"], text_query=q, limit=lim, offset=off)
    return _json({"data": [_audit_view(r) for r in rows[:lim]], "page": page_info(lim, off, len(rows))})


@router.get("/audit/{event_id}", tags=["Admin Audit"], response_model=GetAuditOut)
def get_audit(event_id: str, ctx: AdminContext = Depends(require_permission("staff_activity.read"))):
    e = AuditService(ctx.uow.session).get(event_id)
    if not e:
        raise AuditEventNotFound()
    return _json(_audit_view(e))
