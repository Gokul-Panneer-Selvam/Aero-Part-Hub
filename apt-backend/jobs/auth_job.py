"""Staff bootstrap."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone

from sqlalchemy import func, select

from clients.db_client import UnitOfWork
from config import AppConfig
from jobs.base_job import Job
from modules.auth.auth_token_service import AuthTokenService
from schemas.auth_schema import StaffMember, StaffRole
from utils.id_util import new_id


def create_owner(email: str, name: str) -> str:
    """Creates the first Owner/Admin (state `invited`) and returns the one-time set-password link (valid 72 h)."""
    cfg = AppConfig.get()
    email = email.strip().lower()
    if email.rsplit("@", 1)[-1] not in [d.lower() for d in cfg.staff_email_domains]:
        raise SystemExit(f"Email must be on an allowed staff domain: {', '.join(cfg.staff_email_domains)}")
    with UnitOfWork() as uow:
        s = uow.session
        if s.execute(select(StaffMember.id).where(func.lower(StaffMember.email) == email)).first():
            raise SystemExit("A staff member with that email already exists.")
        st = StaffMember(id=new_id("staff"), full_name=name.strip(), email=email, state="invited", invited_at=datetime.now(timezone.utc))
        s.add(st)
        s.flush()
        s.add(StaffRole(staff_id=st.id, role="owner_admin"))
        raw = AuthTokenService(s).issue(kind="staff_setup", realm="staff", email=email, subject_id=st.id)
    return f"{cfg.admin_base_url.rstrip('/')}/setup-password?token={raw}"


class CreateOwnerJob(Job):
    name = "create-owner"
    help = "create the first Owner/Admin and print the set-password link"

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("--email", required=True)
        parser.add_argument("--name", required=True)

    def run(self, args: argparse.Namespace) -> str:
        return create_owner(args.email, args.name)
