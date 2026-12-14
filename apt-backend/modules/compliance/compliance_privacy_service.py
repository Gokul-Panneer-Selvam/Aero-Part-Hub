"""Customer data rights behind the privacy policy (FR-078): a download of their own data, and a request to erase it that the Owner/Admin completes.

Erasure removes what identifies the customer and keeps what the law makes us keep: orders, invoices and payment records (CGST rules) stay with their
original name and address snapshot; the account itself, saved addresses, wishlist, sessions, devices, preferences, chat text and quote contact details go."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from utils.id_util import new_id
from utils.permission_util import OWNER_ADMIN
from utils.security_util import AdminContext
from schemas.compliance_schema import PrivacyRequest
from modules.audit.audit_service import AuditService
from modules.compliance.compliance_repo import ComplianceRepo
from modules.notification.notification_service import NotificationService
from modules.order.order_invoice_service import ist_today
from modules.compliance.compliance_exceptions import OpenObligations, RequestClosed, RequestNotFound, RequestOpen
from utils.exceptions import CustomerNotFound
from modules.compliance.compliance_dto import RequestErasureOut
from modules.compliance.compliance_dto import AdminFulfilOut
from modules.compliance.compliance_dto import AdminRejectOut

DUE_DAYS = 30


def export_data(s: Session, customer_id: str) -> dict[str, Any]:
    repo = ComplianceRepo(s)
    c = repo.get_customer(customer_id)
    prefs = repo.preferences_of(customer_id)
    return {
        "generatedAt": datetime.now(timezone.utc),
        "profile": {"id": c.id, "fullName": c.full_name, "email": c.email, "phone": c.phone, "alternatePhone": c.alternate_phone, "gstin": c.gstin, "accountType": c.account_type,
                    "notificationChannel": c.notification_channel, "createdAt": c.created_at, "lastLoginAt": c.last_login_at},
        "addresses": [{"recipient": a.recipient, "phone": a.phone, "line1": a.line1, "line2": a.line2, "city": a.city, "state": a.state, "postalCode": a.postal_code, "type": a.type, "isDefault": a.is_default} for a in repo.addresses_of(customer_id)],
        "orders": [{"orderNumber": o.order_number, "status": o.status, "paymentStatus": o.payment_status, "totalPaise": o.total_paise, "gstin": o.gstin, "createdAt": o.placed_at, "shippingAddress": o.shipping_address} for o in repo.orders_of(customer_id)],
        "quotes": [{"reference": q.reference, "company": q.company, "contactName": q.contact_name, "phone": q.phone, "email": q.email, "gstin": q.gstin, "productName": q.product_name, "quantity": q.quantity,
                    "status": q.status, "notes": q.notes, "createdAt": q.created_at} for q in repo.quotes_of(customer_id, c.email)],
        "supportTickets": [{"reference": t.reference, "subject": t.subject, "status": t.status, "createdAt": t.created_at} for t in repo.tickets_of(customer_id)],
        "chatMessages": [{"role": m.role, "text": m.text, "createdAt": m.created_at} for m in repo.chat_messages_of(customer_id)],
        "wishlistProductIds": repo.wishlist_product_ids(customer_id),
        "reviews": [{"productId": r.product_id, "rating": r.rating, "title": r.title, "body": r.body, "status": r.status, "createdAt": r.created_at} for r in repo.reviews_of(customer_id)],
        "notificationPreferences": {"marketingEmail": prefs.marketing_email, "marketingPush": prefs.marketing_push, "marketingWhatsapp": prefs.marketing_whatsapp} if prefs else None,
        "consentHistory": [{"channel": e.channel, "granted": e.granted, "source": e.source, "at": e.at} for e in repo.consent_events_of(customer_id)],
        "pushDevices": [{"platform": d.platform, "active": d.active, "createdAt": d.created_at} for d in repo.push_devices_of(customer_id)],
        "note": "Order, invoice and payment records are kept for as long as the law requires, even after an erasure request.",
    }


def _view(r: PrivacyRequest) -> dict[str, Any]:
    return {"id": r.id, "kind": r.kind, "status": r.status, "customerId": r.customer_id, "customerEmail": r.customer_email, "reason": r.reason, "requestedAt": r.requested_at, "dueOn": r.due_on,
            "overdue": r.status == "requested" and r.due_on < ist_today(), "handledBy": r.handled_by, "handledAt": r.handled_at, "outcomeNote": r.outcome_note}


class CustomerPrivacyService:
    def __init__(self, session: Session, uow=None) -> None:
        self.s = session
        self.repo = ComplianceRepo(session)
        self.notify = NotificationService(session, uow)

    def request_erasure(self, customer_id: str, reason: str) -> RequestErasureOut:
        c = self.repo.get_customer(customer_id)
        open_ = self.repo.open_request_of(customer_id)
        if open_:
            raise RequestOpen()
        r = PrivacyRequest(id=new_id("privacy_request"), customer_id=c.id, customer_email=c.email, reason=reason.strip()[:1000], due_on=ist_today() + timedelta(days=DUE_DAYS))
        self.repo.add_request(r)
        self.notify.enqueue_email("privacy_request_received", c.email, {"name": c.full_name.split(" ")[0], "dueOn": r.due_on.isoformat()})
        for to in self.repo.owner_emails(OWNER_ADMIN):
            self.notify.enqueue_email("privacy_request_staff", to, {"dueOn": r.due_on.isoformat(), "email": c.email})
        return RequestErasureOut.of(RequestErasureOut.of(_view(r)))

    def mine(self, customer_id: str) -> list[dict[str, Any]]:
        return [_view(r) for r in self.repo.requests_of(customer_id)]


class AdminPrivacyService:
    def __init__(self, ctx: AdminContext) -> None:
        self.ctx = ctx
        self.s = ctx.uow.session
        self.repo = ComplianceRepo(self.s)
        self.audit = AuditService(self.s)
        self.notify = NotificationService(self.s, ctx.uow)

    def list(self, status: str | None) -> list[dict[str, Any]]:
        return [_view(r) for r in self.repo.requests(status)]

    def _open(self, request_id: str) -> PrivacyRequest:
        r = self.repo.get_request(request_id)
        if r is None:
            raise RequestNotFound()
        if r.status != "requested":
            raise RequestClosed()
        return r

    def blockers(self, customer_id: str) -> list[dict[str, Any]]:
        return self.repo.open_obligations(customer_id)

    def reject(self, request_id: str, note: str) -> AdminRejectOut:
        r = self._open(request_id)
        r.status, r.handled_by, r.outcome_note = "rejected", self.ctx.staff.id, note
        r.handled_at = datetime.now(timezone.utc)
        self.audit.record(self.ctx, module="compliance", action="privacy.rejected", entity_type="privacy_request", entity_id=r.id, entity_ref=r.id, after={"note": note})
        return AdminRejectOut.of(AdminRejectOut.of(_view(r)))

    def fulfil(self, request_id: str) -> AdminFulfilOut:
        r = self._open(request_id)
        c = self.repo.get_customer(r.customer_id) if r.customer_id else None
        if c is None:
            raise CustomerNotFound()
        blockers = self.blockers(c.id)
        if blockers:
            raise OpenObligations(details=[{"field": b["kind"], "code": str(b["status"]).upper(), "message": b["reference"]} for b in blockers])
        gone = f"deleted-{c.id}@deleted.invalid"
        now = datetime.now(timezone.utc)
        self.repo.erase_personal_data(c.id, c.email, gone, now)
        c.full_name, c.email, c.phone, c.alternate_phone, c.gstin, c.password_hash, c.email_verified_at, c.status = "Deleted customer", gone, None, None, None, None, None, "erased"
        c.account_type = "b2c"
        r.status, r.handled_by, r.customer_email, r.outcome_note = "completed", self.ctx.staff.id, "(erased)", "Personal data erased. Order, invoice and payment records kept as the law requires."
        r.handled_at = now
        self.repo.flush()
        self.audit.record(self.ctx, module="compliance", action="privacy.erased", entity_type="customer", entity_id=c.id, entity_ref=r.id, after={"requestId": r.id})
        return AdminFulfilOut.of(AdminFulfilOut.of(_view(r)))
