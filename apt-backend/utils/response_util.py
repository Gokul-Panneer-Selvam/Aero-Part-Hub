"""The one response contract for every JSON endpoint.

    { "success": bool, "message": str, "data": <payload>|null,
      "meta": { "timestamp", "requestId", "pagination"?, ...extras }, "error": { "code", "details", ... }|null }

The HTTP status code travels in the HTTP status line, never in the body. Handlers keep returning their plain payload; the
`envelope_middleware` in main.py wraps it (and error bodies) once, so no endpoint builds the envelope by hand.
`ok()` is available for a handler that wants its own message or status.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

T = TypeVar("T")


class _Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class PaginationMeta(_Camel):
    limit: int
    next_cursor: str | None = None
    has_more: bool
    total: int | None = None
    total_is_estimate: bool | None = None


class ResponseMeta(_Camel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="allow")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    request_id: str | None = None
    pagination: PaginationMeta | None = None


class ErrorDetail(_Camel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="allow")
    code: str
    message: str
    details: list[dict[str, Any]] | None = None  # field-level problems; only present when there are any


class APIResponse(_Camel, Generic[T]):
    success: bool
    message: str
    data: T | None = None
    meta: ResponseMeta | None = None
    error: ErrorDetail | None = None


_DEFAULT_MESSAGES = {200: "Request successful", 201: "Created successfully", 202: "Accepted"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _dump(response: APIResponse) -> dict:
    return json.loads(response.model_dump_json(by_alias=True))


def success_body(data: Any, request_id: str | None, status_code: int = 200, message: str | None = None, extras: dict | None = None, pagination: dict | None = None) -> dict:
    meta: dict[str, Any] = {"timestamp": _now(), "requestId": request_id}
    if pagination is not None:
        meta["pagination"] = pagination
    meta.update(extras or {})
    return {"success": True, "message": message or _DEFAULT_MESSAGES.get(status_code, "Request successful"), "data": data, "meta": meta, "error": None}


def error_body(message: str, error: dict, request_id: str | None) -> dict:
    return {"success": False, "message": message, "data": None, "meta": {"timestamp": _now(), "requestId": request_id}, "error": error}


def wrap(body: Any, status_code: int, request_id: str | None) -> dict:
    """Turn what a handler returned into the envelope. `{error:{...}}` bodies become failures; `{data, page, ...}` bodies keep the
    list in `data`, move `page` to meta.pagination and any other top-level key (facets, summary...) into meta."""
    if isinstance(body, dict) and body.get("success") in (True, False) and "meta" in body and "error" in body:
        return body  # already an envelope
    if status_code >= 400:
        err = dict(body.get("error", {})) if isinstance(body, dict) and isinstance(body.get("error"), dict) else {"code": "HTTP_ERROR", "message": str(body)}
        message = err.pop("message", "Request failed")
        err.pop("requestId", None), err.pop("messageKey", None)
        if not err.get("details"):
            err.pop("details", None)
        return error_body(message, {**err, "message": message}, request_id)
    if isinstance(body, dict) and "data" in body and _is_list_envelope(body):
        extras = {k: v for k, v in body.items() if k not in ("data", "page", "message")}
        return success_body(body["data"], request_id, status_code, body.get("message") if isinstance(body.get("message"), str) else None, extras, body.get("page"))
    return success_body(body, request_id, status_code)


def _is_list_envelope(body: dict) -> bool:
    """A handler body is a list result when `data` is its payload key: a `page` sits beside it, or it holds only `data`."""
    return "page" in body or set(body) <= {"data", "facets", "summary", "noResults", "message"}


def ok(data: Any = None, message: str | None = None, status_code: int = 200, request_id: str | None = None, pagination: dict | None = None) -> JSONResponse:
    return JSONResponse(success_body(jsonable_encoder(data, by_alias=True), request_id, status_code, message, None, pagination), status_code=status_code)
