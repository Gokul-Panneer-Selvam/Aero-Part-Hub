"""Customer management for staff (FR-062): the searchable directory, one profile and a customer's orders. Read only."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy.orm import Session

from utils.query_util import IST
from modules.user.user_repo import UserRepo
from utils.exceptions import CustomerNotFound


def directory_view(r) -> dict[str, Any]:
    last_active = max([d for d in (r.last_login_at, r.last_at) if d], default=None)
    return {
        "id": r.id, "fullName": r.full_name, "email": r.email, "phone": r.phone, "accountType": r.account_type, "gstin": r.gstin, "status": r.status, "joinedAt": r.created_at, "lastLoginAt": r.last_login_at,
        "orderCount": int(r.orders or 0), "lifetimeSpendPaise": int(r.spend or 0), "firstOrderAt": r.first_at, "lastOrderAt": r.last_at, "lastActiveAt": last_active,
    }


class CustomerAdminService:
    def __init__(self, session: Session) -> None:
        self.repo = UserRepo(session)

    def directory(self, *, q: str | None, type_: str | None, joined_from: date | None, joined_to: date | None, min_spend: int | None, sort: str, limit: int, offset: int) -> list[Any]:
        return self.repo.directory(
            q=q, account_type=type_, joined_from=datetime.combine(joined_from, time.min, IST) if joined_from else None,
            joined_to=datetime.combine(joined_to + timedelta(days=1), time.min, IST) if joined_to else None,  # the whole of that Indian day
            min_spend_paise=min_spend, sort=sort, limit=limit, offset=offset,
        )

    def customer(self, customer_id: str) -> Any:
        row = self.repo.directory_entry(customer_id)
        if row is None:
            raise CustomerNotFound("Customer not found.")
        return row

    def orders(self, customer_id: str, limit: int, offset: int) -> list[Any]:
        return self.repo.orders_of(customer_id, limit, offset)
