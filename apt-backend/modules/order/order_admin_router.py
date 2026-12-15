"""/admin/orders and /admin/replacements — Owner/Admin and Order Manager (FR-042, FR-043, FR-083). Every change is audited."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import Field

from utils.id_util import new_id
from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.security_util import AdminContext, require_permission
from schemas.commerce_schema import Order
from schemas.order_schema import OrderNote, ReplacementRequest, Shipment
from clients.shipping_client import ShippingCarrierFactory
from modules.shipping.shipping_tracking_service import sync_shipment
from modules.audit.audit_service import AuditService
from modules.order.order_invoice_service import InvoiceService, invoice_pdf, packing_slip_pdf
from modules.order.order_repo import OrderRepo
from modules.order.order_replacement_service import ReplacementService
from modules.order.order_router import evidence_response, file_response, json_response
from modules.order.order_service import OrderWorkflowService, find_order, order_lines
from modules.order.order_view_service import OrderViews
from modules.order.order_workflow_service import Actor, lock_order
from utils.route_util import TypedRoute
from modules.order.order_dto import AdminOrderDetailOut, ApproveReplacementOut, BulkTransitionsOut, GetInvoiceOut, IssueInvoiceOut, ListOrdersOut, ListReplacementsOut, RejectReplacementOut, RequestInformationOut, ReversePickupOut
from modules.order.order_dto import BulkTransitionIn, CancelIn, CourierIn, NoteIn, PackageIn, ReviewIn, ShipmentEventIn, TransitionIn
from modules.order.order_exceptions import CarrierTrackingUnavailable, EvidenceNotFound, InvoiceNotAllowed, LabelNotAvailable, ShipmentNotFound
from utils.exceptions import AppException

router = APIRouter(route_class=TypedRoute, prefix="/admin")
TRACKING_URL = r"^https://\S+$"


class ShipIn(CourierIn):
    note: str = Field(default="", max_length=500)
    packages: list[PackageIn] | None = Field(default=None, min_length=1, max_length=10)


class DecisionIn(ReviewIn):
    message: str = Field(min_length=3, max_length=1000)


def _workflow(ctx: AdminContext) -> OrderWorkflowService:
    return OrderWorkflowService(ctx.uow, Actor("staff", ctx.staff.id, ctx.staff.name), ctx.request_id)


def _replacements(ctx: AdminContext) -> ReplacementService:
    return ReplacementService(ctx.uow, Actor("staff", ctx.staff.id, ctx.staff.name), ctx.request_id)


def _audit(ctx: AdminContext, action: str, order: Order, **after) -> None:
    AuditService(ctx.uow.session).record(ctx, module="orders", action=action, entity_type="order", entity_id=order.id, entity_ref=order.order_number, after=after or None)


def _detail(ctx: AdminContext, order: Order):
    ctx.uow.session.flush()
    return json_response(OrderViews(ctx.uow.session).admin_detail(order))


# ───────────── orders ─────────────
@router.get("/orders", tags=["Admin Orders"], summary="All orders; filter by status, date, customer; search by order number, name, email or AWB", response_model=ListOrdersOut)
def list_orders(
    status: str | None = None, shipment_status: str | None = Query(default=None, alias="shipmentStatus"), payment_status: str | None = Query(default=None, alias="paymentStatus"), b2b: bool | None = None, kind: Literal["sale", "replacement"] | None = None,
    customer_id: str | None = Query(default=None, alias="customerId"), channel: Literal["web", "ios", "android", "mobile"] | None = None,
    carrier: str | None = None, start: date | None = None, end: date | None = None, q: str | None = None, limit: int | None = None, cursor: str | None = None,
    ctx: AdminContext = Depends(require_permission("orders.read")),
):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    data, fetched, total = OrderViews(ctx.uow.session).admin_list(
        statuses=[v for v in (status or "").split(",") if v], shipment_statuses=[v for v in (shipment_status or "").split(",") if v], payment_status=payment_status, b2b=b2b, kind=kind, customer_id=customer_id, carrier=carrier, channel=channel,
        start=start, end=end, q=q, limit=lim, offset=off,
    )
    return json_response({"data": data, "page": page_info(lim, off, fetched, total)})


@router.post("/orders/bulk-transitions", tags=["Admin Orders"], summary="Move several orders to processing or packed; each succeeds or fails on its own", response_model=BulkTransitionsOut)
def bulk_transitions(dto: BulkTransitionIn, ctx: AdminContext = Depends(require_permission("orders.manage"))):
    results = []
    for number in dict.fromkeys(dto.order_numbers):
        try:
            with ctx.uow.session.begin_nested():
                order, changed = _workflow(ctx).advance(number, dto.to, dto.note)
                if changed:
                    _audit(ctx, f"order.{dto.to}", order, note=dto.note, bulk=True)
            results.append({"orderNumber": number, "ok": True, "status": order.status})
        except AppException as exc:
            results.append({"orderNumber": number, "ok": False, "error": {"code": exc.code, "message": exc.message}})
    return json_response({"results": results, "succeeded": sum(r["ok"] for r in results), "failed": sum(not r["ok"] for r in results)})


@router.get("/orders/{order_number}", tags=["Admin Orders"], response_model=AdminOrderDetailOut)
def get_order(order_number: str, ctx: AdminContext = Depends(require_permission("orders.read"))):
    return _detail(ctx, find_order(ctx.uow.session, order_number))


@router.post("/orders/{order_number}/transitions", tags=["Admin Orders"], summary="processing | packed | delivered (by hand, note required). Shipping and cancelling have their own routes", response_model=AdminOrderDetailOut)
def transition(order_number: str, dto: TransitionIn, ctx: AdminContext = Depends(require_permission("orders.manage"))):
    order, changed = _workflow(ctx).advance(order_number, dto.to, dto.note)
    if changed:
        _audit(ctx, f"order.{dto.to}", order, note=dto.note)
    return _detail(ctx, order)


@router.post("/orders/{order_number}/cancel", tags=["Admin Orders"], summary="Cancel before shipping: releases stock. No refund is created", response_model=AdminOrderDetailOut)
def cancel_order(order_number: str, dto: CancelIn, ctx: AdminContext = Depends(require_permission("orders.manage"))):
    order, changed = _workflow(ctx).cancel_by_staff(order_number, dto.reason)
    if changed:
        _audit(ctx, "order.cancelled", order, reason=dto.reason, paymentStatus=order.payment_status)
    return _detail(ctx, order)


@router.post("/orders/{order_number}/notes", tags=["Admin Orders"], status_code=201, summary="Internal comment (never shown to the customer)", response_model=AdminOrderDetailOut)
def add_note(order_number: str, dto: NoteIn, ctx: AdminContext = Depends(require_permission("orders.manage"))):
    order = find_order(ctx.uow.session, order_number)
    note = OrderNote(id=new_id("order_note"), order_id=order.id, staff_id=ctx.staff.id, staff_name=ctx.staff.name, body=dto.body.strip())
    OrderRepo(ctx.uow.session).add(note)
    _audit(ctx, "order.note_added", order, noteId=note.id)
    ctx.uow.session.flush()
    return json_response(OrderViews(ctx.uow.session).admin_detail(order), 201)


@router.post("/orders/{order_number}/shipments", tags=["Admin Orders"], status_code=201, summary="Record the courier and tracking number; moves packed -> shipped", response_model=AdminOrderDetailOut)
def ship_order(order_number: str, dto: ShipIn, ctx: AdminContext = Depends(require_permission("shipments.manage"))):
    order, shipment = _workflow(ctx).ship(order_number, **{**dto.model_dump(exclude={"packages"}), "packages": [p.model_dump() for p in dto.packages] if dto.packages else None})
    _audit(ctx, "order.shipped", order, carrier=shipment.carrier, awb=shipment.awb)
    ctx.uow.session.flush()
    return json_response(OrderViews(ctx.uow.session).admin_detail(order), 201)


@router.post("/orders/{order_number}/shipments/{shipment_id}/events", tags=["Admin Orders"], summary="Record a tracking update by hand (until a courier feed is connected)", response_model=AdminOrderDetailOut)
def shipment_event(order_number: str, shipment_id: str, dto: ShipmentEventIn, ctx: AdminContext = Depends(require_permission("shipments.manage"))):
    order = find_order(ctx.uow.session, order_number)
    shipment = OrderRepo(ctx.uow.session).get_shipment(shipment_id)
    if shipment is None or shipment.order_id != order.id:
        raise ShipmentNotFound()
    _workflow(ctx).record_shipment_event(shipment.id, dto.status, occurred_at=dto.occurred_at, location=dto.location, note=dto.note)
    _audit(ctx, "order.tracking_updated", order, shipmentId=shipment.id, status=dto.status)
    return _detail(ctx, order)


def _shipment_of(ctx: AdminContext, order_number: str, shipment_id: str) -> tuple[Order, Shipment]:
    order = find_order(ctx.uow.session, order_number)
    shipment = OrderRepo(ctx.uow.session).get_shipment(shipment_id)
    if shipment is None or shipment.order_id != order.id:
        raise ShipmentNotFound()
    return order, shipment


@router.get("/orders/{order_number}/shipments/{shipment_id}/label", tags=["Admin Orders"], summary="Courier label PDF, when the courier supplied one")
def shipment_label(order_number: str, shipment_id: str, ctx: AdminContext = Depends(require_permission("orders.read"))):
    _, shipment = _shipment_of(ctx, order_number, shipment_id)
    if shipment.label is None:
        raise LabelNotAvailable()
    return file_response(shipment.label, shipment.label_content_type or "application/pdf", f"label-{shipment.awb}.pdf")


@router.post("/orders/{order_number}/shipments/{shipment_id}/refresh", tags=["Admin Orders"], summary="Pull the latest scans from the courier now", response_model=AdminOrderDetailOut)
def refresh_shipment(order_number: str, shipment_id: str, ctx: AdminContext = Depends(require_permission("shipments.manage"))):
    order, shipment = _shipment_of(ctx, order_number, shipment_id)
    carrier = ShippingCarrierFactory.create(ctx.uow.session)
    if not carrier.supports_booking or carrier.code != shipment.carrier:
        raise CarrierTrackingUnavailable()
    new = sync_shipment(_workflow(ctx), shipment, carrier)
    _audit(ctx, "order.tracking_refreshed", order, shipmentId=shipment.id, newScans=new)
    ctx.uow.session.flush()
    return _detail(ctx, order)


@router.get("/orders/{order_number}/invoice", tags=["Admin Orders"], summary="Invoice PDF, or the stored data with ?format=json", response_model=GetInvoiceOut)
def get_invoice(order_number: str, format: Literal["pdf", "json"] = "pdf", ctx: AdminContext = Depends(require_permission("orders.read"))):
    invoice = InvoiceService(ctx.uow.session).get(find_order(ctx.uow.session, order_number).id)
    if format == "json":
        return json_response(invoice.snapshot)
    return file_response(invoice_pdf(invoice.snapshot), "application/pdf", f"{invoice.number.replace('/', '-')}.pdf")


@router.post("/orders/{order_number}/invoice", tags=["Admin Orders"], status_code=201, summary="Issue a missing invoice (normally automatic)", response_model=IssueInvoiceOut)
def issue_invoice(order_number: str, ctx: AdminContext = Depends(require_permission("orders.manage"))):
    order = lock_order(ctx.uow.session, find_order(ctx.uow.session, order_number).id)
    if order.status in ("placed",):
        raise InvoiceNotAllowed()
    invoices = InvoiceService(ctx.uow.session)
    existed = invoices.find(order.id) is not None
    invoice = invoices.issue(order)
    if not existed:
        _audit(ctx, "invoice.issued", order, invoiceNumber=invoice.number)
    return json_response(invoice.snapshot, 200 if existed else 201)


@router.get("/orders/{order_number}/packing-slip", tags=["Admin Orders"], summary="Packing slip PDF")
def packing_slip(order_number: str, ctx: AdminContext = Depends(require_permission("orders.read"))):
    order = find_order(ctx.uow.session, order_number)
    return file_response(packing_slip_pdf(order, order_lines(ctx.uow.session, order.id)), "application/pdf", f"packing-slip-{order.order_number}.pdf")


# ───────────── replacements ─────────────
@router.get("/replacements", tags=["Admin Replacements"], summary="Replacement queue", response_model=ListReplacementsOut)
def list_replacements(
    status: str | None = None, q: str | None = None, start: date | None = None, end: date | None = None, limit: int | None = None, cursor: str | None = None,
    ctx: AdminContext = Depends(require_permission("orders.read")),
):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    rows = OrderRepo(ctx.uow.session).replacement_queue(status=status, q=q, start=start, end=end, limit=lim, offset=off)
    views = OrderViews(ctx.uow.session)
    return json_response({"data": [views.replacement(r, staff=True) for r in rows[:lim]], "page": page_info(lim, off, len(rows))})


@router.get("/replacements/evidence/{evidence_id}", tags=["Admin Replacements"])
def get_evidence(evidence_id: str, ctx: AdminContext = Depends(require_permission("orders.read"))):
    row = OrderRepo(ctx.uow.session).get_evidence(evidence_id)
    if row is None or row.replacement_id is None:
        raise EvidenceNotFound()
    return evidence_response(row)


def _replacement_response(ctx: AdminContext, request: ReplacementRequest, action: str | None, status: int = 200, **after):
    if action:
        AuditService(ctx.uow.session).record(ctx, module="orders", action=action, entity_type="replacement", entity_id=request.id, entity_ref=request.reference, after={"status": request.status, **after})
    ctx.uow.session.flush()
    return json_response(OrderViews(ctx.uow.session).replacement(request, staff=True), status)


@router.get("/replacements/{reference}", tags=["Admin Replacements"])
def get_replacement(reference: str, ctx: AdminContext = Depends(require_permission("orders.read"))):
    return _replacement_response(ctx, _replacements(ctx).find(reference), None)


@router.post("/replacements/{reference}/request-information", tags=["Admin Replacements"], response_model=RequestInformationOut)
def request_information(reference: str, dto: DecisionIn, ctx: AdminContext = Depends(require_permission("replacements.review"))):
    return _replacement_response(ctx, _replacements(ctx).request_information(reference, dto.message, dto.internal_note), "replacement.information_requested")


@router.post("/replacements/{reference}/approve", tags=["Admin Replacements"], summary="Create the linked replacement order, or wait for stock. Safe to repeat", response_model=ApproveReplacementOut)
def approve_replacement(reference: str, dto: ReviewIn, ctx: AdminContext = Depends(require_permission("replacements.review"))):
    request, changed = _replacements(ctx).approve(reference, dto.message, dto.internal_note)
    return _replacement_response(ctx, request, f"replacement.{request.status}" if changed else None)


@router.post("/replacements/{reference}/reject", tags=["Admin Replacements"], summary="Reject with a reason the customer sees", response_model=RejectReplacementOut)
def reject_replacement(reference: str, dto: DecisionIn, ctx: AdminContext = Depends(require_permission("replacements.review"))):
    return _replacement_response(ctx, _replacements(ctx).reject(reference, dto.message, dto.internal_note), "replacement.rejected")


@router.post("/replacements/{reference}/reverse-pickup", tags=["Admin Replacements"], status_code=201, summary="Record the pickup booked with the courier", response_model=ReversePickupOut)
def reverse_pickup(reference: str, dto: CourierIn, ctx: AdminContext = Depends(require_permission("replacements.review", "shipments.manage"))):
    service = _replacements(ctx)
    shipment = service.schedule_reverse_pickup(reference, **dto.model_dump())
    return _replacement_response(ctx, service.find(reference), "replacement.pickup_recorded", 201, carrier=shipment.carrier, awb=shipment.awb)
