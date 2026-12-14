"""Public storefront routes (no auth): catalogue, search, categories, brands, deals, homepage content."""
from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.encoders import jsonable_encoder

from clients.cache_client import get_cache
from clients.db_client import UnitOfWork, get_uow
from modules.catalogue.catalogue_service import CatalogueService
from modules.storefront.storefront_service import StorefrontService
from utils.route_util import TypedRoute
from modules.catalogue.catalogue_dto import BrandsOut, CatalogueCategoryOut, CatalogueListProductsOut, CatalogueProductDetailOut, CategoriesOut, DealsOut, ProductRelatedOut, ProductReviewsOut, StorefrontConfigOut, StorefrontHomeOut, StorefrontNavigationOut, SuggestionsOut
from modules.catalogue.catalogue_exceptions import QueryTooShort

router = APIRouter(route_class=TypedRoute)
CACHE_LIST = "public, max-age=30, stale-while-revalidate=120"
CACHE_STATIC = "public, max-age=60, stale-while-revalidate=300"


def _params(request: Request) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for k, v in request.query_params.multi_items():
        out[k].append(v)
    return dict(out)


def _json(data, cache: str | None = None, status: int = 200) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    if cache:
        resp.headers["Cache-Control"] = cache
    return resp


def _cached(request: Request, ttl: int, header: str, build) -> JSONResponse:
    """Read-through cache for public GETs. The key is the path plus the sorted query string; an admin write bumps the "public" version."""
    cache = get_cache()
    key = f"{request.url.path}?{'&'.join(sorted(f'{k}={v}' for k, v in request.query_params.multi_items()))}"
    body = cache.get_json("public", key)
    if body is None:
        built = build()
        if isinstance(built, Response):  # a redirect (renamed product) is answered as is and not cached
            return built
        body = jsonable_encoder(built, by_alias=True)
        cache.set_json("public", key, body, ttl)
    resp = JSONResponse(body)
    resp.headers["Cache-Control"] = header
    return resp


@router.get("/products", tags=["Catalogue"], summary="List / search / filter saleable products", response_model=CatalogueListProductsOut)
def list_products(request: Request, uow: UnitOfWork = Depends(get_uow)):
    return _cached(request, 30, CACHE_LIST, lambda: CatalogueService(uow.session).list_products(_params(request)))


@router.get("/products/suggestions", tags=["Catalogue"], summary="Typeahead suggestions (FR-001)", response_model=SuggestionsOut)
def suggestions(q: str = "", uow: UnitOfWork = Depends(get_uow)):
    q = q.strip()
    if len(q) < 2:
        raise QueryTooShort("Type at least 2 characters.", details=[{"field": "q", "code": "MIN_LENGTH", "message": "At least 2 characters."}])
    return _json(CatalogueService(uow.session).suggestions(q), "public, max-age=15")


@router.get("/products/{id_or_slug}", tags=["Catalogue"], summary="Product detail", response_model=CatalogueProductDetailOut)
def product_detail(id_or_slug: str, request: Request, uow: UnitOfWork = Depends(get_uow)):
    def build():
        result = CatalogueService(uow.session).detail_or_redirect(id_or_slug)
        return RedirectResponse(f"{request.url.path.rsplit('/', 1)[0]}/{result}", status_code=308) if isinstance(result, str) else result

    return _cached(request, 30, CACHE_LIST, build)


@router.get("/products/{id_or_slug}/reviews", tags=["Catalogue"], summary="Published reviews", response_model=ProductReviewsOut)
def product_reviews(id_or_slug: str, request: Request, uow: UnitOfWork = Depends(get_uow)):
    return _cached(request, 30, CACHE_LIST, lambda: CatalogueService(uow.session).reviews(id_or_slug, _params(request)))


@router.get("/products/{id_or_slug}/related", tags=["Catalogue"], summary="Related products (FR-016)", response_model=ProductRelatedOut)
def product_related(id_or_slug: str, request: Request, uow: UnitOfWork = Depends(get_uow)):
    return _cached(request, 30, CACHE_LIST, lambda: {"data": CatalogueService(uow.session).related(id_or_slug)})


@router.get("/categories", tags=["Catalogue"], summary="Enabled category tree with spec filter definitions", response_model=CategoriesOut)
def categories(request: Request, uow: UnitOfWork = Depends(get_uow)):
    return _cached(request, 60, CACHE_STATIC, lambda: {"data": CatalogueService(uow.session).categories_tree()})


@router.get("/categories/{id_or_slug}", tags=["Catalogue"], summary="One category", response_model=CatalogueCategoryOut)
def category(id_or_slug: str, request: Request, uow: UnitOfWork = Depends(get_uow)):
    return _cached(request, 60, CACHE_STATIC, lambda: CatalogueService(uow.session).category(id_or_slug))


@router.get("/brands", tags=["Catalogue"], summary="Enabled brands", response_model=BrandsOut)
def brands(request: Request, uow: UnitOfWork = Depends(get_uow)):
    return _cached(request, 60, CACHE_STATIC, lambda: {"data": CatalogueService(uow.session).brands()})


@router.get("/deals", tags=["Catalogue"], summary="Currently active deals", response_model=DealsOut)
def deals(request: Request, uow: UnitOfWork = Depends(get_uow)):
    return _cached(request, 15, "public, max-age=15", lambda: {"data": StorefrontService(uow.session).active_deals()})


@router.get("/storefront/home", tags=["Storefront"], summary="Homepage content in one call (M01)", response_model=StorefrontHomeOut)
def storefront_home(request: Request, uow: UnitOfWork = Depends(get_uow)):
    return _cached(request, 15, "public, max-age=15, stale-while-revalidate=60", lambda: StorefrontService(uow.session).home())


@router.get("/storefront/navigation", tags=["Storefront"], summary="Header navigation", response_model=StorefrontNavigationOut)
def storefront_navigation(request: Request, uow: UnitOfWork = Depends(get_uow)):
    return _cached(request, 60, CACHE_STATIC, lambda: {"data": CatalogueService(uow.session).navigation()})


@router.get("/storefront/config", tags=["Storefront"], summary="Public store configuration", response_model=StorefrontConfigOut)
def storefront_config(request: Request, uow: UnitOfWork = Depends(get_uow)):
    return _cached(request, 60, CACHE_STATIC, lambda: StorefrontService(uow.session).config())
