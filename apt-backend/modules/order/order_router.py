"""/me/orders and /me/replacements — a customer's order history, tracking, invoices, cancellation, reorder and replacements."""
from __future__ import annotations

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from utils.file_delivery_util import deliver_file

from config import AppConfig
from clients.db_client import UnitOfWork, get_uow
from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.ratelimit_util import rate_limit
from utils.security_util import CustomerContext, get_customer
from modules.checkout.checkout_cart_service import CartService
from modules.order.order_invoice_service import InvoiceService, invoice_pdf
from modules.order.order_repo import OrderRepo
from modules.order.order_replacement_service import ReplacementService
from modules.order.order_service import OrderWorkflowService, find_order
from modules.order.order_view_service import OrderViews
from modules.order.order_workflow_service import Actor
from utils.route_util import TypedRoute
from modules.order.order_dto import OrderDetailOut, CreateReplacementOut, MyOrdersOut, MyReplacementOut, MyReplacementsOut, MyTrackingOut, ProvideInformationOut, ReorderOut, ReorderPreviewOut, UploadEvidenceOut
from modules.order.order_dto import CancelIn, InformationIn, ReplacementIn
from modules.order.order_exceptions import EvidenceNotFound, NotReorderable
from utils.exceptions import FileTooLarge
from utils.exceptions import AppException

router = APIRouter(route_class=TypedRoute, prefix="/me")
OrderStatus = Literal["placed", "processing", "packed", "shipped", "delivered", "cancelled", "replaced"]
ReplacementReason = Literal["damaged_on_arrival", "product_fault", "wrong_item", "other_eligible"]


def json_response(data: Any, status: int = 200) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True, exclude_unset=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    return resp


def file_response(data: bytes, media_type: str, filename: str) -> Response:
    """Stored privately; the client receives a short-lived signed URL (see utils/file_delivery_util.py)."""
    return deliver_file(data, filename, media_type, folder="orders")


def evidence_response(row) -> Response:
    """A signed link to the photo: new uploads live in object storage; older rows still hold the bytes in the database."""
    name = f"{row.id}.{row.content_type.split('/')[1]}"
    if row.storage_key:
        from clients.storage_client import get_storage
        from datetime import datetime, timezone

        url, exp = get_storage().signed_url(row.storage_key, filename=name, content_type=row.content_type)
        body = {"url": url, "filename": name, "contentType": row.content_type, "sizeBytes": row.size_bytes, "expiresAt": datetime.fromtimestamp(exp, timezone.utc).isoformat().replace("+00:00", "Z")}
        resp = JSONResponse(body)
        resp.headers["Cache-Control"] = "no-store"
        return resp
    return file_response(row.data, row.content_type, name)


def _actor(me: CustomerContext) -> Actor:
    return Actor("customer", me.id, me.full_name)


# ───────────── orders ─────────────
@router.get("/orders", tags=["Orders"], summary="My orders, newest first (FR-040)", response_model=MyOrdersOut)
def my_orders(
    status: OrderStatus | None = None, start: date | None = None, end: date | None = None, q: str | None = None, limit: int | None = None, cursor: str | None = None,
    uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer),
):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    data, fetched = OrderViews(uow.session).customer_list(me.id, status=status, start=start, end=end, q=q, limit=lim, offset=off)
    return json_response({"data": data, "page": page_info(lim, off, fetched)})


@router.get("/orders/{order_number}", tags=["Orders"], summary="Order detail with timeline, shipments, invoice and replacement eligibility", response_model=OrderDetailOut)
def my_order(order_number: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return json_response(OrderViews(uow.session).customer_detail(find_order(uow.session, order_number, me.id)))


@router.get("/orders/{order_number}/tracking", tags=["Orders"], summary="Carrier, tracking number and scan history (FR-039)", response_model=MyTrackingOut)
def my_tracking(order_number: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return json_response(OrderViews(uow.session).tracking(find_order(uow.session, order_number, me.id)))


@router.get("/orders/{order_number}/invoice", tags=["Orders"], summary="GST invoice PDF (FR-041)")
def my_invoice(order_number: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    invoice = InvoiceService(uow.session).get(find_order(uow.session, order_number, me.id).id)
    return file_response(invoice_pdf(invoice.snapshot), "application/pdf", f"{invoice.number.replace('/', '-')}.pdf")


@router.post("/orders/{order_number}/cancel", tags=["Orders"], summary="Cancel an order that has not been paid yet", response_model=OrderDetailOut)
def cancel_my_order(order_number: str, dto: CancelIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    order = OrderWorkflowService(uow, _actor(me)).cancel_by_customer(order_number, me.id, dto.reason)
    return json_response(OrderViews(uow.session).customer_detail(order))


def _reorderable(uow: UnitOfWork, order_number: str, customer_id: str):
    order = find_order(uow.session, order_number, customer_id)
    if order.kind != "sale":
        raise NotReorderable()
    return order


@router.get("/orders/{order_number}/reorder", tags=["Orders"], summary="Current price and stock for a past order, shown before adding to cart (FR-045)", response_model=ReorderPreviewOut)
def reorder_preview(order_number: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return json_response(OrderViews(uow.session).reorder_preview(_reorderable(uow, order_number, me.id)))


@router.post("/orders/{order_number}/reorder", tags=["Orders"], summary="Add the items that can still be bought to my cart at current prices", response_model=ReorderOut)
def reorder(order_number: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    preview = OrderViews(uow.session).reorder_preview(_reorderable(uow, order_number, me.id))
    carts = CartService(uow.session)
    cart, _ = carts.get_or_create(customer_id=me.id)
    added, skipped = [], []
    for item in preview.items:
        if item.available_quantity < 1:
            skipped.append({"productId": item.product_id, "name": item.name, "reason": item.state})
            continue
        try:
            carts.add_item(cart, item.product_id, item.available_quantity, me.id)
            added.append({"productId": item.product_id, "name": item.name})
        except AppException as exc:
            skipped.append({"productId": item.product_id, "name": item.name, "reason": exc.code})
    return json_response({**preview.model_dump(by_alias=True, exclude_unset=True), "added": added, "skipped": skipped, "cart": carts.view(cart, me.id)})


# ───────────── replacements ─────────────
async def evidence_body(request: Request) -> bytes:
    """The raw file is the request body; stop reading as soon as it is over the limit."""
    limit = AppConfig.get().evidence_max_bytes
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > limit:
            raise FileTooLarge(f"Photos can be up to {limit // (1024 * 1024)} MB.")
    return bytes(data)


@router.post("/replacements/evidence", tags=["Replacements"], status_code=201, summary="Upload one photo (raw JPEG/PNG/WebP body)", dependencies=[Depends(rate_limit("evidence", 30, 600))], response_model=UploadEvidenceOut)
def upload_evidence(uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer), data: bytes = Depends(evidence_body)):
    row = ReplacementService(uow, _actor(me)).upload_evidence(me.id, data)
    return json_response({"id": row.id, "contentType": row.content_type, "sizeBytes": row.size_bytes}, 201)


@router.get("/replacements/evidence/{evidence_id}", tags=["Replacements"])
def my_evidence(evidence_id: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    row = OrderRepo(uow.session).get_evidence(evidence_id)
    if row is None or row.customer_id != me.id:
        raise EvidenceNotFound()
    return evidence_response(row)


@router.get("/replacements", tags=["Replacements"], summary="My replacement requests", response_model=MyReplacementsOut)
def my_replacements(limit: int | None = None, cursor: str | None = None, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    rows = OrderRepo(uow.session).customer_replacements(me.id, lim, off)
    views = OrderViews(uow.session)
    return json_response({"data": [views.replacement(r) for r in rows[:lim]], "page": page_info(lim, off, len(rows))})


@router.post("/replacements", tags=["Replacements"], status_code=201, summary="Request a replacement for a delivered item (FR-043)", response_model=CreateReplacementOut)
def create_replacement(dto: ReplacementIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    request = ReplacementService(uow, _actor(me)).create(me.id, **dto.model_dump())
    return json_response(OrderViews(uow.session).replacement(request), 201)


@router.get("/replacements/{reference}", tags=["Replacements"], response_model=MyReplacementOut)
def my_replacement(reference: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return json_response(OrderViews(uow.session).replacement(ReplacementService(uow, _actor(me)).find(reference, me.id)))


@router.post("/replacements/{reference}/information", tags=["Replacements"], summary="Answer a request for more information", response_model=ProvideInformationOut)
def provide_information(reference: str, dto: InformationIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    request = ReplacementService(uow, _actor(me)).provide_information(reference, me.id, dto.message, dto.evidence_ids)
    return json_response(OrderViews(uow.session).replacement(request))
