"""Admin routes for deals."""
from __future__ import annotations
from collections import defaultdict
from typing import Any
from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from utils.security_util import AdminContext, require_permission
from schemas.catalogue_schema import Brand
from modules.marketing.marketing_deal_service import DealService
from modules.catalogue.catalogue_dto import BrandOut, DealIn, DealUpdate
from utils.route_util import TypedRoute
from modules.catalogue.catalogue_dto import ActivateDealOut, CreateDealOut, DeactivateDealOut, ListDealsOut, UpdateDealOut


router = APIRouter(route_class=TypedRoute, prefix="/admin")


def _json(data: Any, status: int = 200, etag: int | None = None) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    if etag is not None:
        resp.headers["ETag"] = f'"{etag}"'
    return resp


def _params(request: Request) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for k, v in request.query_params.multi_items():
        out[k].append(v)
    return dict(out)


def _brand_out(b: Brand) -> BrandOut:
    return BrandOut(id=b.id, name=b.name, slug=b.slug, enabled=b.enabled, updated_at=b.updated_at, version=b.version)


@router.get("/deals", tags=["Admin Marketing"], response_model=ListDealsOut)
def list_deals(state: str | None = None, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    return _json({"data": DealService(ctx).list(state)})


@router.post("/deals", tags=["Admin Marketing"], status_code=201, response_model=CreateDealOut)
def create_deal(dto: DealIn, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    out = DealService(ctx).create(dto)
    return _json(out, 201, out.version)


@router.patch("/deals/{deal_id}", tags=["Admin Marketing"], response_model=UpdateDealOut)
def update_deal(deal_id: str, dto: DealUpdate, if_match: str | None = Header(default=None), ctx: AdminContext = Depends(require_permission("marketing.write"))):
    out = DealService(ctx).update(deal_id, dto, if_match)
    return _json(out, etag=out.version)


@router.post("/deals/{deal_id}/activate", tags=["Admin Marketing"], response_model=ActivateDealOut)
def activate_deal(deal_id: str, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    out = DealService(ctx).set_active(deal_id, True)
    return _json(out, etag=out.version)


@router.post("/deals/{deal_id}/deactivate", tags=["Admin Marketing"], response_model=DeactivateDealOut)
def deactivate_deal(deal_id: str, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    out = DealService(ctx).set_active(deal_id, False)
    return _json(out, etag=out.version)


@router.delete("/deals/{deal_id}", tags=["Admin Marketing"], status_code=204)
def delete_deal(deal_id: str, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    DealService(ctx).delete(deal_id)
    return Response(status_code=204)
