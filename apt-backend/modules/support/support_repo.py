"""Database access for support tickets (ORM). Customer, order and shipment rows are read here only to give a ticket its context."""
from __future__ import annotations

from datetime import date

from sqlalchemy import Sequence, or_, select
from sqlalchemy.orm import Session

from schemas.auth_schema import Customer, StaffMember, StaffRole
from schemas.commerce_schema import Order, OrderLine
from schemas.order_schema import Shipment
from schemas.support_schema import ChatMessage, SupportTicket, TicketNote
from utils.query_util import date_range, like

ticket_reference_seq = Sequence("ticket_reference_seq")


class SupportRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    # ── tickets ──
    def next_reference_number(self) -> int:
        return self.s.execute(select(ticket_reference_seq.next_value())).scalar_one()

    def add_ticket(self, ticket: SupportTicket) -> SupportTicket:
        self.s.add(ticket)
        self.s.flush()
        return ticket

    def find_by_reference(self, reference: str, *, customer_id: str | None = None, lock: bool = False) -> SupportTicket | None:
        stmt = select(SupportTicket).where(SupportTicket.reference == reference)
        if customer_id is not None:
            stmt = stmt.where(SupportTicket.customer_id == customer_id)
        return self.s.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()

    def list_for_customer(self, customer_id: str, limit: int, offset: int) -> list[SupportTicket]:
        stmt = select(SupportTicket).where(SupportTicket.customer_id == customer_id).order_by(SupportTicket.created_at.desc(), SupportTicket.id.desc()).offset(offset).limit(limit + 1)
        return list(self.s.execute(stmt).scalars())

    def search(self, *, status: str | None, category: str | None, q: str | None, assigned_to: str | None, start: date | None, end: date | None, limit: int, offset: int) -> list[tuple[SupportTicket, Customer]]:
        stmt = select(SupportTicket, Customer).join(Customer, Customer.id == SupportTicket.customer_id).where(*date_range(SupportTicket.created_at, start, end))
        if status:
            stmt = stmt.where(SupportTicket.status == status)
        if category:
            stmt = stmt.where(SupportTicket.category == category)
        if assigned_to:
            stmt = stmt.where(SupportTicket.assigned_to == assigned_to)
        if q:
            pattern = like(q)
            stmt = stmt.where(or_(SupportTicket.reference.ilike(pattern), SupportTicket.subject.ilike(pattern), Customer.email.ilike(pattern), Customer.full_name.ilike(pattern)))
        return [(t, c) for t, c in self.s.execute(stmt.order_by(SupportTicket.status.desc(), SupportTicket.created_at.desc(), SupportTicket.id.desc()).offset(offset).limit(limit + 1)).all()]

    def notes(self, ticket_id: str) -> list[TicketNote]:
        return list(self.s.execute(select(TicketNote).where(TicketNote.ticket_id == ticket_id).order_by(TicketNote.created_at, TicketNote.id)).scalars())

    def add_note(self, note: TicketNote) -> TicketNote:
        self.s.add(note)
        return note

    def transcript(self, conversation_id: str) -> list[ChatMessage]:
        return list(self.s.execute(select(ChatMessage).where(ChatMessage.conversation_id == conversation_id).order_by(ChatMessage.seq)).scalars())

    def flush(self) -> None:
        self.s.flush()

    # ── context from other modules (read only) ──
    def get_customer(self, customer_id: str) -> Customer | None:
        return self.s.get(Customer, customer_id)

    def get_order(self, order_id: str) -> Order | None:
        return self.s.get(Order, order_id)

    def recent_orders(self, customer_id: str, excluding_order_id: str | None, limit: int = 3) -> list[Order]:
        stmt = select(Order).where(Order.customer_id == customer_id, Order.id != (excluding_order_id or "")).order_by(Order.placed_at.desc()).limit(limit)
        return list(self.s.execute(stmt).scalars())

    def order_items(self, order_id: str) -> list[tuple[str, int]]:
        return [(r.name, r.quantity) for r in self.s.execute(select(OrderLine.name, OrderLine.quantity).where(OrderLine.order_id == order_id).order_by(OrderLine.id)).all()]

    def forward_shipment(self, order_id: str) -> Shipment | None:
        return self.s.execute(select(Shipment).where(Shipment.order_id == order_id, Shipment.kind == "forward")).scalar_one_or_none()

    def get_staff(self, staff_id: str) -> StaffMember | None:
        return self.s.get(StaffMember, staff_id)

    def staff_roles(self, staff_id: str) -> list[str]:
        return list(self.s.execute(select(StaffRole.role).where(StaffRole.staff_id == staff_id)).scalars())

