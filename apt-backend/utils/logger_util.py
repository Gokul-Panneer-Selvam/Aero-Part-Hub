"""One place that sets up logging: one JSON object per line, and every line carries the id of the request that produced it."""
from __future__ import annotations

import contextvars
import json
import logging
import sys
from datetime import datetime, timezone

request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("request_id", default=None)
_configured = False
_RESERVED = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {"message", "asctime", "taskName"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        doc = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None) or request_id_var.get(),
        }
        for key, value in record.__dict__.items():  # anything passed through `extra=`
            if key not in _RESERVED and key not in doc and not key.startswith("_"):
                doc[key] = value
        if record.exc_info:
            doc["exception"] = self.formatException(record.exc_info)
        return json.dumps(doc, default=str, ensure_ascii=False)


def correlation_headers() -> dict[str, str]:
    """The id of the current request or job run, for providers that accept a correlation header."""
    rid = request_id_var.get()
    return {"X-Request-Id": rid} if rid else {}


def _add_correlation(request) -> None:  # httpx request hook
    for k, v in correlation_headers().items():
        request.headers.setdefault(k, v)


OUTBOUND_HOOKS = {"request": [_add_correlation]}  # pass as httpx.Client(event_hooks=OUTBOUND_HOOKS)


def setup_logging(level: int | None = None) -> None:
    """JSON lines on stdout in every environment (local too). The level comes from LOG_LEVEL (default INFO)."""
    global _configured
    if _configured:
        return
    if level is None:
        import os

        level = getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error"):  # same format and request id as everything else
        lg = logging.getLogger(name)
        lg.handlers.clear()
        lg.propagate = True
    access = logging.getLogger("uvicorn.access")  # replaced by the per-request line written in main.py
    access.handlers.clear()
    access.propagate = False
    _configured = True


def get_logger(name: str) -> logging.Logger:
    setup_logging()
    return logging.getLogger(f"aeroparthub.{name}")
