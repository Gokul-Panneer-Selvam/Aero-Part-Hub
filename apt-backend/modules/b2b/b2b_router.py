"""B2B: volume price tiers (FR-076), GSTIN details (FR-074) and the Owner/Admin B2B overview (FR-075)."""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from clients.db_client import UnitOfWork, get_uow
from utils.ratelimit_util import rate_limit
from utils.security_util import AdminContext, CustomerContext, get_optional_customer, require_permission
from modules.analytics.analytics_period_util import parse_range
from modules.b2b import b2b_overview_service as b2b_overview
from clients.gstin_client import describe
from modules.b2b.b2b_service import AdminTierService, PublicTierService
from utils.route_util import TypedRoute
from modules.b2b.b2b_dto import AdminGetTiersOut, AdminOverviewOut, AdminPutTiersOut, GstinDetailsOut, ProductTiersOut
from modules.b2b.b2b_dto import TiersIn

router = APIRouter(route_class=TypedRoute)


def _json(data: Any, status: int = 200) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@router.get("/products/{id_or_slug}/price-tiers", tags=["B2B"], summary="Volume pricing for this product: shown to Business Buyers (tagged, or everyone if the owner chose that)", response_model=ProductTiersOut)
def product_tiers(id_or_slug: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext | None = Depends(get_optional_customer)):
    return _json(PublicTierService(uow.session).for_product(id_or_slug, me.id if me else None))


@router.get("/gstin/{gstin}", tags=["B2B"], summary="Check a GSTIN and read its state and PAN; legal name and address only if a GST-portal provider is configured", dependencies=[Depends(rate_limit("gstin", 60, 600))], response_model=GstinDetailsOut)
def gstin_details(gstin: str):
    return _json(describe(gstin))


@router.get("/admin/products/{product_id}/price-tiers", tags=["Admin B2B"], summary="Bulk price tiers of a product", response_model=AdminGetTiersOut)
def admin_get_tiers(product_id: str, ctx: AdminContext = Depends(require_permission("catalog.read"))):
    return _json(AdminTierService(ctx).get(product_id))


@router.put("/admin/products/{product_id}/price-tiers", tags=["Admin B2B"], summary="Replace the tiers (e.g. 10+ units 5% off, 50+ units 10% off); an empty list removes them", response_model=AdminPutTiersOut)
def admin_put_tiers(product_id: str, dto: TiersIn, ctx: AdminContext = Depends(require_permission("catalog.write"))):
    return _json(AdminTierService(ctx).replace(product_id, [t.model_dump() for t in dto.tiers]))


@router.get("/admin/b2b/overview", tags=["Admin B2B"], summary="Business buyers, B2B orders and revenue, bulk quote pipeline, top buyers", response_model=AdminOverviewOut)
def admin_overview(period: str | None = None, start: date | None = Query(default=None, alias="from"), end: date | None = Query(default=None, alias="to"), ctx: AdminContext = Depends(require_permission("customers.read"))):
    a, b = parse_range(period, start, end)
    return _json(b2b_overview.overview(ctx.uow.session, a, b))
