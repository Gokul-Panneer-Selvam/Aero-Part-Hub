"""DGCA notes on drone listings (FR-077). Each product can carry its own note; a drone with none shows the owner's default notice, so a drone page never goes without one."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from utils.security_util import AdminContext
from modules.audit.audit_service import AuditService
from modules.compliance.compliance_repo import ComplianceRepo
from modules.compliance.compliance_exceptions import UnknownCategory
from modules.compliance.compliance_dto import AdminDgcaOut
from modules.compliance.compliance_dto import AdminDgcaSaveOut

KEY = "compliance"
DEFAULTS: dict[str, Any] = {
    "dgcaCategorySlugs": ["drones"],
    "dgcaDefaultNote": "Drones are regulated by the Directorate General of Civil Aviation (DGCA) under the Drone Rules, 2021. Check the current rules for registration, "
                       "operator permissions, no-fly zones and the weight class of this drone before you fly. AeroPartHub does not give legal advice.",
}


def settings(s: Session) -> dict[str, Any]:
    row = ComplianceRepo(s).get_setting(KEY)
    return {**DEFAULTS, **(row.value if row else {})}


def _drone_roots(s: Session, slugs: list[str]) -> list[str]:
    return ComplianceRepo(s).category_paths(slugs)


def block_for(s: Session, category_path: str, notes: str) -> dict[str, Any]:
    """What the product page shows: `applies` for drone-category items, the product's own note or the default."""
    cfg = settings(s)
    applies = any(category_path.startswith(p) for p in _drone_roots(s, cfg["dgcaCategorySlugs"]))
    own = (notes or "").strip()
    if not applies and not own:
        return {"applies": False, "prominent": False, "notes": "", "source": None}
    return {"applies": applies, "prominent": applies, "notes": own or cfg["dgcaDefaultNote"], "source": "product" if own else "default"}


class AdminComplianceService:
    def __init__(self, ctx: AdminContext) -> None:
        self.ctx = ctx
        self.s = ctx.uow.session
        self.repo = ComplianceRepo(self.s)

    def get(self) -> AdminDgcaOut:
        return AdminDgcaOut.of(AdminDgcaOut.of(settings(self.s)))

    def save(self, slugs: list[str], note: str) -> AdminDgcaSaveOut:
        unknown = [x for x in slugs if not self.repo.category_exists(x)]
        if unknown:
            raise UnknownCategory(details=[{"field": "dgcaCategorySlugs", "code": "NOT_FOUND", "message": ", ".join(unknown)}])
        before = settings(self.s)
        value = {"dgcaCategorySlugs": slugs, "dgcaDefaultNote": note.strip()}
        row = self.repo.get_setting(KEY)
        if row:
            row.value = value
        else:
            self.repo.add_setting(KEY, value)
        self.repo.flush()
        AuditService(self.s).record(self.ctx, module="compliance", action="dgca_settings.updated", entity_type="settings", entity_id=KEY, before=before, after=value)
        return AdminDgcaSaveOut.of(AdminDgcaSaveOut.of(settings(self.s)))

    def gaps(self) -> list[dict[str, Any]]:
        """Drone-category products still without their own DGCA note (they show the default notice)."""
        roots = _drone_roots(self.s, settings(self.s)["dgcaCategorySlugs"])
        if not roots:
            return []
        rows = self.repo.products_without_notes(roots)
        return [{"productId": r.id, "sku": r.sku, "name": r.name, "publication": r.publication} for r in rows]
