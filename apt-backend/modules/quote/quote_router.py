"""Bulk quotes: public submit, customer view, staff queue + response (FR-034)."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from clients.db_client import UnitOfWork, get_uow
from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.ratelimit_util import rate_limit
from utils.security_util import AdminContext, CustomerContext, get_customer, get_optional_customer, require_permission
from modules.quote.quote_service import QuoteAdminService, QuoteService, quote_view
from utils.route_util import TypedRoute
from modules.quote.quote_dto import AdminCloseOut, AdminQuoteOut, AdminQuoteStatsOut, AdminQuotesOut, AdminRespondOut, MyQuoteOut, MyQuotesOut, QuoteInfoOut, SubmitQuoteOut
from modules.quote.quote_dto import QuoteCloseIn, QuoteIn, QuoteRespondIn
from modules.quote.quote_exceptions import QuoteNotFound

router = APIRouter(route_class=TypedRoute)


def _json(data: Any, status: int = 200) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@router.get("/quotes/info", tags=["Quotes"], summary="What the quote form asks for and when to expect a reply (FR-073)", response_model=QuoteInfoOut)
def quote_info():
    from config import AppConfig
    from modules.quote.quote_service import TIMELINES, sla_text

    hours = AppConfig.get().quote_sla_hours
    return _json({
        "slaHours": hours, "slaText": sla_text(hours), "message": f"We reply to bulk quote requests within {sla_text(hours)}.", "timelines": list(TIMELINES),
        "fields": [{"name": n, "required": r} for n, r in (("company", True), ("contactName", True), ("phone", True), ("email", True), ("gstin", False), ("items", True), ("timeline", True), ("deliveryLocation", False), ("notes", False))],
        "customBuildNote": "For a custom drone build, add a line marked as a custom build instead of choosing a product and describe it in the notes. Add one line per product you need, each with its own quantity.",
    })


@router.post("/quotes", tags=["Quotes"], status_code=201, summary="Request a bulk quote (public; emails an acknowledgement with a reference)", dependencies=[Depends(rate_limit("quote", 5, 3600))], response_model=SubmitQuoteOut)
def submit_quote(dto: QuoteIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext | None = Depends(get_optional_customer)):
    q = QuoteService(uow.session, uow).submit(dto.model_dump(), me.id if me else None)
    return _json({"reference": q.reference, "status": q.status}, 201)


@router.get("/me/quotes", tags=["Quotes"], response_model=MyQuotesOut)
def my_quotes(uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return _json({"data": QuoteService(uow.session).for_customer_id(me.id)})


@router.get("/me/quotes/{reference}", tags=["Quotes"], response_model=MyQuoteOut)
def my_quote(reference: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    svc = QuoteService(uow.session)
    for q in svc.for_customer_id(me.id):
        if q["reference"] == reference.upper():
            return _json(q)
    raise QuoteNotFound()  # never reveal other customers' quotes


# ───────────── staff (Owner/Admin + Inventory Manager) ─────────────
@router.get("/admin/quotes", tags=["Admin Quotes"], summary="Bulk quote requests", response_model=AdminQuotesOut)
def admin_quotes(status: Literal["new", "quoted", "closed"] | None = None, q: str | None = None, overdue: bool = False, limit: int | None = None, cursor: str | None = None, ctx: AdminContext = Depends(require_permission("quotes.read"))):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    rows = QuoteService(ctx.uow.session).list_admin(status, q, lim, off, overdue)
    return _json({"data": rows[:lim], "page": page_info(lim, off, len(rows))})


@router.get("/admin/quotes/stats", tags=["Admin Quotes"], summary="Counts by status, overdue requests and average response time", response_model=AdminQuoteStatsOut)
def admin_quote_stats(ctx: AdminContext = Depends(require_permission("quotes.read"))):
    from modules.b2b.b2b_overview_service import quote_stats

    return _json(quote_stats(ctx.uow.session))


@router.get("/admin/quotes/{reference}", tags=["Admin Quotes"], response_model=AdminQuoteOut)
def admin_quote(reference: str, ctx: AdminContext = Depends(require_permission("quotes.read"))):
    svc = QuoteService(ctx.uow.session)
    q = svc.by_reference(reference)
    return _json(quote_view(q, svc._resp(q), svc.repo.list_items(q.id)))


@router.post("/admin/quotes/{reference}/respond", tags=["Admin Quotes"], summary="Send a structured quote to the buyer", response_model=AdminRespondOut)
def admin_respond(reference: str, dto: QuoteRespondIn, ctx: AdminContext = Depends(require_permission("quotes.respond"))):
    return _json(QuoteAdminService(ctx).respond(reference, dto.unit_price_paise, dto.quantity, dto.valid_until, dto.terms))


@router.post("/admin/quotes/{reference}/close", tags=["Admin Quotes"], response_model=AdminCloseOut)
def admin_close(reference: str, dto: QuoteCloseIn, ctx: AdminContext = Depends(require_permission("quotes.respond"))):
    return _json(QuoteAdminService(ctx).close(reference, dto.reason))
