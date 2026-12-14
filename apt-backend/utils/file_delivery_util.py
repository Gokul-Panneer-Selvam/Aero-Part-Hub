"""Generated files (PDF, CSV, JSON export) are not streamed by the API: they are stored privately and the client gets a short-lived signed URL.

    return deliver_file(pdf_bytes, "invoice-INV-1.pdf", "application/pdf", folder="invoices")

The response is the usual JSON envelope with `data = {url, filename, contentType, sizeBytes, expiresAt}`; the front end just opens `url`.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi.responses import JSONResponse

from clients.storage_client import get_storage
from utils.id_util import new_id


def file_link(data: bytes, filename: str, content_type: str, *, folder: str = "files", ttl: int | None = None) -> dict:
    safe = re.sub(r"[^A-Za-z0-9._\-]", "_", filename)[:100] or "file"
    storage = get_storage()
    key = f"{folder}/{new_id('file')}/{safe}"
    storage.put(key, data, content_type, private=True)
    url, exp = storage.signed_url(key, filename=filename, content_type=content_type, ttl=ttl)
    return {"url": url, "filename": filename, "contentType": content_type, "sizeBytes": len(data), "expiresAt": datetime.fromtimestamp(exp, timezone.utc).isoformat().replace("+00:00", "Z")}


def deliver_file(data: bytes, filename: str, content_type: str, *, folder: str = "files") -> JSONResponse:
    resp = JSONResponse(file_link(data, filename, content_type, folder=folder))
    resp.headers["Cache-Control"] = "no-store"
    return resp
