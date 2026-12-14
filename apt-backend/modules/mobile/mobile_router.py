"""Mobile apps: start-up configuration (FR-087/088) and the admin settings behind it."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from clients.db_client import UnitOfWork, get_uow
from utils.security_util import AdminContext, require_permission
from modules.audit.audit_service import AuditService
from modules.mobile import mobile_service as appconfig
from utils.route_util import TypedRoute
from modules.mobile.mobile_dto import AppConfigOut, GetAppSettingsOut, PutAppSettingsOut

router = APIRouter(route_class=TypedRoute)


def _json(data: Any, status: int = 200) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@router.get("/app/config", tags=["Mobile"], summary="Start-up check for the apps: update required/available, store link, maintenance notice, deep-link scheme (send X-App-Platform and X-App-Version)", response_model=AppConfigOut)
def app_config(x_app_platform: str | None = Header(default=None), x_app_version: str | None = Header(default=None), uow: UnitOfWork = Depends(get_uow)):
    return _json(appconfig.public_config(uow.session, x_app_platform, x_app_version))


@router.get("/admin/settings/mobile-app", tags=["Admin Settings"], summary="Minimum and latest app versions, store links, maintenance notice", response_model=GetAppSettingsOut)
def get_app_settings(ctx: AdminContext = Depends(require_permission("settings.write"))):
    return _json(appconfig.load(ctx.uow.session))


@router.put("/admin/settings/mobile-app", tags=["Admin Settings"], summary="Save app settings. Nothing is forced on users until enforceMinVersion is switched on", response_model=PutAppSettingsOut)
def put_app_settings(body: dict, ctx: AdminContext = Depends(require_permission("settings.write"))):
    before = appconfig.load(ctx.uow.session)
    after = appconfig.save(ctx.uow.session, body)
    AuditService(ctx.uow.session).record(ctx, module="settings", action="mobile_app.updated", entity_type="settings", entity_id=appconfig.KEY, before=before, after=after)
    return _json(after)
