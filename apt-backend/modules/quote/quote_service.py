"""Bulk quote requests (FR-034): public form → Owner/Admin + Inventory Manager dashboards + email acknowledgement with a reference."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from clients.db_client import UnitOfWork
from utils.id_util import new_id
from utils.permission_util import INVENTORY_MANAGER, OWNER_ADMIN
from utils.security_util import AdminContext
from schemas.auth_schema import Customer
from schemas.commerce_schema import QuoteItem, QuoteRequest, QuoteResponse
from utils.india_util import is_valid_gstin, normalise_phone
from modules.audit.audit_service import AuditService
from modules.notification.notification_service import NotificationService
from modules.quote.quote_repo import QuoteRepo
from modules.quote.quote_exceptions import InvalidValidity, QuoteClosed, QuoteNotFound
from utils.exceptions import ValidationFailed
from modules.quote.quote_dto import AdminRespondOut
from modules.quote.quote_dto import AdminCloseOut

TIMELINES = ("within_2_weeks", "within_1_month", "within_3_months", "flexible")


def sla_text(hours: int) -> str:
    return f"{hours // 24} working day{'s' if hours // 24 != 1 else ''}" if hours % 24 == 0 and hours >= 24 else f"{hours} hours"


def quote_view(q: QuoteRequest, resp: QuoteResponse | None, items: list[QuoteItem] | None = None) -> dict[str, Any]:
    hours = AppConfig.get().quote_sla_hours
    respond_by = q.created_at + timedelta(hours=hours)
    return {
        "respondBy": respond_by, "overdue": q.status == "new" and datetime.now(timezone.utc) > respond_by,
        "id": q.id, "reference": q.reference, "status": q.status, "company": q.company, "contactName": q.contact_name, "phone": q.phone, "email": q.email, "gstin": q.gstin,
        "productId": q.product_id, "productName": q.product_name, "customBuild": q.custom_build, "quantity": q.quantity, "timeline": q.timeline, "deliveryLocation": q.delivery_location,
        "notes": q.notes, "createdAt": q.created_at,
        "items": [{"productId": i.product_id, "productName": i.product_name, "customBuild": i.custom_build, "quantity": i.quantity} for i in (items or [])],
        "response": {"unitPricePaise": resp.unit_price_paise, "quantity": resp.quantity, "validUntil": resp.valid_until, "terms": resp.terms, "respondedBy": resp.responded_by, "respondedAt": resp.responded_at} if resp else None,
    }


class QuoteService:
    def __init__(self, session: Session, uow: UnitOfWork | None = None) -> None:
        self.s = session
        self.repo = QuoteRepo(session)
        self.notify = NotificationService(session, uow)

    def _recipients(self) -> list[str]:
        """Active Owner/Admin and Inventory Manager staff (everyone with quotes.read)."""
        return self.repo.staff_emails_with_roles([OWNER_ADMIN, INVENTORY_MANAGER])

    def submit(self, dto: dict[str, Any], customer_id: str | None = None) -> QuoteRequest:
        errs = []
        phone = normalise_phone(dto["phone"])
        if not phone:
            errs.append({"field": "phone", "code": "INVALID", "message": "Enter a valid phone number."})
        gstin = (dto.get("gstin") or "").strip().upper() or None
        if gstin and not is_valid_gstin(gstin):
            errs.append({"field": "gstin", "code": "INVALID", "message": "Enter a valid 15-character GSTIN (or leave it empty)."})
        if dto["timeline"] not in TIMELINES:
            errs.append({"field": "timeline", "code": "INVALID", "message": f"One of {', '.join(TIMELINES)}."})
        lines: list[dict[str, Any]] = []  # one per distinct product; repeats are merged
        single = len(dto["items"]) == 1  # the older one-product form keeps its plain field names
        by_product: dict[str, dict[str, Any]] = {}
        for idx, item in enumerate(dto["items"]):
            if item.get("product_id"):
                product = self.repo.get_product(item["product_id"])
                if not product or product.publication != "on_sale":
                    errs.append({"field": "productId" if single else f"items[{idx}].productId", "code": "NOT_FOUND", "message": "That product is not available."})
                    continue
                if product.id in by_product:
                    by_product[product.id]["quantity"] += item["quantity"]
                    continue
                line = {"product_id": product.id, "product_name": product.name, "custom_build": False, "quantity": item["quantity"]}
                by_product[product.id] = line
                lines.append(line)
            elif item.get("custom_build"):
                lines.append({"product_id": None, "product_name": (item.get("description") or "").strip() or "Custom build", "custom_build": True, "quantity": item["quantity"]})
            else:
                errs.append({"field": "productId" if single else f"items[{idx}].productId", "code": "REQUIRED", "message": "Choose a product, or mark this line as a custom build."})
        if errs:
            raise ValidationFailed("Please correct the quote request.", details=errs)
        total = sum(line["quantity"] for line in lines)
        if total > 100000:
            raise ValidationFailed("Please correct the quote request.", details=[{"field": "items", "code": "TOO_MANY", "message": "Total quantity is too large."}])
        first = lines[0]
        product_name = first["product_name"] + (f" +{len(lines) - 1} more" if len(lines) > 1 else "")
        email = dto["email"].lower()
        if customer_id is None:
            customer_id = self.repo.customer_id_by_email(email)
        dup = self.repo.find_recent_duplicate(email=email, company=dto["company"].strip(), quantity=total, product_id=first["product_id"], since=datetime.now(timezone.utc) - timedelta(minutes=10))
        if dup:  # a double-click / retry: return the same reference, send nothing twice
            return dup
        seq = self.repo.next_reference_number()
        q = QuoteRequest(
            id=new_id("quote"), reference=f"BQ-{seq}", customer_id=customer_id, company=dto["company"].strip(), contact_name=" ".join(dto["contact_name"].split()), phone=phone, email=email, gstin=gstin,
            product_id=first["product_id"], product_name=product_name, custom_build=any(line["custom_build"] for line in lines), quantity=total, timeline=dto["timeline"],
            delivery_location=(dto.get("delivery_location") or None), notes=(dto.get("notes") or "")[:2000],
        )
        self.repo.add(q)
        self.repo.add_items([QuoteItem(id=new_id("quoteitem"), quote_id=q.id, product_id=line["product_id"], product_name=line["product_name"], custom_build=line["custom_build"], quantity=line["quantity"], sort_order=n) for n, line in enumerate(lines)])
        wanted = "; ".join(f"{line['quantity']} x {line['product_name']}" for line in lines)
        summary = f"{q.company} ({q.contact_name}) asks for {wanted}, needed {q.timeline.replace('_', ' ')}."
        self.notify.enqueue_email("quote_ack", q.email, {"name": q.contact_name.split(" ")[0], "reference": q.reference, "summary": summary, "sla": sla_text(AppConfig.get().quote_sla_hours)})
        for to in self._recipients():
            self.notify.enqueue_email("quote_new", to, {"reference": q.reference, "summary": summary, "phone": q.phone, "email": q.email})
        return q

    # ── reading ──
    def _resp(self, q: QuoteRequest) -> QuoteResponse | None:
        return self.repo.get_response(q.id)

    def for_customer_id(self, customer_id: str) -> list[dict]:
        return self.for_customer(self.repo.get_customer(customer_id))

    def for_customer(self, customer: Customer) -> list[dict]:
        return [quote_view(q, self._resp(q), self.repo.list_items(q.id)) for q in self.repo.list_for_customer(customer.id, customer.email)]

    def view(self, q: QuoteRequest) -> dict[str, Any]:
        return quote_view(q, self._resp(q), self.repo.list_items(q.id))

    def by_reference(self, reference: str) -> QuoteRequest:
        q = self.repo.get_by_reference(reference)
        if not q:
            raise QuoteNotFound()
        return q

    def list_admin(self, status: str | None, qtext: str | None, limit: int, offset: int, overdue: bool = False) -> list[dict]:
        overdue_before = datetime.now(timezone.utc) - timedelta(hours=AppConfig.get().quote_sla_hours) if overdue else None
        rows = self.repo.search(status=status, text_query=qtext, overdue_before=overdue_before, limit=limit, offset=offset)
        return [quote_view(q, self._resp(q), self.repo.list_items(q.id)) for q in rows]


class QuoteAdminService(QuoteService):
    def __init__(self, ctx: AdminContext) -> None:
        super().__init__(ctx.uow.session, ctx.uow)
        self.ctx = ctx
        self.audit = AuditService(self.s)

    def respond(self, reference: str, unit_price_paise: int, quantity: int, valid_until: date, terms: str) -> AdminRespondOut:
        q = self.by_reference(reference)
        if q.status == "closed":
            raise QuoteClosed()
        if valid_until < date.today():
            raise InvalidValidity(details=[{"field": "validUntil", "code": "PAST", "message": "Choose a future date."}])
        self.repo.save_response(q.id, unit_price_paise=unit_price_paise, quantity=quantity, valid_until=valid_until, terms=terms, responded_by=self.ctx.staff.id, responded_at=datetime.now(timezone.utc))
        q.status = "quoted"
        self.repo.flush()
        total = unit_price_paise * quantity
        self.notify.enqueue_email("quote_response", q.email, {"name": q.contact_name.split(" ")[0], "reference": q.reference, "unit": f"₹{unit_price_paise / 100:,.2f}", "quantity": quantity, "total": f"₹{total / 100:,.2f}", "validUntil": valid_until.isoformat(), "terms": terms})
        self.audit.record(self.ctx, module="quotes", action="quote.responded", entity_type="quote", entity_id=q.id, entity_ref=q.reference, after={"unitPricePaise": unit_price_paise, "quantity": quantity, "validUntil": valid_until.isoformat()})
        return AdminRespondOut.of(AdminRespondOut.of(quote_view(q, self._resp(q), self.repo.list_items(q.id))))

    def close(self, reference: str, reason: str) -> AdminCloseOut:
        q = self.by_reference(reference)
        if q.status == "closed":
            raise QuoteClosed("This request is already closed.")
        before = q.status
        q.status = "closed"
        self.audit.record(self.ctx, module="quotes", action="quote.closed", entity_type="quote", entity_id=q.id, entity_ref=q.reference, before={"status": before}, after={"status": "closed", "reason": reason})
        return AdminCloseOut.of(AdminCloseOut.of(quote_view(q, self._resp(q), self.repo.list_items(q.id))))
