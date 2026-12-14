"""Admin routes for the shipping settings."""
from __future__ import annotations
from typing import Any
from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from utils.security_util import AdminContext, require_permission
from modules.audit.audit_service import AuditService
from clients.shipping_client import ShippingSettingsService
from utils.route_util import TypedRoute
from modules.marketing.marketing_dto import GetShippingSettingsOut, PutShippingSettingsOut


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


@router.get("/settings/shipping", tags=["Admin Settings"], summary="Free-shipping threshold, weight slabs, ETA and blocked PIN prefixes", response_model=GetShippingSettingsOut)
def get_shipping_settings(ctx: AdminContext = Depends(require_permission("settings.write"))):
    return _json(ShippingSettingsService(ctx.uow.session).get())


@router.put("/settings/shipping", tags=["Admin Settings"], response_model=PutShippingSettingsOut)
def put_shipping_settings(body: dict, ctx: AdminContext = Depends(require_permission("settings.write"))):
    svc = ShippingSettingsService(ctx.uow.session)
    before = svc.get()
    after = svc.save(body)
    AuditService(ctx.uow.session).record(ctx, module="settings", action="shipping.updated", entity_type="settings", entity_id="shipping", before=before, after=after)
    return _json(after)
