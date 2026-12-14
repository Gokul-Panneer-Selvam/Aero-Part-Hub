"""The one place where exceptions become HTTP responses.

Endpoints, services and repos just raise (`raise ProductNotFound()`); nothing below the app catches an error only to re-raise it
as another one. `install_exception_handlers(app)` registers a handler per kind of error, and `error_response` is also what the
request middleware in main.py uses for anything no handler claims, so every failure has the same shape, request id and log line:

    custom / business errors  AppException subclasses (modules/<m>/<m>_exceptions.py, utils/exceptions.py)  -> their own status and code
    request validation        FastAPI RequestValidationError, pydantic ValidationError                  -> 422 validation_failed
    framework / HTTP errors   Starlette HTTPException (unknown route, 405, ...)                        -> its status, mapped code
    database errors           unique/foreign-key/check violations, connection failures                  -> 409 / 422 / 503
    upstream calls            httpx timeouts and transport errors                                       -> 504 / 502
    everything else           RuntimeError and any other bug                                            -> 500 internal_error (details hidden)
"""
from __future__ import annotations

import importlib
import logging
import pkgutil
import re
from typing import Any

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from utils.exceptions import AppException, ConflictError, ServiceUnavailableError, UnprocessableError, UpstreamError, UpstreamTimeoutError, ValidationFailed
from utils.response_util import error_body

log = logging.getLogger("aeroparthub.errors")

_HTTP_CODES = {400: "BAD_REQUEST", 401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 409: "CONFLICT", 413: "PAYLOAD_TOO_LARGE",
               415: "UNSUPPORTED_MEDIA_TYPE", 422: "VALIDATION_FAILED", 429: "RATE_LIMITED"}
_VALUE = re.compile(r"=\((.*)\) already exists", re.S)


class DuplicateRecord(ConflictError):
    code = "DUPLICATE_RECORD"
    message = "This record already exists."


class RecordInUse(ConflictError):
    code = "RECORD_IN_USE"
    message = "This record is still referenced elsewhere, or refers to something that does not exist."


class InvalidData(UnprocessableError):
    code = "INVALID_DATA"
    message = "Some of the data is not allowed."


class DatabaseUnavailable(ServiceUnavailableError):
    code = "DATABASE_UNAVAILABLE"
    message = "The service is temporarily unavailable. Please try again."


class UpstreamUnreachable(UpstreamError):
    code = "UPSTREAM_UNAVAILABLE"


class UpstreamSlow(UpstreamTimeoutError):
    code = "UPSTREAM_TIMEOUT"


# constraint name -> (error class, field name). Collected from every `modules/<m>/<m>_exceptions.py` that defines CONSTRAINT_ERRORS.
_constraints: dict[str, tuple[type[AppException], str | None]] = {}


def register_constraint_errors(mapping: dict[str, tuple[type[AppException], str | None]]) -> None:
    _constraints.update(mapping)


def collect_module_constraints() -> None:
    import modules

    for info in pkgutil.iter_modules(modules.__path__):
        try:
            mod = importlib.import_module(f"modules.{info.name}.{info.name}_exceptions")
        except ModuleNotFoundError:
            continue
        register_constraint_errors(getattr(mod, "CONSTRAINT_ERRORS", {}))


def _validation_details(errors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for e in errors:
        loc = [str(p) for p in e.get("loc", []) if p not in ("body", "query", "path")]
        out.append({"field": ".".join(loc), "code": str(e.get("type", "invalid")).upper(), "message": e.get("msg", "Invalid value")})
    return out


def _from_integrity(exc: IntegrityError) -> AppException:
    diag = getattr(exc.orig, "diag", None)
    name = getattr(diag, "constraint_name", None)
    if name in _constraints:
        cls, field = _constraints[name]
        value = _VALUE.search(getattr(diag, "message_detail", "") or "")
        return cls(details=[{"field": field, "code": "TAKEN", "message": value.group(1) if value else ""}] if field else None)
    state = getattr(exc.orig, "sqlstate", None) or getattr(exc.orig, "pgcode", None)
    if state == "23505":
        return DuplicateRecord()
    if state == "23503":
        return RecordInUse()
    return InvalidData()


def to_app_exception(exc: BaseException) -> AppException | None:
    """Maps a known library error to our own error, or None when it is a plain bug."""
    if isinstance(exc, AppException):
        return exc
    if isinstance(exc, (RequestValidationError, PydanticValidationError)):
        return ValidationFailed(details=_validation_details(exc.errors()))
    if isinstance(exc, StarletteHTTPException):
        code = _HTTP_CODES.get(exc.status_code, "HTTP_ERROR")
        err = AppException(str(exc.detail), code=code, headers=getattr(exc, "headers", None))
        err.status_code = exc.status_code
        return err
    if isinstance(exc, IntegrityError):
        return _from_integrity(exc)
    if isinstance(exc, OperationalError) or (isinstance(exc, DBAPIError) and exc.connection_invalidated):
        return DatabaseUnavailable()
    if isinstance(exc, httpx.TimeoutException):
        return UpstreamSlow()
    if isinstance(exc, httpx.HTTPError):
        return UpstreamUnreachable()
    return None


def error_response(request: Request, exc: BaseException) -> JSONResponse:
    """Builds the failure response (and writes the log line) for any exception."""
    err = to_app_exception(exc)
    rid = getattr(request.state, "request_id", None)
    if err is None:  # a bug: log the traceback, tell the caller nothing about it
        log.error("Unhandled error", exc_info=exc, extra={"method": request.method, "path": request.url.path, "error_type": type(exc).__name__})
        err = AppException()
    elif err.status_code >= 500:
        log.error("Server error", exc_info=exc, extra={"method": request.method, "path": request.url.path, "error_code": err.code, "status": err.status_code})
    else:
        log.info("Request rejected", extra={"method": request.method, "path": request.url.path, "error_code": err.code, "status": err.status_code})
    # the caller sees only code + message (+ field-level details when there are any); the full traceback stays in the log, tied to the request id
    error = {"code": err.code, "message": err.message, **({"details": err.details} if err.details else {}), **err.extra}
    return JSONResponse(error_body(err.message, error, rid), status_code=err.status_code, headers=err.headers or None)


def install_exception_handlers(app: FastAPI) -> None:
    collect_module_constraints()
    for kind in (AppException, RequestValidationError, PydanticValidationError, StarletteHTTPException, IntegrityError, DBAPIError, httpx.HTTPError):
        app.add_exception_handler(kind, error_response)
    app.add_exception_handler(Exception, error_response)
