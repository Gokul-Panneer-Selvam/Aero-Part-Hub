"""Database access for the append-only audit log (ORM)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from schemas.catalogue_schema import AuditEvent


class AuditRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def add(self, event: AuditEvent) -> AuditEvent:
        self.s.add(event)
        return event

    def get(self, event_id: str) -> AuditEvent | None:
        return self.s.get(AuditEvent, event_id)

    def search(
        self, *, equals: dict[str, str | None], since: datetime | None, until: datetime | None, text_query: str | None, limit: int, offset: int,
    ) -> list[AuditEvent]:
        """Newest first. `equals` maps AuditEvent column names (actor_id, module, action, entity_type, entity_id, outcome) to wanted values; empty values are ignored."""
        stmt = select(AuditEvent).order_by(AuditEvent.at.desc(), AuditEvent.id.desc())
        for column, value in equals.items():
            if value:
                stmt = stmt.where(getattr(AuditEvent, column) == value)
        if since is not None:
            stmt = stmt.where(AuditEvent.at >= since)
        if until is not None:
            stmt = stmt.where(AuditEvent.at < until)
        if text_query:
            like = f"%{text_query.lower().replace('%', '').replace('_', '')}%"
            stmt = stmt.where(or_(func.lower(AuditEvent.entity_ref).like(like), func.lower(AuditEvent.actor_name).like(like), func.lower(AuditEvent.action).like(like)))
        return list(self.s.execute(stmt.limit(limit + 1).offset(offset)).scalars())
