"""/admin/products/import: template, CSV check, image ZIP, commit (FR-064). Owner/Admin (catalog.write)."""
from __future__ import annotations
from utils.file_delivery_util import deliver_file

from fastapi import APIRouter, Depends, Request

from config import AppConfig
from utils.security_util import AdminContext, require_permission
from modules.catalogue.catalogue_import_service import BulkImportService, template_csv
from modules.order.order_router import json_response
from utils.route_util import TypedRoute
from modules.catalogue.catalogue_dto import CommitOut, GetImportOut, ImagesOut, PreviewOut
from utils.exceptions import FileTooLarge

router = APIRouter(route_class=TypedRoute, prefix="/admin/products/import")


async def _body(request: Request, limit: int) -> bytes:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise FileTooLarge(f"The file can be up to {limit // (1024 * 1024)} MB.")
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > limit:
            raise FileTooLarge(f"The file can be up to {limit // (1024 * 1024)} MB.")
    return bytes(data)


async def csv_body(request: Request) -> bytes:
    return await _body(request, AppConfig.get().import_max_csv_bytes)


async def zip_body(request: Request) -> bytes:
    return await _body(request, AppConfig.get().import_zip_max_bytes)


@router.get("/template", tags=["Admin Catalogue"], summary="CSV template with the columns and an example row")
def template(ctx: AdminContext = Depends(require_permission("catalog.write"))):
    return deliver_file(template_csv().encode("utf-8"), "aeroparthub-products-template.csv", "text/csv", folder="templates")


@router.post("/preview", tags=["Admin Catalogue"], status_code=201, summary="Step 1: send the CSV as the request body. Every row is checked and errors are reported per row; nothing is created", response_model=PreviewOut)
def preview(data: bytes = Depends(csv_body), ctx: AdminContext = Depends(require_permission("catalog.write"))):
    return json_response(BulkImportService(ctx).preview(data), 201)


@router.get("/{import_id}", tags=["Admin Catalogue"], summary="The state of an import", response_model=GetImportOut)
def get_import(import_id: str, ctx: AdminContext = Depends(require_permission("catalog.write"))):
    service = BulkImportService(ctx)
    return json_response(service.view(service._get(import_id)))


@router.post("/{import_id}/images", tags=["Admin Catalogue"], summary="Step 2: send the ZIP of images as the request body (default limit 100 MB). Matched to rows by filename", response_model=ImagesOut)
def images(import_id: str, data: bytes = Depends(zip_body), ctx: AdminContext = Depends(require_permission("catalog.write"))):
    return json_response(BulkImportService(ctx).attach_images(import_id, data))


@router.post("/{import_id}/commit", tags=["Admin Catalogue"], summary="Step 3: create the valid rows as draft products. Repeating it returns the same result", response_model=CommitOut)
def commit(import_id: str, ctx: AdminContext = Depends(require_permission("catalog.write"))):
    view, _ = BulkImportService(ctx).commit(import_id)
    return json_response(view)
