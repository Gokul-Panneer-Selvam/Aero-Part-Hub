"""Customer payment routes, the Razorpay webhook and the staff payment views (FR-046, FR-047)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, Query, Request

from clients.db_client import UnitOfWork, get_uow
from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.ratelimit_util import rate_limit
from utils.security_util import AdminContext, CustomerContext, get_customer, require_permission
from schemas.commerce_schema import Order
from schemas.payment_schema import Payment
from modules.payment.payment_repo import PaymentRepo
from modules.audit.audit_service import AuditService
from modules.order.order_router import json_response
from modules.order.order_service import find_order
from modules.payment.payment_service import PaymentService, payment_view
from utils.route_util import TypedRoute
from modules.payment.payment_dto import CancelUnpaidOut, CreateSessionOut, GetPaymentOut, ListPaymentsOut, OrderPaymentsOut, RazorpayWebhookOut, ReconcileOut, VerifyOut
from modules.payment.payment_dto import VerifyIn
from modules.payment.payment_exceptions import PaymentNotFound
from utils.exceptions import PayloadTooLarge

router = APIRouter(route_class=TypedRoute)
MAX_WEBHOOK_BYTES = 1024 * 1024


# ───────────── customer ─────────────
@router.post("/orders/{order_number}/payments", tags=["Payments"], summary="Start (or resume) a payment attempt. Returns what the Razorpay checkout needs",
             dependencies=[Depends(rate_limit("payment_session", 30, 600))], response_model=CreateSessionOut)
def create_session(order_number: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return json_response(PaymentService(uow).create_session(order_number, me.id), 201)


@router.get("/payments/{payment_id}", tags=["Payments"], summary="Payment status (poll after checkout)", response_model=GetPaymentOut)
def get_payment(payment_id: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    payment, order = PaymentService(uow).find(payment_id, me.id)
    return json_response({**payment_view(payment, order), "orderStatus": order.status, "orderPaymentStatus": order.payment_status})


@router.post("/payments/{payment_id}/verify", tags=["Payments"], summary="Check the payment with the provider. The browser's success callback alone never marks an order paid",
             dependencies=[Depends(rate_limit("payment_verify", 60, 600))], response_model=VerifyOut)
def verify(payment_id: str, dto: VerifyIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    payment, order, result = PaymentService(uow).verify(
        payment_id, me.id, provider_order_id=dto.razorpay_order_id, provider_payment_id=dto.razorpay_payment_id, signature=dto.razorpay_signature,
    )
    return json_response({**payment_view(payment, order), "orderStatus": order.status, "orderPaymentStatus": order.payment_status, "outcome": result})


@router.post("/orders/{order_number}/payments/cancel", tags=["Payments"], summary="Give up on an unpaid order: it is cancelled and its stock released", response_model=CancelUnpaidOut)
def cancel_unpaid(order_number: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    order = PaymentService(uow).cancel_by_customer(order_number, me.id)
    return json_response({"orderNumber": order.order_number, "status": order.status, "paymentStatus": order.payment_status})


# ───────────── Razorpay webhook (authenticated by signature, not by session) ─────────────
@router.post("/webhooks/razorpay", tags=["Webhooks"], summary="Razorpay events. Signature over the exact bytes; duplicates are acknowledged and ignored", response_model=RazorpayWebhookOut)
async def razorpay_webhook(
    request: Request, x_razorpay_signature: str | None = Header(default=None), x_razorpay_event_id: str | None = Header(default=None),
):
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_WEBHOOK_BYTES:
            raise PayloadTooLarge()
    return await _handle_webhook(bytes(raw), x_razorpay_signature or "", x_razorpay_event_id)


async def _handle_webhook(raw: bytes, signature: str, event_id: str | None):
    from starlette.concurrency import run_in_threadpool

    def work() -> dict[str, str]:
        from clients.db_client import UnitOfWork as UoW

        # one transaction: the event row and its effects commit together, so a failure is retried by the provider
        with UoW() as uow:
            return PaymentService(uow).handle_webhook(raw, signature, event_id)

    return json_response(await run_in_threadpool(work))


# ───────────── staff ─────────────
def _audit(ctx: AdminContext, action: str, payment: Payment, order: Order, **after: Any) -> None:
    AuditService(ctx.uow.session).record(ctx, module="payments", action=action, entity_type="payment", entity_id=payment.id, entity_ref=order.order_number, after={"status": payment.status, **after})


@router.get("/admin/payments", tags=["Admin Payments"], summary="Payment attempts; filter failed ones or those that need review", response_model=ListPaymentsOut)
def list_payments(
    status: str | None = None, needs_review: bool | None = Query(default=None, alias="needsReview"), q: str | None = None, limit: int | None = None, cursor: str | None = None,
    ctx: AdminContext = Depends(require_permission("orders.read")),
):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    rows = PaymentRepo(ctx.uow.session).staff_page(statuses=status.split(",") if status else None, needs_review=needs_review, q=q, limit=lim, offset=off)
    data = [{**payment_view(p, o, staff=True), "customer": {"id": c.id, "fullName": c.full_name, "email": c.email}} for p, o, c in rows[:lim]]
    return json_response({"data": data, "page": page_info(lim, off, len(rows))})


@router.get("/admin/orders/{order_number}/payments", tags=["Admin Payments"], response_model=OrderPaymentsOut)
def order_payments(order_number: str, ctx: AdminContext = Depends(require_permission("orders.read"))):
    order = find_order(ctx.uow.session, order_number)
    rows = PaymentRepo(ctx.uow.session).attempts(order.id)
    return json_response({"data": [payment_view(p, order, staff=True) for p in rows]})


@router.post("/admin/orders/{order_number}/payments/{payment_id}/reconcile", tags=["Admin Payments"], summary="Ask the provider what happened to this attempt and sync it", response_model=ReconcileOut)
def reconcile(order_number: str, payment_id: str, ctx: AdminContext = Depends(require_permission("orders.manage"))):
    order = find_order(ctx.uow.session, order_number)
    service = PaymentService(ctx.uow)
    payment, _ = service.find(payment_id)
    if payment.order_id != order.id:
        raise PaymentNotFound()
    result = service.reconcile(payment.id)
    payment, order = service.find(payment_id)
    _audit(ctx, "payment.reconciled", payment, order, result=result)
    return json_response({**payment_view(payment, order, staff=True), "outcome": result, "orderPaymentStatus": order.payment_status})
