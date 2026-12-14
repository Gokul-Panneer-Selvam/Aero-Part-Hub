"""Policy pages (FR-078 privacy, FR-079 returns, FR-080 shipping): versioned markdown written by the Owner/Admin, published after legal review.

The wording is the owner's (and their lawyer's) to write. What the shop actually does (replacement window, delivery times, free shipping,
serviceable pincodes, payment methods) is added next to the text as `facts`, read from the live settings, so the page cannot drift away from behaviour."""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from utils.security_util import AdminContext
from schemas.compliance_schema import PolicyVersion
from modules.audit.audit_service import AuditService
from modules.compliance.compliance_repo import ComplianceRepo
from modules.compliance.compliance_starter_data import STARTER
from modules.order.order_invoice_service import IST, ist_today
from modules.compliance.compliance_exceptions import InvalidReviewDate, NoDraftToPublish, PolicyNotFound, PolicyNotPublished, PolicyVersionNotFound
from utils.exceptions import NoDraft
from modules.compliance.compliance_dto import PolicyOut
from modules.compliance.compliance_dto import AdminStarterOut
from modules.compliance.compliance_dto import AdminVersionOut
from modules.compliance.compliance_dto import AdminDraftOut
from modules.compliance.compliance_dto import AdminPublishOut

SLUGS = ("privacy", "returns", "shipping")
TITLES = {"privacy": "Privacy Policy", "returns": "Return Policy", "shipping": "Shipping Policy"}
LINKED_FROM = {"privacy": ["footer", "checkout", "signup"], "returns": ["footer", "product", "checkout"], "shipping": ["footer", "product", "checkout"]}


def _slug(slug: str) -> str:
    if slug not in SLUGS:
        raise PolicyNotFound()
    return slug


def money(paise: int) -> str:
    return f"Rs. {paise / 100:,.0f}"


def facts_for(session: Session, slug: str) -> list[dict[str, str]]:
    """Live behaviour the page must agree with."""
    if slug == "returns":
        days = ComplianceRepo(session).replacement_window_range()
        window = f"{days[0]} days" if days[0] == days[1] else f"{days[0]} to {days[1]} days depending on the product"
        return [
            {"label": "Remedy", "value": "Replacement of a defective or wrong item. AeroPartHub does not refund; a cancelled order is handled as a replacement."},
            {"label": "Window", "value": f"Report the problem within {window} of delivery."},
            {"label": "How", "value": "Raise a replacement request from your order with photos or video as evidence."},
        ]
    if slug == "shipping":
        from clients.shipping_client import ShippingSettingsService

        cfg = ShippingSettingsService(session).get()
        blocked = len(cfg.get("unserviceablePincodePrefixes") or [])
        free = cfg["freeShippingThresholdPaise"]
        return [
            {"label": "Delivery time", "value": f"{cfg['etaDays']['min']} to {cfg['etaDays']['max']} days after dispatch."},
            {"label": "Charges", "value": "Calculated from the parcel weight and your PIN code at checkout." + (f" Free above {money(free)}." if free else "")},
            {"label": "Restricted areas", "value": f"Delivery is not available to {blocked} PIN code area(s) we cannot serve; checkout tells you before you pay." if blocked else "Checkout checks your PIN code before you pay."},
            {"label": "Cash on delivery", "value": "Not available. Pay online at checkout."},
        ]
    return [{"label": "Your rights", "value": "Download your data from your account, or ask us to erase it from your account page. Invoices and order records are kept as the law requires."}]


def public_view(row: PolicyVersion, session: Session) -> dict[str, Any]:
    return {
        "slug": row.slug, "title": row.title, "body": row.body, "version": row.version, "lastUpdated": (row.published_at or row.updated_at).astimezone(IST).date() if (row.published_at or row.updated_at) else None,
        "effectiveOn": row.effective_on, "facts": facts_for(session, row.slug), "url": f"{AppConfig.get().store_base_url.rstrip('/')}/policies/{row.slug}", "linkedFrom": LINKED_FROM[row.slug],
    }


class PublicPolicyService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = ComplianceRepo(session)

    def published(self, slug: str) -> PolicyVersion | None:
        return self.repo.published_policy(_slug(slug))

    def listing(self) -> list[dict[str, Any]]:
        out = []
        for slug in SLUGS:
            row = self.published(slug)
            if row:
                out.append({"slug": slug, "title": row.title, "lastUpdated": (row.published_at or row.updated_at).astimezone(IST).date(), "url": f"{AppConfig.get().store_base_url.rstrip('/')}/policies/{slug}", "linkedFrom": LINKED_FROM[slug]})
        return out

    def get(self, slug: str) -> PolicyOut:
        row = self.published(slug)
        if row is None:
            raise PolicyNotPublished()
        return PolicyOut.of(PolicyOut.of(public_view(row, self.s)))


def _admin_view(row: PolicyVersion) -> dict[str, Any]:
    return {
        "id": row.id, "slug": row.slug, "version": row.version, "title": row.title, "body": row.body, "status": row.status, "changeNote": row.change_note, "effectiveOn": row.effective_on,
        "legalReviewedBy": row.legal_reviewed_by, "legalReviewedOn": row.legal_reviewed_on, "createdBy": row.created_by, "publishedBy": row.published_by, "publishedAt": row.published_at, "updatedAt": row.updated_at,
    }


class AdminPolicyService:
    def __init__(self, ctx: AdminContext) -> None:
        self.ctx = ctx
        self.s = ctx.uow.session
        self.repo = ComplianceRepo(self.s)
        self.audit = AuditService(self.s)

    def _latest(self, slug: str, status: str) -> PolicyVersion | None:
        return self.repo.latest_policy(slug, status)

    def overview(self) -> list[dict[str, Any]]:
        out = []
        for slug in SLUGS:
            pub, draft = self._latest(slug, "published"), self._latest(slug, "draft")
            out.append({
                "slug": slug, "title": TITLES[slug], "published": _admin_view(pub) if pub else None, "draft": _admin_view(draft) if draft else None,
                "legalReviewed": bool(pub and pub.legal_reviewed_by), "needsAttention": pub is None or not pub.legal_reviewed_by,
            })
        return out

    def versions(self, slug: str) -> list[dict[str, Any]]:
        rows = self.repo.policy_versions(_slug(slug))
        return [{k: v for k, v in _admin_view(r).items() if k != "body"} for r in rows]

    def version(self, slug: str, number: int) -> AdminVersionOut:
        row = self.repo.policy_version(_slug(slug), number)
        if row is None:
            raise PolicyVersionNotFound()
        return AdminVersionOut.of(AdminVersionOut.of(_admin_view(row)))

    def starter_text(self, slug: str) -> AdminStarterOut:
        return AdminStarterOut.of(AdminStarterOut.of({"title": TITLES[_slug(slug)], "body": STARTER[slug]}))

    def save_draft(self, slug: str, title: str, body: str, effective_on: date | None, change_note: str) -> AdminDraftOut:
        _slug(slug)
        draft = self._latest(slug, "draft")
        if draft:
            draft.title, draft.body, draft.effective_on, draft.change_note = title, body, effective_on, change_note
            draft.created_by = self.ctx.staff.id
            action = "policy.draft_updated"
        else:
            nxt = self.repo.next_policy_version(slug)
            draft = PolicyVersion(id=new_id("policy"), slug=slug, version=nxt, title=title, body=body, status="draft", effective_on=effective_on, change_note=change_note, created_by=self.ctx.staff.id)
            self.repo.add_policy(draft)
            action = "policy.draft_created"
        self.repo.flush()
        self.audit.record(self.ctx, module="compliance", action=action, entity_type="policy", entity_id=draft.id, entity_ref=f"{slug} v{draft.version}", after={"title": title})
        return AdminDraftOut.of(AdminDraftOut.of(_admin_view(draft)))

    def discard_draft(self, slug: str) -> None:
        draft = self._latest(_slug(slug), "draft")
        if draft is None:
            raise NoDraft("There is no draft to discard.")
        self.repo.delete_policy(draft)
        self.repo.flush()
        self.audit.record(self.ctx, module="compliance", action="policy.draft_discarded", entity_type="policy", entity_id=draft.id, entity_ref=f"{slug} v{draft.version}")

    def publish(self, slug: str, reviewed_by: str, reviewed_on: date) -> AdminPublishOut:
        """Publishing needs the name of whoever reviewed the text and the date: FR-078 asks for content reviewed by legal."""
        draft = self._latest(_slug(slug), "draft")
        if draft is None:
            raise NoDraftToPublish()
        if reviewed_on > ist_today():
            raise InvalidReviewDate(details=[{"field": "legalReviewedOn", "code": "FUTURE", "message": "Use the date of the review."}])
        old = self._latest(slug, "published")
        if old:
            old.status = "archived"
            self.repo.flush()
        draft.status, draft.legal_reviewed_by, draft.legal_reviewed_on = "published", reviewed_by.strip(), reviewed_on
        draft.published_by, draft.published_at = self.ctx.staff.id, datetime.now(timezone.utc)
        if draft.effective_on is None:
            draft.effective_on = ist_today()
        self.repo.flush()
        self.audit.record(self.ctx, module="compliance", action="policy.published", entity_type="policy", entity_id=draft.id, entity_ref=f"{slug} v{draft.version}",
                          before={"version": old.version if old else None}, after={"version": draft.version, "legalReviewedBy": draft.legal_reviewed_by, "legalReviewedOn": reviewed_on.isoformat()})
        return AdminPublishOut.of(AdminPublishOut.of(_admin_view(draft)))


def install_starters(session: Session) -> None:
    """Development/demo data: plain starter pages that describe what the system does, published *without* legal review so the admin overview keeps flagging them."""
    repo = ComplianceRepo(session)
    for slug in SLUGS:
        if repo.has_policy(slug):
            continue
        now = datetime.now(timezone.utc)
        repo.add_policy(PolicyVersion(id=new_id("policy"), slug=slug, version=1, title=TITLES[slug], body=STARTER[slug], status="published", change_note="Starter text", effective_on=now.astimezone(IST).date(), published_at=now))
    repo.flush()
