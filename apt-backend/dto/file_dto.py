"""The answer of every file endpoint: a short-lived signed link, not the file."""
from __future__ import annotations

from dto.base_dto import CamelModel


class FileLinkOut(CamelModel):
    url: str
    filename: str
    content_type: str
    size_bytes: int
    expires_at: str
