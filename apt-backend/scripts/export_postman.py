"""Writes a Postman collection (v2.1) of every endpoint to docs/api/AeroPartHub.postman_collection.json.

    .venv/Scripts/python.exe scripts/export_postman.py

Built from the running app's OpenAPI, so it matches what is actually served. Run it again after routes or request bodies change.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

PREFIX = "/api/v1"
OUT = ROOT / "docs" / "api" / "AeroPartHub.postman_collection.json"

# Variables every request can use. Tokens and ids start empty and are filled by the test scripts below.
VARIABLES = {
    "baseUrl": "http://localhost:8000/api/v1",
    "customerEmail": "customer@example.com", "customerPassword": "Passw0rd!2026",
    "staffEmail": "owner@aeroparthub.co", "staffPassword": "AeroPartHub@123",  # development seed only
    "accessToken": "", "refreshToken": "", "staffToken": "", "staffRefreshToken": "",
    "productId": "", "categoryId": "", "orderNumber": "",
}

# Bodies where a schema-built example would be rejected or unhelpful.
LOGIN = lambda who: {"email": "{{%sEmail}}" % who, "password": "{{%sPassword}}" % who}  # noqa: E731
BODIES: dict[str, object] = {
    "POST /auth/login": LOGIN("customer"),
    "POST /auth/staff/login": LOGIN("staff"),
    "POST /auth/refresh": {"refreshToken": "{{refreshToken}}"},
    "POST /cart/items": {"productId": "{{productId}}", "quantity": 1},
    "POST /quotes": {
        "company": "Sky Works", "contactName": "Asha Rao", "phone": "9876543210", "email": "{{customerEmail}}",
        "items": [{"productId": "{{productId}}", "quantity": 10}, {"customBuild": True, "description": "Mapping drone, 10-inch frame", "quantity": 2}],
        "timeline": "within_1_month", "notes": "Need a GST invoice.",
    },
    "POST /admin/orders/{order_number}/shipments": {
        "carrier": "DTDC",
        "awb": "D12374820",
        "trackingUrl": "https://track.dtdc.example/D12374820",
        "dispatchDate": "2027-01-15",
        "expectedDeliveryDate": "2027-01-19",
        "remarks": "Booked manually; customer notified by email.",
    },
    "POST /admin/storefront/drafts/{type_}/apply": {"expectedDraftVersion": 1, "challengeId": "from apply-otp", "code": "123456"},
    "POST /products/{id_or_slug}/reviews": {"rating": 5, "title": "Solid part", "body": "Fitted well and performs as described.", "mediaIds": []},
}
RAW_UPLOADS = {
    "POST /me/review-media": "A review photo (JPEG, PNG, WebP up to 5 MB) or video (MP4, MOV, WebM up to 25 MB).",
    "POST /me/replacements/evidence": "A photo or video showing the problem.",
    "POST /admin/products/imports": "The bulk-upload ZIP file.",
}
# Requests that need no token (they create one, or are public by design).
NO_AUTH = re.compile(r"^/(auth/(register|otp|login|google|password/(forgot|reset)|refresh|staff/(login|setup|forgot|reset))|webhooks/|health|ready)")


def save_tokens(staff: bool | None) -> list[str]:
    """Test script: keep the tokens of a login or refresh answer. `None`: decide by the realm in the answer."""
    pick = "data.realm === 'staff'" if staff is None else ("true" if staff else "false")
    return [
        "const data = (pm.response.json() || {}).data || {};",
        f"const staff = {pick};",
        "if (data.accessToken) pm.collectionVariables.set(staff ? 'staffToken' : 'accessToken', data.accessToken);",
        "if (data.refreshToken) pm.collectionVariables.set(staff ? 'staffRefreshToken' : 'refreshToken', data.refreshToken);",
    ]


def save_first(variable: str, field: str) -> list[str]:
    return [
        "const data = (pm.response.json() || {}).data;",
        "const row = Array.isArray(data) ? data[0] : data;",
        f"if (row && row.{field}) pm.collectionVariables.set('{variable}', row.{field});",
    ]


SCRIPTS = {
    "POST /auth/login": save_tokens(False), "POST /auth/login/otp": save_tokens(False), "POST /auth/google": save_tokens(False),
    "POST /auth/register/complete": save_tokens(False), "POST /auth/refresh": save_tokens(None),
    "POST /auth/staff/login": save_tokens(True), "POST /auth/staff/setup": save_tokens(True),
    "GET /products": save_first("productId", "id"), "GET /categories": save_first("categoryId", "id"),
    "POST /orders": save_first("orderNumber", "orderNumber"), "GET /me/orders": save_first("orderNumber", "orderNumber"),
}


# Sample values for fields with a format the schema alone does not suggest.
SAMPLES = {"sku": "SAMPLE-001", "key": "capacity", "code": "SAMPLE10", "awb": "AWB123456789", "trackingUrl": "https://carrier.example/track?awb=AWB123456789"}
# Query parameters the server insists on.
REQUIRED_QUERY = {
    "GET /products/{id_or_slug}/delivery": {"postalCode": "560001"},
    "GET /cart/delivery": {"postalCode": "560001"},
    "GET /notifications/unsubscribe": {"token": "paste-the-token-from-the-email"},
    "POST /notifications/unsubscribe": {"token": "paste-the-token-from-the-email"},
    "POST /notifications/unsubscribe/one-click": {"token": "paste-the-token-from-the-email"},
    "GET /admin/chat-logs/export": {"start": "2027-01-01", "end": "2027-01-31"},
}


def example(schema: dict, schemas: dict, name: str = "", depth: int = 0):
    """A plausible value for a JSON schema: required fields only (all of them when nothing is required)."""
    if "$ref" in schema:
        return example(schemas[schema["$ref"].split("/")[-1]], schemas, name, depth)
    for key in ("anyOf", "oneOf", "allOf"):
        if key in schema:
            options = [s for s in schema[key] if s.get("type") != "null"]
            return example(options[0], schemas, name, depth) if options else None
    if "const" in schema:
        return schema["const"]
    if "enum" in schema:
        return schema["enum"][0]
    kind = schema.get("type")
    if kind == "object" or "properties" in schema:
        props = schema.get("properties", {})
        keys = schema.get("required") or ([] if depth > 3 else list(props)[:6])
        return {k: example(props[k], schemas, k, depth + 1) for k in keys if k in props}
    if kind == "array":
        return [example(schema.get("items", {}), schemas, name, depth + 1)] if depth < 5 else []
    if schema.get("default") not in (None, ""):
        return schema["default"]
    if kind in ("integer", "number"):
        low = schema.get("minimum", schema.get("exclusiveMinimum", 0) + 1 if "exclusiveMinimum" in schema else 1)
        return int(low) if kind == "integer" else low
    if kind == "boolean":
        return True
    if name == "productId":
        return "{{productId}}"
    fmt = schema.get("format")
    if fmt == "email":
        return "{{customerEmail}}"
    if fmt == "date":
        return "2027-01-15"
    if fmt == "date-time":
        return "2027-01-15T10:00:00Z"
    lowered = name.lower()
    if name in SAMPLES:
        return SAMPLES[name]
    if "phone" in lowered or "mobile" in lowered:
        value = "9876543210"
    elif "password" in lowered:
        value = "Passw0rd!2026"
    elif "postalcode" in lowered or "pincode" in lowered:
        value = "560001"
    elif "gstin" in lowered:
        value = "29ABCDE1234F1Z5"
    else:
        value = f"sample {name}".strip()
    value = value.ljust(schema.get("minLength", 0), "x")
    return value[: schema["maxLength"]] if "maxLength" in schema else value


def title(path: str, method: str, op: dict) -> str:
    text = op.get("summary") or f"{method} {path}"
    return text[:1].upper() + text[1:]


def build_request(path: str, method: str, op: dict, schemas: dict) -> dict:
    key = f"{method} {path}"
    headers, query, variables = [], [], []
    if NO_AUTH.match(path) or path.startswith("/auth/"):
        headers.append({"key": "X-Client", "value": "mobile", "description": "Returns the refresh token in the body."})
    for p in op.get("parameters", []):
        if p["in"] == "query":
            value = REQUIRED_QUERY.get(key, {}).get(p["name"])
            query.append({"key": p["name"], "value": value or "", "disabled": value is None and not p.get("required", False)})
        elif p["in"] == "header":
            value = "{{$guid}}" if p["name"] == "idempotency-key" else ""
            headers.append({"key": p["name"], "value": value, "disabled": p["name"] not in ("idempotency-key", "if-match")})
    declared = {q["key"] for q in query}  # some required parameters are read in code and are not in the schema
    query += [{"key": k, "value": v} for k, v in REQUIRED_QUERY.get(key, {}).items() if k not in declared]
    query = [{**q, "disabled": q.get("disabled", False)} for q in query]
    for name in re.findall(r"{(\w+)}", path):
        value = ""
        if name == "order_number":
            value = "{{orderNumber}}"
        elif name == "product_id" or (name == "id_or_slug" and "/products/" in path):
            value = "{{productId}}"
        elif name == "category_id" or (name == "id_or_slug" and "/categories/" in path):
            value = "{{categoryId}}"
        elif name == "number":
            value = "1"
        variables.append({"key": name, "value": value})

    url_path = re.sub(r"{(\w+)}", r":\1", path).lstrip("/").split("/")
    enabled = "&".join(f"{q['key']}={q['value']}" for q in query if not q["disabled"])
    url = {"raw": "{{baseUrl}}/" + "/".join(url_path) + (f"?{enabled}" if enabled else ""), "host": ["{{baseUrl}}"], "path": url_path}
    if query:
        url["query"] = query
    if variables:
        url["variable"] = variables
    request: dict = {"method": method, "header": headers, "url": url}

    if NO_AUTH.match(path):
        request["auth"] = {"type": "noauth"}
    elif path.startswith(("/admin/", "/auth/staff/")):
        request["auth"] = {"type": "bearer", "bearer": [{"key": "token", "value": "{{staffToken}}", "type": "string"}]}

    if key in RAW_UPLOADS:
        request["body"] = {"mode": "file", "file": {}}
        request["description"] = RAW_UPLOADS[key] + " Choose the file under Body > binary."
    else:
        content = op.get("requestBody", {}).get("content", {}).get("application/json")
        body = BODIES.get(key) if key in BODIES else (example(content["schema"], schemas) if content else None)
        if path.startswith("/webhooks/"):
            body = {}
            request["description"] = "Sent by the provider and signed with a shared secret; an unsigned call is rejected."
        if body is not None:
            headers.append({"key": "Content-Type", "value": "application/json"})
            request["body"] = {"mode": "raw", "raw": json.dumps(body, indent=2), "options": {"raw": {"language": "json"}}}

    item = {"name": title(path, method, op), "request": request}
    if key in SCRIPTS:
        item["event"] = [{"listen": "test", "script": {"type": "text/javascript", "exec": SCRIPTS[key]}}]
    return item


def build() -> dict:
    app = main.create_app() if hasattr(main, "create_app") else main.app
    spec = app.openapi()
    schemas = spec["components"]["schemas"]
    folders: dict[str, list] = {}
    for full, operations in spec["paths"].items():
        path = full[len(PREFIX):] if full.startswith(PREFIX) else full
        for method, op in operations.items():
            folders.setdefault((op.get("tags") or ["Other"])[0], []).append(build_request(path, method.upper(), op, schemas))
    return {
        "info": {
            "name": "AeroPartHub API",
            "description": (
                "Every endpoint of the AeroPartHub backend.\n\n"
                "1. Start the API and seed it (see apt-backend/README.md).\n"
                "2. Staff calls (/admin): run **Auth > staff login**.\n"
                "3. Customer calls: register (the code is printed in the server log) or set customerEmail/customerPassword, then run **Auth > login**.\n"
                "4. Run **Catalogue > list products** once to fill {{productId}}.\n\n"
                "Tokens last 15 minutes; run **refresh** or log in again."
            ),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": {"type": "bearer", "bearer": [{"key": "token", "value": "{{accessToken}}", "type": "string"}]},
        "variable": [{"key": k, "value": v} for k, v in VARIABLES.items()],
        "item": [{"name": name, "item": items} for name, items in folders.items()],
    }


if __name__ == "__main__":
    collection = build()
    OUT.write_text(json.dumps(collection, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {sum(len(f['item']) for f in collection['item'])} requests in {len(collection['item'])} folders")
