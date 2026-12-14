"""Opaque cursor pagination. The cursor encodes an offset + format version (clients treat it as opaque)."""
from __future__ import annotations

import base64
import json
from utils.exceptions import InvalidCursor


DEFAULT_LIMIT = 25
MAX_LIMIT = 100


def encode_cursor(offset: int) -> str:
    raw = json.dumps({"v": 1, "o": offset}, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str | None) -> int:
    if not cursor:
        return 0
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode()))
        offset = int(data["o"])
        if data.get("v") != 1 or offset < 0:
            raise ValueError
        return offset
    except Exception:
        raise InvalidCursor()


def clamp_limit(limit: int | None) -> int:
    if limit is None:
        return DEFAULT_LIMIT
    return max(1, min(MAX_LIMIT, limit))


def page_info(limit: int, offset: int, fetched: int, total: int | None = None) -> dict:
    """`fetched` is the number of rows returned by a LIMIT limit+1 query."""
    has_more = fetched > limit
    return {
        "limit": limit,
        "nextCursor": encode_cursor(offset + limit) if has_more else None,
        "hasMore": has_more,
        **({"total": total, "totalIsEstimate": False} if total is not None else {}),
    }
