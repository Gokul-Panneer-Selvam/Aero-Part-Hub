"""Database access for staff and their roles (ORM)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from schemas.auth_schema import AuthToken, StaffMember, StaffRole


class StaffRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def get(self, staff_id: str) -> StaffMember | None:
        return self.s.get(StaffMember, staff_id)

    def roles_of(self, staff_id: str) -> list[str]:
        return sorted(self.s.execute(select(StaffRole.role).where(StaffRole.staff_id == staff_id)).scalars())

    def has_pending_setup_link(self, staff_id: str, now: datetime) -> bool:
        stmt = select(func.count()).select_from(AuthToken).where(AuthToken.subject_id == staff_id, AuthToken.kind == "staff_setup", AuthToken.used_at.is_(None), AuthToken.expires_at > now)
        return bool(self.s.execute(stmt).scalar_one())

    def active_owner_count(self, owner_role: str, excluding: str | None = None) -> int:
        stmt = select(func.count()).select_from(StaffMember).join(StaffRole, StaffRole.staff_id == StaffMember.id).where(StaffRole.role == owner_role, StaffMember.state == "active")
        if excluding:
            stmt = stmt.where(StaffMember.id != excluding)
        return self.s.execute(stmt).scalar_one()

    def search(self, state: str | None, role: str | None, q: str | None) -> list[StaffMember]:
        stmt = select(StaffMember).order_by(StaffMember.full_name)
        if state:
            stmt = stmt.where(StaffMember.state == state)
        if role:
            stmt = stmt.where(StaffMember.id.in_(select(StaffRole.staff_id).where(StaffRole.role == role)))
        if q:
            like = f"%{q.lower().replace('%', '').replace('_', '')}%"
            stmt = stmt.where(func.lower(StaffMember.full_name).like(like) | func.lower(StaffMember.email).like(like))
        return list(self.s.execute(stmt).scalars())

    def add_member(self, member: StaffMember) -> StaffMember:
        """Insert and flush; raises IntegrityError if the email is already used."""
        self.s.add(member)
        self.s.flush()
        return member

    def add_roles(self, staff_id: str, roles: list[str]) -> None:
        for r in roles:
            self.s.add(StaffRole(staff_id=staff_id, role=r))
        self.s.flush()

    def remove_role(self, staff_id: str, role: str) -> None:
        self.s.execute(delete(StaffRole).where(StaffRole.staff_id == staff_id, StaffRole.role == role))

    def flush(self) -> None:
        self.s.flush()

