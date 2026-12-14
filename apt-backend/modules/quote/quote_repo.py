"""Database access for bulk quotes (ORM). Nothing outside this file queries the quote tables."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Sequence, func, or_, select
from sqlalchemy.orm import Session

from schemas.auth_schema import Customer, StaffMember, StaffRole
from schemas.catalogue_schema import Product
from schemas.commerce_schema import QuoteItem, QuoteRequest, QuoteResponse

quote_reference_seq = Sequence("quote_reference_seq")


class QuoteRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    # ── lookups ──
    def staff_emails_with_roles(self, roles: list[str]) -> list[str]:
        """Emails of active staff holding any of the roles."""
        rows = self.s.execute(select(StaffMember.email).join(StaffRole, StaffRole.staff_id == StaffMember.id).where(StaffMember.state == "active", StaffRole.role.in_(roles)).distinct()).scalars()
        return sorted(rows)

    def get_customer(self, customer_id: str) -> Customer | None:
        return self.s.get(Customer, customer_id)

    def get_product(self, product_id: str) -> Product | None:
        return self.s.get(Product, product_id)

    def customer_id_by_email(self, email: str) -> str | None:
        c = self.s.execute(select(Customer).where(func.lower(Customer.email) == email)).scalar_one_or_none()
        return c.id if c else None

    def find_recent_duplicate(self, *, email: str, company: str, quantity: int, product_id: str | None, since: datetime) -> QuoteRequest | None:
        return self.s.execute(
            select(QuoteRequest).where(
                func.lower(QuoteRequest.email) == email, QuoteRequest.company == company, QuoteRequest.quantity == quantity,
                (QuoteRequest.product_id == product_id) if product_id else QuoteRequest.product_id.is_(None), QuoteRequest.created_at > since,
            )
        ).scalars().first()

    def next_reference_number(self) -> int:
        return self.s.execute(select(quote_reference_seq.next_value())).scalar_one()

    def get_by_reference(self, reference: str) -> QuoteRequest | None:
        return self.s.execute(select(QuoteRequest).where(QuoteRequest.reference == reference.upper())).scalar_one_or_none()

    def list_items(self, quote_id: str) -> list[QuoteItem]:
        return list(self.s.execute(select(QuoteItem).where(QuoteItem.quote_id == quote_id).order_by(QuoteItem.sort_order)).scalars())

    def add_items(self, items: list[QuoteItem]) -> None:
        self.s.add_all(items)
        self.s.flush()

    def get_response(self, quote_id: str) -> QuoteResponse | None:
        return self.s.get(QuoteResponse, quote_id)

    def list_for_customer(self, customer_id: str, email: str) -> list[QuoteRequest]:
        stmt = select(QuoteRequest).where(or_(QuoteRequest.customer_id == customer_id, func.lower(QuoteRequest.email) == email.lower())).order_by(QuoteRequest.created_at.desc())
        return list(self.s.execute(stmt).scalars())

    def search(self, *, status: str | None, text_query: str | None, overdue_before: datetime | None, limit: int, offset: int) -> list[QuoteRequest]:
        stmt = select(QuoteRequest).order_by(QuoteRequest.created_at.desc(), QuoteRequest.id)
        if status:
            stmt = stmt.where(QuoteRequest.status == status)
        if overdue_before is not None:
            stmt = stmt.where(QuoteRequest.status == "new", QuoteRequest.created_at < overdue_before)
        if text_query:
            like = f"%{text_query.lower().replace('%', '').replace('_', '')}%"
            stmt = stmt.where(or_(func.lower(QuoteRequest.company).like(like), func.lower(QuoteRequest.contact_name).like(like), func.lower(QuoteRequest.reference).like(like), func.lower(QuoteRequest.email).like(like)))
        return list(self.s.execute(stmt.limit(limit + 1).offset(offset)).scalars())

    # ── writes ──
    def add(self, quote: QuoteRequest) -> QuoteRequest:
        self.s.add(quote)
        self.s.flush()
        return quote

    def save_response(self, quote_id: str, *, unit_price_paise: int, quantity: int, valid_until: date, terms: str, responded_by: str, responded_at: datetime) -> QuoteResponse:
        existing = self.get_response(quote_id)
        if existing:
            existing.unit_price_paise, existing.quantity, existing.valid_until, existing.terms = unit_price_paise, quantity, valid_until, terms
            existing.responded_by, existing.responded_at = responded_by, responded_at
            return existing
        resp = QuoteResponse(quote_id=quote_id, unit_price_paise=unit_price_paise, quantity=quantity, valid_until=valid_until, terms=terms, responded_by=responded_by)
        self.s.add(resp)
        return resp

    def flush(self) -> None:
        self.s.flush()
