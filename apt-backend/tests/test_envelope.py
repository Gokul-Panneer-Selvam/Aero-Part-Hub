"""The common response envelope, the request id, and the JSON log lines."""
from __future__ import annotations

import json
import logging

from conftest import API



def test_success_envelope_and_pagination(client):
    r = client.get(f"{API}/products", params={"limit": 2})
    body = r.json()
    assert r.status_code == 200
    assert set(body) == {"success", "message", "data", "meta", "error"}
    assert body["success"] is True and body["error"] is None and isinstance(body["message"], str)
    assert isinstance(body["data"], list) and len(body["data"]) == 2
    assert body["meta"]["pagination"]["limit"] == 2
    assert body["meta"]["timestamp"].endswith("Z")
    assert body["meta"]["requestId"] == r.headers["x-request-id"]


def test_error_envelope_keeps_http_status(client):
    r = client.get(f"{API}/products/does-not-exist")
    body = r.json()
    assert r.status_code == 404
    assert body["success"] is False and body["data"] is None
    assert body["error"]["code"] == "PRODUCT_NOT_FOUND"
    assert body["message"] and body["meta"]["requestId"] == r.headers["x-request-id"]


def test_validation_error_envelope(client):
    r = client.get(f"{API}/products", params={"limit": "x", "sort": "nope"})
    assert r.status_code in (400, 422)
    assert r.json()["success"] is False and r.json()["error"]["code"]


def test_front_end_request_id_is_echoed_and_missing_one_is_generated(client):
    assert client.get(f"{API}/health", headers={"X-Request-Id": "fe-123456789"}).headers["x-request-id"] == "fe-123456789"
    a, b = client.get(f"{API}/health"), client.get(f"{API}/health")
    assert a.headers["x-request-id"] != b.headers["x-request-id"]
    bad = client.get(f"{API}/health", headers={"X-Request-Id": "x y\"z"})
    assert bad.headers["x-request-id"].startswith("req_")


def test_logs_are_json_with_request_id(client, capsys):
    from utils.logger_util import JsonFormatter

    records = []

    class Grab(logging.Handler):
        def emit(self, record):
            records.append(JsonFormatter().format(record))

    lg = logging.getLogger("aeroparthub.access")
    lg.addHandler(Grab())
    lg.setLevel(logging.INFO)
    client.get(f"{API}/health", headers={"X-Request-Id": "trace-abcdef01"})
    line = json.loads(records[-1])
    assert line["request_id"] == "trace-abcdef01"
    assert line["method"] == "GET" and line["status"] == 200 and line["path"].endswith("/health")
    assert {"timestamp", "level", "logger", "message"} <= set(line)


def test_failure_paths_use_the_envelope_and_carry_the_request_id(app):
    from fastapi import HTTPException
    from fastapi.testclient import TestClient

    @app.get(f"{API}/_boom")
    def boom():
        raise RuntimeError("secret internal detail")

    @app.get(f"{API}/_conflict")
    def conflict():
        raise HTTPException(409, "plain http error")

    records = []

    class Grab(logging.Handler):
        def emit(self, record):
            from utils.logger_util import JsonFormatter

            records.append(json.loads(JsonFormatter().format(record)))

    errors = logging.getLogger("aeroparthub.errors")
    errors.addHandler(Grab())
    with TestClient(app, raise_server_exceptions=False) as c:
        for path, status, code in [(f"{API}/_boom", 500, "INTERNAL_ERROR"), (f"{API}/_conflict", 409, "CONFLICT"), (f"{API}/no-such-route", 404, "NOT_FOUND"), (f"{API}/products?limit=abc&sort=zzz", None, None)]:
            r = c.get(path, headers={"X-Request-Id": "probe-12345678"})
            body = r.json()
            assert r.headers.get("x-request-id") == "probe-12345678", (path, r.status_code, dict(r.headers))
            assert body["success"] is False and body["data"] is None and body["meta"]["requestId"] == "probe-12345678", (path, body)
            assert "secret internal detail" not in r.text
            if status:
                assert r.status_code == status and body["error"]["code"] == code, (path, body)
            else:
                assert r.status_code in (400, 422)
    crash = [x for x in records if x["message"] == "Unhandled error"][-1]
    assert crash["request_id"] == "probe-12345678" and "RuntimeError" in crash["exception"]
