"""Admin routes for the storefront (popular products, drafts, versions)."""
from __future__ import annotations
from collections import defaultdict
from typing import Any
from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from utils.security_util import AdminContext, require_permission
from schemas.catalogue_schema import Brand
from modules.catalogue.catalogue_admin_service import AdminCatalogueService
from modules.storefront.storefront_admin_service import StorefrontAdminService
from modules.catalogue.catalogue_dto import BrandOut, PopularOrderIn, StorefrontDraftIn
from utils.route_util import TypedRoute
from modules.catalogue.catalogue_dto import ApplyDraftOut, GetDraftOut, RequestApplyOut, SaveDraftOut, SetPopularOut, StorefrontVersionsOut
from utils.exceptions import ValidationFailed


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


@router.put("/storefront/popular-products", tags=["Admin Storefront"], response_model=SetPopularOut)
def set_popular(dto: PopularOrderIn, ctx: AdminContext = Depends(require_permission("storefront.draft.write"))):
    return _json({"orderedProductIds": AdminCatalogueService(ctx).set_popular_order(dto.ordered_product_ids)})


@router.get("/storefront/drafts/{type_}", tags=["Admin Storefront"], response_model=GetDraftOut)
def get_draft(type_: str, ctx: AdminContext = Depends(require_permission("storefront.draft.write"))):
    return _json(StorefrontAdminService(ctx).get_draft(type_))


@router.put("/storefront/drafts/{type_}", tags=["Admin Storefront"], response_model=SaveDraftOut)
def save_draft(type_: str, dto: StorefrontDraftIn, if_match: str | None = Header(default=None), ctx: AdminContext = Depends(require_permission("storefront.draft.write"))):
    from modules.catalogue.catalogue_admin_service import parse_if_match

    return _json(StorefrontAdminService(ctx).save_draft(type_, dto.content, parse_if_match(if_match) if if_match else None))


@router.delete("/storefront/drafts/{type_}", tags=["Admin Storefront"], status_code=204)
def discard_draft(type_: str, ctx: AdminContext = Depends(require_permission("storefront.draft.write"))):
    StorefrontAdminService(ctx).discard_draft(type_)
    return Response(status_code=204)


@router.post("/storefront/drafts/{type_}/apply/request", tags=["Admin Storefront"], status_code=202, summary="Email an OTP to the acting staff member", response_model=RequestApplyOut)
def request_apply(type_: str, ctx: AdminContext = Depends(require_permission("storefront.apply"))):
    return _json(StorefrontAdminService(ctx).request_apply_otp(type_), 202)


@router.post("/storefront/drafts/{type_}/apply", tags=["Admin Storefront"], summary="Publish the draft (needs the emailed OTP)", response_model=ApplyDraftOut)
def apply_draft(type_: str, body: dict, ctx: AdminContext = Depends(require_permission("storefront.apply"))):
    version, cid, code = body.get("expectedDraftVersion"), body.get("challengeId"), body.get("code")
    missing = [k for k, v, t in (("expectedDraftVersion", version, int), ("challengeId", cid, str), ("code", code, str)) if not isinstance(v, t)]
    if missing:
        raise ValidationFailed("expectedDraftVersion, challengeId and code are required.", details=[{"field": m, "code": "REQUIRED", "message": "Required."} for m in missing])
    return _json(StorefrontAdminService(ctx).apply(type_, version, cid, code))


@router.get("/storefront/versions/{type_}", tags=["Admin Storefront"], response_model=StorefrontVersionsOut)
def storefront_versions(type_: str, ctx: AdminContext = Depends(require_permission("storefront.draft.write"))):
    return _json({"data": StorefrontAdminService(ctx).versions(type_)})
