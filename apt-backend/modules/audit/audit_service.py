"""Append-only audit log. Written in the same transaction as the change it records."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from utils.id_util import new_id
from utils.security_util import AdminContext
from schemas.catalogue_schema import AuditEvent
from modules.audit.audit_repo import AuditRepo

_SENSITIVE = {"password", "token", "otp", "secret", "cost_paise_hidden"}


def _clean(data: dict[str, Any] | None) -> dict[str, Any] | None:
    """Drop secrets and make the payload JSON-safe (dates, decimals and datetimes become strings)."""
    if data is None:
        return None
    import json

    return json.loads(json.dumps({k: v for k, v in data.items() if k not in _SENSITIVE}, default=str))


class AuditService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = AuditRepo(session)

    def record_security(
        self, *, actor_id: str | None, actor_name: str | None, roles: list[str] | None, action: str, entity_id: str | None, entity_ref: str | None,
        outcome: str = "success", ip: str | None = None, device: str | None = None, request_id: str | None = None, after: dict[str, Any] | None = None,
    ) -> None:
        """Authentication events (login success/failure, lock) — there is no AdminContext yet at that point."""
        self.repo.add(
            AuditEvent(
                id=new_id("audit"), actor_id=actor_id, actor_name=actor_name, actor_roles=",".join(roles or []), module="auth", action=action,
                entity_type="staff", entity_id=entity_id, entity_ref=entity_ref, outcome=outcome, after=_clean(after), request_id=request_id, ip=ip, device=device,
            )
        )

    def record(
        self,
        ctx: AdminContext,
        *,
        module: str,
        action: str,
        entity_type: str,
        entity_id: str | None,
        entity_ref: str | None = None,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        outcome: str = "success",
    ) -> None:
        self.repo.add(
            AuditEvent(
                id=new_id("audit"), actor_id=ctx.staff.id, actor_name=ctx.staff.name, actor_roles=",".join(ctx.staff.roles),
                module=module, action=action, entity_type=entity_type, entity_id=entity_id, entity_ref=entity_ref,
                outcome=outcome, before=_clean(before), after=_clean(after), request_id=ctx.request_id, ip=ctx.ip, device=ctx.device,
            )
        )

    def search(self, **kwargs: Any) -> list[AuditEvent]:
        return self.repo.search(**kwargs)

    def get(self, event_id: str) -> AuditEvent | None:
        return self.repo.get(event_id)
