"""Hero and homepage-category drafts (FR-002). Draft → apply publishes a new immutable version.

Publishing ("apply") is gated by an email OTP sent to the acting staff member (requirements §storefront): request a code
with `request_apply_otp`, then `apply` with the challenge id + code. The OTP is bound to the staff member, the content type and
the exact draft version, so editing the draft after requesting a code invalidates it.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from utils.id_util import new_id
from utils.security_util import AdminContext
from schemas.catalogue_schema import StorefrontVersion
from modules.audit.audit_service import AuditService
from modules.auth.auth_otp_service import OtpService, challenge_view
from modules.notification.notification_service import NotificationService
from modules.storefront.storefront_repo import StorefrontRepo
from modules.storefront.storefront_exceptions import DraftChanged, DraftVersionMismatch, InvalidContent, UnknownStorefrontType
from utils.exceptions import NoDraft, OtpInvalid
from modules.catalogue.catalogue_dto import GetDraftOut
from modules.catalogue.catalogue_dto import SaveDraftOut
from modules.catalogue.catalogue_dto import RequestApplyOut
from modules.catalogue.catalogue_dto import ApplyDraftOut

TYPES = ("hero", "home_categories")


def content_hash(content: Any) -> str:
    import hashlib
    import json

    return hashlib.sha256(json.dumps(content, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
DEST_TYPES = {"all", "deals", "category", "product", "url"}


def validate_hero(session: Session, content: Any) -> None:
    errs: list[dict] = []
    if not isinstance(content, dict) or not isinstance(content.get("cards"), list):
        raise InvalidContent()
    if len(content["cards"]) > 5:
        errs.append({"field": "cards", "code": "MAX_5", "message": "At most 5 hero cards."})
    for i, c in enumerate(content["cards"]):
        if not str(c.get("headline", "")).strip():
            errs.append({"field": f"cards.{i}.headline", "code": "REQUIRED", "message": "Headline is required."})
        dest = c.get("destination") or {}
        if dest.get("type") not in DEST_TYPES:
            errs.append({"field": f"cards.{i}.destination.type", "code": "INVALID", "message": f"One of {sorted(DEST_TYPES)}."})
        elif dest["type"] == "category" and not StorefrontRepo(session).visible_category_slug_exists(dest.get("value")):
            errs.append({"field": f"cards.{i}.destination.value", "code": "NOT_FOUND", "message": "Category does not exist or is hidden."})
        elif dest["type"] == "product" and not StorefrontRepo(session).on_sale_product_exists(dest.get("value")):
            errs.append({"field": f"cards.{i}.destination.value", "code": "NOT_FOUND", "message": "Product is not on sale."})
    if errs:
        raise InvalidContent("The hero content is not valid.", details=errs)


def validate_tiles(session: Session, content: Any) -> None:
    if not isinstance(content, list):
        raise InvalidContent("Homepage categories must be a list of tiles.")
    errs: list[dict] = []
    seen: set[str] = set()
    for i, t in enumerate(content):
        cid = t.get("categoryId")
        if not StorefrontRepo(session).visible_category_id_exists(cid):
            errs.append({"field": f"{i}.categoryId", "code": "NOT_FOUND", "message": "Category does not exist or is hidden."})
        if cid in seen:
            errs.append({"field": f"{i}.categoryId", "code": "DUPLICATE", "message": "Category appears twice."})
        seen.add(cid)
    if errs:
        raise InvalidContent("The homepage categories are not valid.", details=errs)


class StorefrontAdminService:
    def __init__(self, ctx: AdminContext) -> None:
        self.ctx = ctx
        self.s: Session = ctx.uow.session
        self.repo = StorefrontRepo(self.s)
        self.audit = AuditService(self.s)

    def _type(self, type_: str) -> str:
        if type_ not in TYPES:
            raise UnknownStorefrontType()
        return type_

    def _active(self, type_: str) -> StorefrontVersion | None:
        return self.repo.active_version(type_)

    def _draft(self, type_: str) -> StorefrontVersion | None:
        return self.repo.draft_version(type_)

    def _next_version(self, type_: str) -> int:
        return self.repo.next_version(type_)

    def _out(self, type_: str, draft: StorefrontVersion) -> dict:
        active = self._active(type_)
        return {
            "type": type_, "version": draft.version, "content": draft.content, "editedBy": draft.edited_by, "updatedAt": draft.updated_at,
            "activeVersion": active.version if active else None, "differsFromActive": (active.content != draft.content) if active else True,
        }

    def get_draft(self, type_: str) -> GetDraftOut:
        type_ = self._type(type_)
        draft = self._draft(type_)
        if not draft:
            active = self._active(type_)
            content = active.content if active else ({"sectionTemplate": "classic", "cards": []} if type_ == "hero" else [])
            draft = StorefrontVersion(id=new_id("storefront"), type=type_, version=self._next_version(type_), state="draft", content=content, edited_by=self.ctx.staff.id)
            self.repo.add_version(draft)
        return GetDraftOut.of(self._out(type_, draft))

    def save_draft(self, type_: str, content: Any, expected_version: int | None) -> SaveDraftOut:
        type_ = self._type(type_)
        (validate_hero if type_ == "hero" else validate_tiles)(self.s, content)
        draft = self._draft(type_)
        if draft and expected_version is not None and draft.version != expected_version:
            raise DraftVersionMismatch()
        if not draft:
            draft = StorefrontVersion(id=new_id("storefront"), type=type_, version=self._next_version(type_), state="draft", content=content, edited_by=self.ctx.staff.id)
            self.repo.add_version(draft)
        else:
            draft.content, draft.edited_by = content, self.ctx.staff.id
            draft.updated_at = datetime.now(timezone.utc)
        self.repo.flush()
        self.audit.record(self.ctx, module="storefront", action="draft.saved", entity_type="storefront", entity_id=type_, entity_ref=f"v{draft.version}", after={"version": draft.version})
        return SaveDraftOut.of(self._out(type_, draft))

    def discard_draft(self, type_: str) -> None:
        type_ = self._type(type_)
        draft = self._draft(type_)
        if draft:
            self.repo.delete_version(draft)
            self.audit.record(self.ctx, module="storefront", action="draft.discarded", entity_type="storefront", entity_id=type_, entity_ref=f"v{draft.version}")

    def request_apply_otp(self, type_: str) -> RequestApplyOut:
        type_ = self._type(type_)
        draft = self._draft(type_)
        if not draft:
            raise NoDraft()
        staff = self.repo.get_staff(self.ctx.staff.id)
        ch = OtpService(self.s, NotificationService(self.s, self.ctx.uow)).issue(
            purpose="storefront_apply", realm="staff", email=staff.email, subject_id=staff.id, payload={"type": type_, "draftVersion": draft.version, "contentHash": content_hash(draft.content)}
        )
        self.audit.record(self.ctx, module="storefront", action="apply.otp_requested", entity_type="storefront", entity_id=type_, entity_ref=f"v{draft.version}")
        return RequestApplyOut.of({"challenge": challenge_view(ch), "draftVersion": draft.version})

    def apply(self, type_: str, expected_draft_version: int, challenge_id: str, code: str) -> ApplyDraftOut:
        type_ = self._type(type_)
        draft = self._draft(type_)
        if not draft:
            raise NoDraft()
        if draft.version != expected_draft_version:
            raise DraftChanged()
        ch = OtpService(self.s, NotificationService(self.s, self.ctx.uow)).verify(challenge_id, code, purposes={"storefront_apply"})
        payload = ch.payload or {}
        if ch.subject_id != self.ctx.staff.id or payload.get("type") != type_:
            raise OtpInvalid()
        if payload.get("draftVersion") != draft.version or payload.get("contentHash") != content_hash(draft.content):
            raise DraftChanged("The draft was edited after the code was requested. Request a new code.")  # the OTP authorises exactly what was reviewed
        (validate_hero if type_ == "hero" else validate_tiles)(self.s, draft.content)
        active = self._active(type_)
        if active:
            active.state = "archived"
            self.repo.flush()
        draft.state, draft.applied_by, draft.applied_at = "active", self.ctx.staff.id, datetime.now(timezone.utc)
        self.repo.flush()
        self.audit.record(self.ctx, module="storefront", action="draft.applied", entity_type="storefront", entity_id=type_, entity_ref=f"v{draft.version}", before={"activeVersion": active.version if active else None}, after={"activeVersion": draft.version})
        return ApplyDraftOut.of({"activeVersion": draft.version, "type": type_})

    def versions(self, type_: str) -> list[dict]:
        type_ = self._type(type_)
        rows = self.repo.versions(type_)
        return [{"version": r.version, "state": r.state, "appliedBy": r.applied_by, "appliedAt": r.applied_at, "updatedAt": r.updated_at} for r in rows]


