"""Admin routes for M04: coupons, abandoned carts + offers, shipping settings."""
from __future__ import annotations
from datetime import date
from typing import Any, Literal
from fastapi import APIRouter, Depends, Header, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.security_util import AdminContext, require_permission
from modules.analytics.analytics_period_util import bounds, parse_range
from modules.marketing.marketing_abandoned_service import AbandonedCartService, abandoned_stats
from modules.marketing.marketing_coupon_service import CouponAdminService
from utils.route_util import TypedRoute
from modules.marketing.marketing_dto import AbandonedCartStatsOut, ActivateCouponOut, CouponRedemptionsOut, CreateCouponOut, DeactivateCouponOut, DetectAbandonedOut, GetAbandonedOut, ListAbandonedOut, ListCouponsOut, PatchCouponOut, PreviewOfferOut, RetryOfferOut, SendOfferOut
from modules.marketing.marketing_dto import CouponIn, CouponPatch, OfferIn
from utils.exceptions import IdempotencyKeyRequired


router = APIRouter(route_class=TypedRoute, prefix="/admin")


def _json(data: Any, status: int = 200, etag: int | None = None) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    if etag is not None:
        resp.headers["ETag"] = f'"{etag}"'
    return resp


def _elig(d: dict) -> dict:
    if d.get("eligibility") is not None:
        d["eligibility"] = {"category_ids": d["eligibility"]["category_ids"], "product_ids": d["eligibility"]["product_ids"]}
    return d


@router.get("/coupons", tags=["Admin Marketing"], response_model=ListCouponsOut)
def list_coupons(state: Literal["active", "inactive", "expired", "scheduled", "exhausted"] | None = None, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    return _json({"data": CouponAdminService(ctx).list(state)})


@router.post("/coupons", tags=["Admin Marketing"], status_code=201, response_model=CreateCouponOut)
def create_coupon(dto: CouponIn, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    v = CouponAdminService(ctx).create(_elig(dto.model_dump()))
    return _json(v, 201, v["version"])


@router.patch("/coupons/{coupon_id}", tags=["Admin Marketing"], summary="Edit (the code is locked once the coupon has been used)", response_model=PatchCouponOut)
def patch_coupon(coupon_id: str, dto: CouponPatch, if_match: str | None = Header(default=None), ctx: AdminContext = Depends(require_permission("marketing.write"))):
    v = CouponAdminService(ctx).update(coupon_id, _elig(dto.model_dump(exclude_unset=True)), if_match)
    return _json(v, etag=v["version"])


@router.post("/coupons/{coupon_id}/activate", tags=["Admin Marketing"], response_model=ActivateCouponOut)
def activate_coupon(coupon_id: str, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    v = CouponAdminService(ctx).set_active(coupon_id, True)
    return _json(v, etag=v["version"])


@router.post("/coupons/{coupon_id}/deactivate", tags=["Admin Marketing"], response_model=DeactivateCouponOut)
def deactivate_coupon(coupon_id: str, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    v = CouponAdminService(ctx).set_active(coupon_id, False)
    return _json(v, etag=v["version"])


@router.get("/coupons/{coupon_id}/redemptions", tags=["Admin Marketing"], response_model=CouponRedemptionsOut)
def coupon_redemptions(coupon_id: str, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    return _json({"data": CouponAdminService(ctx).redemptions(coupon_id)})


@router.get("/carts/abandoned", tags=["Admin Marketing"], summary="Abandoned and offered carts (FR-037)", response_model=ListAbandonedOut)
def list_abandoned(state: Literal["abandoned", "offered", "recovered", "expired"] | None = None, limit: int | None = None, cursor: str | None = None, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    data, fetched = AbandonedCartService(ctx).list(state, lim, off)
    return _json({"data": data, "page": page_info(lim, off, fetched)})


@router.get("/carts/abandoned/stats", tags=["Admin Marketing"], summary="Abandonment rate, offers sent and redeemed, recovered carts, products left behind (FR-061)", response_model=AbandonedCartStatsOut)
def abandoned_cart_stats(
    period: str | None = None, start: date | None = Query(default=None, alias="from"), end: date | None = Query(default=None, alias="to"), limit: int = Query(default=10, ge=1, le=50),
    ctx: AdminContext = Depends(require_permission("marketing.write")),
):
    a, b = parse_range(period, start, end)
    return _json(abandoned_stats(ctx.uow.session, *bounds(a, b), limit) | {"period": {"from": a, "to": b}})


@router.post("/carts/abandoned/detect", tags=["Admin Marketing"], summary="Flag idle carts now (normally a scheduled job)", response_model=DetectAbandonedOut)
def detect_abandoned(ctx: AdminContext = Depends(require_permission("marketing.write"))):
    return _json({"flagged": AbandonedCartService(ctx).detect()})


@router.get("/carts/abandoned/{ab_id}", tags=["Admin Marketing"], response_model=GetAbandonedOut)
def get_abandoned(ab_id: str, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    return _json(AbandonedCartService(ctx).get(ab_id))


@router.post("/carts/abandoned/{ab_id}/offer/preview", tags=["Admin Marketing"], summary="Show the discount and resulting cart value before sending", response_model=PreviewOfferOut)
def preview_offer(ab_id: str, dto: OfferIn, ctx: AdminContext = Depends(require_permission("cart_recovery.offer"))):
    return _json(AbandonedCartService(ctx).preview(ab_id, dto.discount_type, dto.value))


@router.post("/carts/abandoned/{ab_id}/offer", tags=["Admin Marketing"], status_code=201, summary="Make an offer: emails a signed, expiring link to the customer", response_model=SendOfferOut)
def send_offer(ab_id: str, dto: OfferIn, idempotency_key: str | None = Header(default=None), ctx: AdminContext = Depends(require_permission("cart_recovery.offer"))):
    if not idempotency_key:
        raise IdempotencyKeyRequired("Send an Idempotency-Key header.")
    return _json(AbandonedCartService(ctx).send(ab_id, dto.discount_type, dto.value), 201)


@router.post("/carts/abandoned/{ab_id}/offer/retry", tags=["Admin Marketing"], summary="Retry an offer whose email failed", response_model=RetryOfferOut)
def retry_offer(ab_id: str, ctx: AdminContext = Depends(require_permission("cart_recovery.offer"))):
    return _json(AbandonedCartService(ctx).retry(ab_id))
