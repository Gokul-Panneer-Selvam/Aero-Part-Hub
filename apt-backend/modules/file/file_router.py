"""Local-development download route for signed links. In production (R2) the signed URL points straight at the object store."""
from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import Response

from clients.storage_client import LocalStorage, _disposition, get_storage
from config import AppConfig
from utils import jwt_util
from utils.exceptions import NotFoundError, TokenInvalid

router = APIRouter()


@router.get("/files/{token}", tags=["Files"], summary="Download a file from a signed link (local storage only)", include_in_schema=False)
def download(token: str):
    cfg = AppConfig.get()
    claims = jwt_util.decode(token, cfg.jwt_secret, issuer=cfg.jwt_issuer, token_type="file")  # bad or expired link -> 401
    storage = get_storage()
    if not isinstance(storage, LocalStorage):
        raise TokenInvalid()
    try:
        data = storage.read(claims["key"], private=True)
    except FileNotFoundError:
        raise NotFoundError("That file is no longer available.")
    return Response(data, media_type=claims["ct"], headers={"Content-Disposition": _disposition(claims["fn"]), "Cache-Control": "private, no-store"})
