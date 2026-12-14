"""Staff request and response models."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from dto.base_dto import CamelModel, StrictModel
from pydantic import EmailStr


# ───────────── request models ─────────────
class StaffInvite(StrictModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    roles: list[str] = Field(min_length=1)


class StaffPatch(StrictModel):
    full_name: str | None = Field(default=None, max_length=100)
    roles: list[str] | None = None


# ───────────── generated response models ─────────────
class ActivateOut(CamelModel):
    id: str
    full_name: str
    email: str
    roles: list[str]
    state: str
    invited_at: str
    invited_by: str
    password_set_at: str | None = None
    last_login_at: str | None = None
    last_active_at: str | None = None
    version: int
    setup_link_pending: bool


class DeactivateOut(CamelModel):
    id: str
    full_name: str
    email: str
    roles: list[str]
    state: str
    invited_at: str
    invited_by: str
    password_set_at: str | None = None
    last_login_at: str | None = None
    last_active_at: str | None = None
    version: int
    setup_link_pending: bool


class GetAuditOut(CamelModel):
    id: str
    at: str
    actor: GetAuditOutActor
    role_at_time: list[str]
    module: str
    action: str
    entity: GetAuditOutEntity
    outcome: str
    before: GetAuditOutBefore
    after: GetAuditOutAfter
    request_id: str
    ip: str
    device: str


class GetAuditOutActor(CamelModel):
    id: str
    name: str


class GetAuditOutEntity(CamelModel):
    type: str
    id: str
    reference: str


class GetAuditOutBefore(CamelModel):
    roles: list[str]
    full_name: str


class GetAuditOutAfter(CamelModel):
    roles: list[str]
    full_name: str


class GetStaffMemberOut(CamelModel):
    id: str
    full_name: str
    email: str
    roles: list[str]
    state: str
    invited_at: str
    invited_by: str
    password_set_at: str
    last_login_at: str
    last_active_at: str
    version: int
    setup_link_pending: bool


class InviteOut(CamelModel):
    id: str
    full_name: str
    email: str
    roles: list[str]
    state: str
    invited_at: str
    invited_by: str
    password_set_at: Any = None
    last_login_at: Any = None
    last_active_at: Any = None
    version: int
    setup_link_pending: bool


class ListStaffOut(CamelModel):
    data: list[ListStaffOutDataItem]


class ListStaffOutDataItem(CamelModel):
    id: str
    full_name: str
    email: str
    roles: list[str]
    state: str
    invited_at: str
    invited_by: str | None = None
    password_set_at: str | None = None
    last_login_at: str | None = None
    last_active_at: str | None = None
    version: int
    setup_link_pending: bool


class PatchStaffOut(CamelModel):
    id: str
    full_name: str
    email: str
    roles: list[str]
    state: str
    invited_at: str
    invited_by: str
    password_set_at: str
    last_login_at: str
    last_active_at: str
    version: int
    setup_link_pending: bool


class SearchAuditOut(CamelModel):
    data: list[SearchAuditOutDataItem]
    page: SearchAuditOutPage


class SearchAuditOutDataItem(CamelModel):
    id: str
    at: str
    actor: SearchAuditOutDataItemActor | None = None
    role_at_time: list[str]
    module: str
    action: str
    entity: SearchAuditOutDataItemEntity
    outcome: str
    before: dict[str, Any] | None = None  # free-form: whatever the audited change recorded
    after: dict[str, Any] | None = None
    request_id: str | None = None
    ip: str | None = None
    device: str | None = None


class SearchAuditOutDataItemActor(CamelModel):
    id: str | None = None
    name: str | None = None


class SearchAuditOutDataItemEntity(CamelModel):
    type: str | None = None
    id: str | None = None
    reference: str | None = None


class SearchAuditOutPage(CamelModel):
    limit: int
    next_cursor: Any = None
    has_more: bool
