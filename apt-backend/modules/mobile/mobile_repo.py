"""Database access for the mobile app settings (ORM): one JSON row in `site_settings`."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from schemas.catalogue_schema import SiteSetting


class MobileRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def get_setting(self, key: str) -> dict[str, Any]:
        row = self.s.get(SiteSetting, key)
        return dict(row.value) if row and row.value else {}

    def save_setting(self, key: str, value: dict[str, Any]) -> None:
        row = self.s.get(SiteSetting, key)
        if row:
            row.value = value
        else:
            self.s.add(SiteSetting(key=key, value=value))
        self.s.flush()
