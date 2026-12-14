"""Support tickets: a customer's own tickets, and the staff queue (FR-055, FR-084). No live chat and no staff replies: read, note, resolve."""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query

from clients.db_client import UnitOfWork, get_uow
from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.ratelimit_util import rate_limit
from utils.security_util import AdminContext, CustomerContext, get_customer, require_permission
from schemas.support_schema import SupportTicket
from modules.audit.audit_service import AuditService
from modules.order.order_router import json_response
from modules.order.order_service import find_order
from modules.support.support_service import TicketService
from utils.route_util import TypedRoute
from modules.support.support_dto import AddNoteOut, AssignOut, GetTicketOut, ListTicketsOut, MyTicketOut, MyTicketsOut, OrderTicketOut, ReopenOut, ResolveOut
from modules.support.support_dto import AssignIn, NoteIn, OrderTicketIn, ReopenIn, ResolveIn

router = APIRouter(route_class=TypedRoute)
Category = Literal["order_help", "product_question", "payment", "shipping", "replacement", "account", "other"]


# ───────────── customer ─────────────
@router.post("/me/orders/{order_number}/support-ticket", tags=["Support"], status_code=201, summary="Ask for help with an order", dependencies=[Depends(rate_limit("ticket_create", 10, 600))], response_model=OrderTicketOut)
def order_ticket(order_number: str, dto: OrderTicketIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    order = find_order(uow.session, order_number, me.id)
    service = TicketService(uow)
    ticket = service.create(me.id, source="order", category=dto.category, subject=f"Order {order.order_number}: {dto.message}", message=dto.message, order=order)
    return json_response(service.customer_view(ticket), 201)


@router.get("/me/tickets", tags=["Support"], summary="My support tickets", response_model=MyTicketsOut)
def my_tickets(limit: int | None = None, cursor: str | None = None, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    service = TicketService(uow)
    rows = service.list_for_customer(me.id, lim, off)
    return json_response({"data": [service.customer_view(t) for t in rows[:lim]], "page": page_info(lim, off, len(rows))})


@router.get("/me/tickets/{reference}", tags=["Support"], response_model=MyTicketOut)
def my_ticket(reference: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    service = TicketService(uow)
    return json_response(service.customer_view(service.find_for_customer(reference, me.id)))


# ───────────── staff ─────────────
def _audit(ctx: AdminContext, action: str, t: SupportTicket, **after) -> None:
    AuditService(ctx.uow.session).record(ctx, module="support", action=action, entity_type="ticket", entity_id=t.id, entity_ref=t.reference, after={"status": t.status, **after})


def _detail(ctx: AdminContext, t: SupportTicket, status: int = 200):
    service = TicketService(ctx.uow)
    service.flush()
    return json_response(service.detail(t), status)


@router.get("/admin/tickets", tags=["Admin Support"], summary="Ticket queue (New first)", response_model=ListTicketsOut)
def list_tickets(
    status: Literal["new", "resolved"] | None = None, category: Category | None = None, q: str | None = None, assigned_to: str | None = Query(default=None, alias="assignedTo"),
    start: date | None = None, end: date | None = None, limit: int | None = None, cursor: str | None = None, ctx: AdminContext = Depends(require_permission("tickets.read")),
):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    data, fetched = TicketService(ctx.uow).list(status=status, category=category, q=q, assigned_to=ctx.staff.id if assigned_to == "me" else assigned_to, start=start, end=end, limit=lim, offset=off)
    return json_response({"data": data, "page": page_info(lim, off, fetched)})


@router.get("/admin/tickets/{reference}", tags=["Admin Support"], summary="Ticket with the linked chat (read-only), minimal order context and internal notes", response_model=GetTicketOut)
def get_ticket(reference: str, ctx: AdminContext = Depends(require_permission("tickets.read"))):
    return _detail(ctx, TicketService(ctx.uow).find(reference))


@router.post("/admin/tickets/{reference}/notes", tags=["Admin Support"], status_code=201, summary="Internal note (never shown to the customer)", response_model=AddNoteOut)
def add_note(reference: str, dto: NoteIn, ctx: AdminContext = Depends(require_permission("tickets.resolve"))):
    t = TicketService(ctx.uow).add_note(reference, ctx.staff.id, ctx.staff.name, dto.text)
    _audit(ctx, "ticket.noted", t)
    return _detail(ctx, t, 201)


@router.post("/admin/tickets/{reference}/assign", tags=["Admin Support"], summary="Assign to a support staff member, or null to unassign", response_model=AssignOut)
def assign(reference: str, dto: AssignIn, ctx: AdminContext = Depends(require_permission("tickets.resolve"))):
    t = TicketService(ctx.uow).assign(reference, dto.staff_id)
    _audit(ctx, "ticket.assigned", t, assignedTo=t.assigned_to)
    return _detail(ctx, t)


@router.post("/admin/tickets/{reference}/resolve", tags=["Admin Support"], summary="Resolve with an internal note (required). Repeating it changes nothing", response_model=ResolveOut)
def resolve(reference: str, dto: ResolveIn, ctx: AdminContext = Depends(require_permission("tickets.resolve"))):
    t, changed = TicketService(ctx.uow).resolve(reference, ctx.staff.id, ctx.staff.name, dto.resolution_note)
    if changed:
        _audit(ctx, "ticket.resolved", t, resolvedBy=ctx.staff.id)
    return _detail(ctx, t)


@router.post("/admin/tickets/{reference}/reopen", tags=["Admin Support"], summary="Owner/Admin only: back to New", response_model=ReopenOut)
def reopen(reference: str, dto: ReopenIn, ctx: AdminContext = Depends(require_permission("tickets.reopen"))):
    t = TicketService(ctx.uow).reopen(reference, ctx.staff.id, ctx.staff.name, dto.reason)
    _audit(ctx, "ticket.reopened", t)
    return _detail(ctx, t)
