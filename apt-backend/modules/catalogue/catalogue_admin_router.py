"""Admin routes for M01/M02. Guarded by `require_permission` (dev token until M03)."""
from __future__ import annotations
from collections import defaultdict
from typing import Any
from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from utils.security_util import AdminContext, require_permission
from schemas.catalogue_schema import Brand
from modules.catalogue.catalogue_admin_service import AdminCatalogueService
from modules.catalogue.catalogue_service import CatalogueService
from modules.catalogue.catalogue_dto import ProductAdminOut, BrandCreate, BrandOut, BrandUpdate, CategoryCreate, CategoryOrderIn, CategoryUpdate, ImageOrderIn, ProductCreate, ProductImageIn, ProductUpdate, RelatedProductsIn, SpecFieldIn
from utils.route_util import TypedRoute
from modules.catalogue.catalogue_dto import CreateBrandOut, CreateCategoryOut, ListBrandsOut, ListCategoriesOut, ListProductsOut, SetSpecFieldsOut, UpdateBrandOut, UpdateCategoryOut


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


@router.get("/products", tags=["Admin Catalogue"], response_model=ListProductsOut)
def list_products(request: Request, ctx: AdminContext = Depends(require_permission("catalog.read"))):
    return _json(AdminCatalogueService(ctx).list_products(_params(request)))


@router.post("/products", tags=["Admin Catalogue"], status_code=201, response_model=ProductAdminOut)
def create_product(dto: ProductCreate, ctx: AdminContext = Depends(require_permission("catalog.write"))):
    out = AdminCatalogueService(ctx).create_product(dto)
    return _json(out, 201, out.version)


@router.get("/products/{product_id}", tags=["Admin Catalogue"], response_model=ProductAdminOut)
def get_product(product_id: str, ctx: AdminContext = Depends(require_permission("catalog.read"))):
    out = AdminCatalogueService(ctx).get_product(product_id)
    return _json(out, etag=out.version)


@router.patch("/products/{product_id}", tags=["Admin Catalogue"], response_model=ProductAdminOut)
def update_product(product_id: str, dto: ProductUpdate, if_match: str | None = Header(default=None), ctx: AdminContext = Depends(require_permission("catalog.write"))):
    out = AdminCatalogueService(ctx).update_product(product_id, dto, if_match)
    return _json(out, etag=out.version)


@router.delete("/products/{product_id}", tags=["Admin Catalogue"], status_code=204)
def delete_product(product_id: str, ctx: AdminContext = Depends(require_permission("catalog.write"))):
    AdminCatalogueService(ctx).delete_product(product_id)
    return Response(status_code=204)


@router.post("/products/{product_id}/start-sale", tags=["Admin Catalogue"], response_model=ProductAdminOut)
def start_sale(product_id: str, ctx: AdminContext = Depends(require_permission("catalog.publish"))):
    out = AdminCatalogueService(ctx).start_sale(product_id)
    return _json(out, etag=out.version)


@router.post("/products/{product_id}/stop-sale", tags=["Admin Catalogue"], response_model=ProductAdminOut)
def stop_sale(product_id: str, ctx: AdminContext = Depends(require_permission("catalog.publish"))):
    out = AdminCatalogueService(ctx).stop_sale(product_id)
    return _json(out, etag=out.version)


@router.post("/products/{product_id}/images", tags=["Admin Catalogue"], status_code=201, response_model=ProductAdminOut)
def add_image(product_id: str, dto: ProductImageIn, ctx: AdminContext = Depends(require_permission("catalog.write"))):
    return _json(AdminCatalogueService(ctx).add_image(product_id, dto), 201)


@router.put("/products/{product_id}/images/order", tags=["Admin Catalogue"], response_model=ProductAdminOut)
def reorder_images(product_id: str, dto: ImageOrderIn, ctx: AdminContext = Depends(require_permission("catalog.write"))):
    return _json(AdminCatalogueService(ctx).reorder_images(product_id, dto.ordered_media_ids))


@router.delete("/products/{product_id}/images/{media_id}", tags=["Admin Catalogue"], response_model=ProductAdminOut)
def remove_image(product_id: str, media_id: str, ctx: AdminContext = Depends(require_permission("catalog.write"))):
    return _json(AdminCatalogueService(ctx).remove_image(product_id, media_id))


@router.put("/products/{product_id}/related", tags=["Admin Catalogue"], response_model=ProductAdminOut)
def set_related(product_id: str, dto: RelatedProductsIn, ctx: AdminContext = Depends(require_permission("catalog.write"))):
    return _json(AdminCatalogueService(ctx).set_related(product_id, dto.product_ids))


@router.get("/categories", tags=["Admin Catalogue"], response_model=ListCategoriesOut)
def list_categories(ctx: AdminContext = Depends(require_permission("catalog.read"))):
    return _json({"data": AdminCatalogueService(ctx).list_categories()})


@router.post("/categories", tags=["Admin Catalogue"], status_code=201, response_model=CreateCategoryOut)
def create_category(dto: CategoryCreate, ctx: AdminContext = Depends(require_permission("category.write"))):
    out = AdminCatalogueService(ctx).create_category(dto)
    return _json(out, 201, out.version)


@router.put("/categories/order", tags=["Admin Catalogue"], status_code=204)
def reorder_categories(dto: CategoryOrderIn, ctx: AdminContext = Depends(require_permission("category.write"))):
    AdminCatalogueService(ctx).reorder_categories(dto)
    return Response(status_code=204)


@router.patch("/categories/{category_id}", tags=["Admin Catalogue"], response_model=UpdateCategoryOut)
def update_category(category_id: str, dto: CategoryUpdate, if_match: str | None = Header(default=None), ctx: AdminContext = Depends(require_permission("category.write"))):
    out = AdminCatalogueService(ctx).update_category(category_id, dto, if_match)
    return _json(out, etag=out.version)


@router.delete("/categories/{category_id}", tags=["Admin Catalogue"], status_code=204)
def delete_category(category_id: str, ctx: AdminContext = Depends(require_permission("category.write"))):
    AdminCatalogueService(ctx).delete_category(category_id)
    return Response(status_code=204)


@router.put("/categories/{category_id}/spec-fields", tags=["Admin Catalogue"], response_model=SetSpecFieldsOut)
def set_spec_fields(category_id: str, fields: list[SpecFieldIn], if_match: str | None = Header(default=None), ctx: AdminContext = Depends(require_permission("category.write"))):
    out = AdminCatalogueService(ctx).set_spec_fields(category_id, fields, if_match)
    return _json(out, etag=out.version)


@router.get("/brands", tags=["Admin Catalogue"], response_model=ListBrandsOut)
def list_brands(ctx: AdminContext = Depends(require_permission("catalog.read"))):
    return _json({"data": CatalogueService(ctx.uow.session).brands(include_disabled=True)})


@router.post("/brands", tags=["Admin Catalogue"], status_code=201, response_model=CreateBrandOut)
def create_brand(dto: BrandCreate, ctx: AdminContext = Depends(require_permission("brand.write"))):
    b = AdminCatalogueService(ctx).create_brand(dto)
    return _json(_brand_out(b), 201, b.version)


@router.patch("/brands/{brand_id}", tags=["Admin Catalogue"], response_model=UpdateBrandOut)
def update_brand(brand_id: str, dto: BrandUpdate, if_match: str | None = Header(default=None), ctx: AdminContext = Depends(require_permission("brand.write"))):
    b = AdminCatalogueService(ctx).update_brand(brand_id, dto, if_match)
    return _json(_brand_out(b), etag=b.version)


@router.delete("/brands/{brand_id}", tags=["Admin Catalogue"], status_code=204)
def delete_brand(brand_id: str, ctx: AdminContext = Depends(require_permission("brand.write"))):
    AdminCatalogueService(ctx).delete_brand(brand_id)
    return Response(status_code=204)
