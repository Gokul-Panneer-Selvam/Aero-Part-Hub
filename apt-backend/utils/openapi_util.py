"""OpenAPI that describes what the API really sends: every JSON answer is the envelope, not just the inner payload.

The route DTOs describe `data` (and, for lists, `meta.pagination`); this wraps them in the envelope schema and adds the
standard error answer, so generated clients and the docs page match the wire.
"""
from __future__ import annotations

from typing import Any

ENVELOPE_PROPS = {"success", "message", "data", "meta", "error"}


def _components(schema: dict) -> dict:
    return schema.setdefault("components", {}).setdefault("schemas", {})


def _resolve(schemas: dict, node: dict) -> dict:
    ref = node.get("$ref")
    return schemas.get(ref.rsplit("/", 1)[-1], node) if ref else node


def _wrap(schemas: dict, body: dict) -> dict:
    """The envelope around one payload schema. A list body {data, page, facets...} becomes data + meta.pagination + meta extras."""
    resolved = _resolve(schemas, body)
    props = resolved.get("properties") or {}
    if "data" in props and ("page" in props or set(props) <= {"data", "facets", "summary", "noResults", "message"}):
        data = props["data"]
        meta_extra = {k: v for k, v in props.items() if k not in ("data", "page", "message")}
        meta: dict[str, Any] = {"allOf": [{"$ref": "#/components/schemas/ResponseMeta"}]}
        if meta_extra:
            meta = {"allOf": [{"$ref": "#/components/schemas/ResponseMeta"}, {"type": "object", "properties": meta_extra}]}
    else:
        data, meta = body, {"$ref": "#/components/schemas/ResponseMeta"}
    return {"type": "object", "required": ["success", "message", "meta"], "properties": {
        "success": {"type": "boolean", "const": True}, "message": {"type": "string"}, "data": data, "meta": meta, "error": {"type": "null"}}}


def envelope_openapi(app) -> dict:
    if app.openapi_schema:
        return app.openapi_schema
    from fastapi.openapi.utils import get_openapi

    schema = get_openapi(title=app.title, version=app.version, routes=app.routes, description=app.description)
    schemas = _components(schema)
    schemas["ResponseMeta"] = {"type": "object", "required": ["timestamp"], "additionalProperties": True, "properties": {
        "timestamp": {"type": "string", "format": "date-time"}, "requestId": {"type": ["string", "null"]},
        "pagination": {"anyOf": [{"type": "null"}, {"type": "object", "required": ["limit", "hasMore"], "properties": {
            "limit": {"type": "integer"}, "nextCursor": {"type": ["string", "null"]}, "hasMore": {"type": "boolean"}, "total": {"type": ["integer", "null"]}, "totalIsEstimate": {"type": ["boolean", "null"]}}}]}}}
    schemas["ErrorBody"] = {"type": "object", "required": ["code", "message"], "properties": {
        "code": {"type": "string", "description": "UPPER_SNAKE_CASE, stable: branch on this"}, "message": {"type": "string"},
        "details": {"type": "array", "description": "Field-level problems, only when there are any", "items": {"type": "object", "properties": {
            "field": {"type": "string"}, "code": {"type": "string"}, "message": {"type": "string"}}}}}}
    schemas["ErrorEnvelope"] = {"type": "object", "required": ["success", "message", "meta", "error"], "properties": {
        "success": {"type": "boolean", "const": False}, "message": {"type": "string"}, "data": {"type": "null"},
        "meta": {"$ref": "#/components/schemas/ResponseMeta"}, "error": {"$ref": "#/components/schemas/ErrorBody"}}}
    for path, item in schema.get("paths", {}).items():
        if not path.startswith("/api/v1") or path.startswith("/api/v1/files/"):
            continue
        for method, op in item.items():
            if not isinstance(op, dict) or "responses" not in op:
                continue
            for code, resp in op["responses"].items():
                content = (resp.get("content") or {}).get("application/json")
                if code.startswith("2") and content and "schema" in content and path not in ("/api/v1/health", "/api/v1/ready"):
                    content["schema"] = _wrap(schemas, content["schema"])
            op["responses"].setdefault("default", {"description": "Error", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}}})
            op["responses"].pop("422", None)  # validation failures use the same ErrorEnvelope (code VALIDATION_FAILED)
    app.openapi_schema = schema
    return schema
