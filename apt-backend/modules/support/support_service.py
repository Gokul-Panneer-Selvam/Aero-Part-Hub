"""Support tickets (FR-055, FR-056, FR-084). Customers raise them (from an order or from the assistant); support staff read the
context, add internal notes and resolve. Staff do not reply to customers here and there is no live chat: it is a ticket workflow.
The chat transcript is read only through its ticket."""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from clients.db_client import UnitOfWork
from utils.id_util import new_id
from utils.permission_util import permissions_for
from schemas.commerce_schema import Order
from schemas.support_schema import ChatConversation, SupportTicket, TicketNote
from modules.notification.notification_service import NotificationService
from modules.support.support_repo import SupportRepo
from modules.order.order_workflow_service import utcnow
from modules.support.support_exceptions import InvalidAssignee, TicketNotFound, TicketNotResolved
from utils.exceptions import NoteRequired
from modules.support.support_dto import MyTicketOut
from modules.support.support_dto import GetTicketOut

CATEGORIES = ("order_help", "product_question", "payment", "shipping", "replacement", "account", "other")


class TicketService:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow
        self.s: Session = uow.session
        self.repo = SupportRepo(self.s)
        self.cfg = AppConfig.get()

    # ── creation ─────────────────────────────────────────────────────────────
    def create(self, customer_id: str, *, source: str, category: str, subject: str, message: str, conversation: ChatConversation | None = None, order: Order | None = None) -> SupportTicket:
        seq = self.repo.next_reference_number()
        customer = self.repo.get_customer(customer_id)
        ticket = SupportTicket(
            id=new_id("ticket"), reference=f"TKT-{seq}", customer_id=customer_id, conversation_id=conversation.id if conversation else None, order_id=order.id if order else None,
            source=source, category=category if category in CATEGORIES else "other", subject=subject.strip()[:160] or "Support request", message=message.strip()[:2000],
        )
        self.repo.add_ticket(ticket)
        notifications = NotificationService(self.s, self.uow)
        notifications.enqueue_email("ticket_ack", customer.email, {"name": customer.full_name, "reference": ticket.reference, "phone": self.cfg.support_phone})
        notifications.enqueue_email("ticket_new", self.cfg.support_email, {"reference": ticket.reference, "subject": ticket.subject, "category": ticket.category, "customer": customer.full_name})
        return ticket

    # ── customer side ────────────────────────────────────────────────────────
    def customer_view(self, t: SupportTicket) -> MyTicketOut:
        order = self.repo.get_order(t.order_id) if t.order_id else None
        return MyTicketOut.of({
            "reference": t.reference, "status": t.status, "category": t.category, "subject": t.subject, "message": t.message, "source": t.source,
            "orderNumber": order.order_number if order else None, "createdAt": t.created_at, "resolvedAt": t.resolved_at, "contactPhone": self.cfg.support_phone,
        })

    def find_for_customer(self, reference: str, customer_id: str) -> SupportTicket:
        t = self.repo.find_by_reference(reference, customer_id=customer_id)
        if t is None:
            raise TicketNotFound()
        return t

    # ── staff side ───────────────────────────────────────────────────────────
    def find(self, reference: str, lock: bool = False) -> SupportTicket:
        t = self.repo.find_by_reference(reference, lock=lock)
        if t is None:
            raise TicketNotFound()
        return t

    def list(self, *, status: str | None, category: str | None, q: str | None, assigned_to: str | None, start: date | None, end: date | None, limit: int, offset: int) -> tuple[list[dict], int]:
        rows = self.repo.search(status=status, category=category, q=q, assigned_to=assigned_to, start=start, end=end, limit=limit, offset=offset)
        data = [{
            "reference": t.reference, "status": t.status, "category": t.category, "subject": t.subject, "source": t.source, "createdAt": t.created_at, "resolvedAt": t.resolved_at,
            "assignedTo": {"id": t.assigned_to, "name": t.assigned_name} if t.assigned_to else None, "hasTranscript": t.conversation_id is not None,
            "customer": {"id": c.id, "fullName": c.full_name, "email": c.email},
        } for t, c in rows[:limit]]
        return data, len(rows)

    def _order_context(self, order: Order) -> dict[str, Any]:
        """Read-only and minimised: no address, no payment ids or method."""
        lines = self.repo.order_items(order.id)
        shipment = self.repo.forward_shipment(order.id)
        return {
            "orderNumber": order.order_number, "kind": order.kind, "status": order.status, "paymentStatus": order.payment_status, "placedAt": order.placed_at, "totalPaise": order.total_paise,
            "items": [{"name": n, "quantity": q} for n, q in lines],
            "shipment": {"carrier": shipment.carrier, "awb": shipment.awb, "status": shipment.status, "trackingUrl": shipment.tracking_url} if shipment else None,
        }

    def transcript(self, conversation_id: str | None) -> list[dict[str, Any]]:
        if not conversation_id:
            return []
        return [{"seq": m.seq, "role": m.role, "kind": m.kind, "text": m.text, "at": m.created_at} for m in self.repo.transcript(conversation_id)]

    def detail(self, t: SupportTicket) -> GetTicketOut:
        c = self.repo.get_customer(t.customer_id)
        order = self.repo.get_order(t.order_id) if t.order_id else None
        recent = self.repo.recent_orders(c.id, t.order_id)
        notes = self.repo.notes(t.id)
        return GetTicketOut.of({
            "reference": t.reference, "status": t.status, "category": t.category, "subject": t.subject, "message": t.message, "source": t.source, "createdAt": t.created_at, "version": t.version,
            "assignedTo": {"id": t.assigned_to, "name": t.assigned_name} if t.assigned_to else None,
            "resolution": {"note": t.resolution_note, "resolvedBy": {"id": t.resolved_by, "name": t.resolved_by_name}, "resolvedAt": t.resolved_at} if t.status == "resolved" else None,
            "customer": {"id": c.id, "fullName": c.full_name, "email": c.email, "phone": c.phone, "accountType": c.account_type},
            "order": self._order_context(order) if order else None, "recentOrders": [self._order_context(o) for o in recent],
            "transcript": self.transcript(t.conversation_id),  # read-only; reachable only through the ticket
            "notes": [{"id": n.id, "kind": n.kind, "author": n.staff_name, "body": n.body, "at": n.created_at} for n in notes],
        })

    def _note(self, t: SupportTicket, staff_id: str, staff_name: str, kind: str, body: str) -> None:
        self.repo.add_note(TicketNote(id=new_id("ticket_note"), ticket_id=t.id, staff_id=staff_id, staff_name=staff_name, kind=kind, body=body.strip()))

    def add_note(self, reference: str, staff_id: str, staff_name: str, body: str) -> SupportTicket:
        t = self.find(reference)
        self._note(t, staff_id, staff_name, "note", body)
        return t

    def assign(self, reference: str, staff_id: str | None) -> SupportTicket:
        t = self.find(reference, lock=True)
        if staff_id is None:
            t.assigned_to = t.assigned_name = None
        else:
            staff = self.repo.get_staff(staff_id)
            roles = self.repo.staff_roles(staff_id) if staff else []
            if staff is None or staff.state != "active" or "tickets.resolve" not in permissions_for(roles):
                raise InvalidAssignee(details=[{"field": "staffId", "code": "INVALID", "message": "Not a support staff member"}])
            t.assigned_to, t.assigned_name = staff.id, staff.full_name
        t.version += 1
        return t

    def resolve(self, reference: str, staff_id: str, staff_name: str, note: str) -> tuple[SupportTicket, bool]:
        t = self.find(reference, lock=True)
        if t.status == "resolved":
            return t, False
        if len(note.strip()) < 3:
            raise NoteRequired("Add an internal note describing how this was resolved.", details=[{"field": "resolutionNote", "code": "REQUIRED", "message": "Required"}])
        t.status, t.resolution_note, t.resolved_by, t.resolved_by_name, t.resolved_at, t.version = "resolved", note.strip(), staff_id, staff_name, utcnow(), t.version + 1
        self._note(t, staff_id, staff_name, "resolution", note)
        customer = self.repo.get_customer(t.customer_id)
        NotificationService(self.s, self.uow).enqueue_email("ticket_resolved", customer.email, {"name": customer.full_name, "reference": t.reference, "phone": self.cfg.support_phone})
        return t, True

    def reopen(self, reference: str, staff_id: str, staff_name: str, reason: str) -> SupportTicket:
        t = self.find(reference, lock=True)
        if t.status != "resolved":
            raise TicketNotResolved()
        t.status, t.resolution_note, t.resolved_by, t.resolved_by_name, t.resolved_at, t.version = "new", None, None, None, None, t.version + 1
        self._note(t, staff_id, staff_name, "reopened", reason)
        return t

    def list_for_customer(self, customer_id: str, limit: int, offset: int) -> list[SupportTicket]:
        return self.repo.list_for_customer(customer_id, limit, offset)

    def flush(self) -> None:
        self.repo.flush()
