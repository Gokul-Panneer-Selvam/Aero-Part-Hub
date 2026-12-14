"""Typed routes: makes `response_model=` effective for handlers that return a ready-made JSONResponse.

The response body is never changed. Each successful JSON response is checked against the endpoint's response DTO so the OpenAPI
documentation and the code cannot drift apart: with `STRICT_RESPONSES=true` (the test setting) a mismatch fails the request,
otherwise it is logged once per endpoint and the original body is sent as it was.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import TypeAdapter

log = logging.getLogger("aeroparthub.responses")
_warned: set[str] = set()


def strict() -> bool:
    return os.environ.get("STRICT_RESPONSES", "").lower() in ("1", "true", "yes")


def _diff(a: Any, b: Any, path: str = "") -> list[str]:
    """Paths where the real body (a) and what the DTO keeps (b) differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = [f"{path}.{k}" for k in a.keys() ^ b.keys()]
        for k in a.keys() & b.keys():
            out += _diff(a[k], b[k], f"{path}.{k}")
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [d for x, y in zip(a, b) for d in _diff(x, y, f"{path}[]")][:5]
    return [] if a == b else [path or "."]


class TypedRoute(APIRoute):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._adapter: TypeAdapter | None = None
        declared = kwargs.get("response_model")
        self._declared = None if type(declared).__name__ == "DefaultPlaceholder" else declared  # FastAPI passes a placeholder when none was declared

    def _check(self, body: Any) -> str | None:
        """Returns a description of the mismatch, or None when the body fits the DTO exactly."""
        if self._adapter is None:
            self._adapter = TypeAdapter(self._declared)
        try:
            parsed = self._adapter.validate_python(body)
        except Exception as exc:  # pydantic.ValidationError
            return f"does not fit {self._declared}: {str(exc)[:400]}"
        again = self._adapter.dump_python(parsed, by_alias=True, exclude_unset=True, mode="json")
        if again != body:
            return f"fields of {self._declared} were dropped or changed: {', '.join(_diff(body, again))[:300]}"
        return None

    def get_route_handler(self) -> Callable:
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            response = await original(request)
            if self._declared is None or not isinstance(response, JSONResponse) or not 200 <= response.status_code < 300:
                return response
            if response.status_code == 204 or not response.body:
                return response
            problem = self._check(json.loads(response.body))
            if problem:
                where = f"{request.method} {self.path}"
                if strict():
                    raise RuntimeError(f"Response of {where} {problem}")
                if where not in _warned:
                    _warned.add(where)
                    log.warning("Response of %s %s", where, problem)
            return response

        return handler
