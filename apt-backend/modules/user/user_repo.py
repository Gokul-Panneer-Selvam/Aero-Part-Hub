"""Database access for customers: profile rows, addresses, wishlist and the staff-side customer directory (ORM)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from schemas.auth_schema import Address, Customer, WishlistItem
from schemas.catalogue_schema import Product
from schemas.commerce_schema import Order
from utils.query_util import like


def _spend():
    """Per-customer paid-order totals (subquery)."""
    return (
        select(Order.customer_id, func.count().label("orders"), func.sum(Order.total_paise).label("spend"), func.min(Order.paid_at).label("first_at"), func.max(Order.paid_at).label("last_at"))
        .where(Order.kind == "sale", Order.payment_status == "paid", Order.status != "cancelled").group_by(Order.customer_id).subquery("s")
    )


class UserRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    # ── customers ──
    def get_customer(self, customer_id: str) -> Customer | None:
        return self.s.get(Customer, customer_id)

    def _directory_columns(self, spend):
        return [
            Customer.id, Customer.full_name, Customer.email, Customer.phone, Customer.account_type, Customer.gstin, Customer.status, Customer.created_at, Customer.last_login_at,
            spend.c.orders, spend.c.spend, spend.c.first_at, spend.c.last_at,
        ]

    def directory(self, *, q: str | None, account_type: str | None, joined_from: datetime | None, joined_to: datetime | None, min_spend_paise: int | None, sort: str, limit: int, offset: int) -> list[Any]:
        """Customers with their paid-order count and lifetime spend. `joined_to` is exclusive."""
        spend = _spend()
        stmt = select(*self._directory_columns(spend)).select_from(Customer).outerjoin(spend, spend.c.customer_id == Customer.id)
        if q:
            pattern = like(q.lower())
            stmt = stmt.where(func.lower(Customer.full_name).like(pattern, escape="\\") | func.lower(Customer.email).like(pattern, escape="\\") | Customer.phone.like(pattern, escape="\\"))
        if account_type:
            stmt = stmt.where(Customer.account_type == account_type)
        if joined_from:
            stmt = stmt.where(Customer.created_at >= joined_from)
        if joined_to:
            stmt = stmt.where(Customer.created_at < joined_to)
        if min_spend_paise is not None:
            stmt = stmt.where(func.coalesce(spend.c.spend, 0) >= min_spend_paise)
        order = {
            "recent": (Customer.created_at.desc(), Customer.id),
            "spend": (func.coalesce(spend.c.spend, 0).desc(), Customer.created_at.desc(), Customer.id),
            "orders": (func.coalesce(spend.c.orders, 0).desc(), Customer.created_at.desc(), Customer.id),
        }[sort]
        return list(self.s.execute(stmt.order_by(*order).limit(limit).offset(offset)).all())

    def directory_entry(self, customer_id: str) -> Any | None:
        spend = _spend()
        return self.s.execute(select(*self._directory_columns(spend)).select_from(Customer).outerjoin(spend, spend.c.customer_id == Customer.id).where(Customer.id == customer_id)).first()

    def orders_of(self, customer_id: str, limit: int, offset: int) -> list[Order]:
        stmt = select(Order).where(Order.customer_id == customer_id).order_by(Order.placed_at.desc(), Order.id.desc()).offset(offset).limit(limit + 1)
        return list(self.s.execute(stmt).scalars())

    # ── addresses ──
    def list_addresses(self, customer_id: str) -> list[Address]:
        return list(self.s.execute(select(Address).where(Address.customer_id == customer_id, Address.deleted_at.is_(None)).order_by(Address.is_default.desc(), Address.created_at)).scalars())

    def get_address(self, address_id: str) -> Address | None:
        return self.s.get(Address, address_id)

    def count_addresses(self, customer_id: str) -> int:
        return self.s.execute(select(func.count()).select_from(Address).where(Address.customer_id == customer_id, Address.deleted_at.is_(None))).scalar_one()

    def first_live_address(self, customer_id: str) -> Address | None:
        return self.s.execute(select(Address).where(Address.customer_id == customer_id, Address.deleted_at.is_(None)).order_by(Address.created_at)).scalars().first()

    def add_address(self, address: Address) -> Address:
        self.s.add(address)
        self.s.flush()
        return address

    def clear_other_defaults(self, customer_id: str, keep_id: str) -> None:
        self.s.execute(update(Address).where(Address.customer_id == customer_id, Address.id != keep_id, Address.is_default.is_(True)).values(is_default=False))
        self.s.flush()

    def flush(self) -> None:
        self.s.flush()

    # ── wishlist ──
    def wishlist_product_ids(self, customer_id: str) -> list[str]:
        return list(self.s.execute(select(WishlistItem.product_id).where(WishlistItem.customer_id == customer_id).order_by(WishlistItem.added_at.desc())).scalars())

    def get_product(self, product_id: str) -> Product | None:
        return self.s.get(Product, product_id)

    def get_wishlist_item(self, customer_id: str, product_id: str) -> WishlistItem | None:
        return self.s.get(WishlistItem, (customer_id, product_id))

    def add_wishlist_item(self, customer_id: str, product_id: str) -> None:
        self.s.add(WishlistItem(customer_id=customer_id, product_id=product_id))

    def delete(self, row: Any) -> None:
        self.s.delete(row)
