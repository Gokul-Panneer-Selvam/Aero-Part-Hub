"""Remove what the generator created, and nothing else.

A generated row is recognised by its id. Rows the application created *about* a generated record (a session for a seeded account,
a stock adjustment on a seeded product) go with it. Records a person created that merely use seeded data (an order placed
while testing) block the reset; `purge_dependents` removes the orders, tickets and deals among them, and products or categories
a person created are never removed.
"""
from __future__ import annotations

import importlib
import pkgutil

from sqlalchemy import Text, delete, exists, not_, or_, select, update
from sqlalchemy.orm import Session

import schemas
from schemas import catalogue_schema as cs, commerce_schema as co, order_schema as os_
from schemas.auth_schema import Notification
from schemas.base_schema import Base
from schemas.support_schema import SupportTicket

from seed.generator.config import EMAIL_DOMAIN, MANIFEST_KEY, like_seed

for _module in pkgutil.iter_modules(schemas.__path__):  # every table must be registered before walking the foreign keys
    importlib.import_module(f"schemas.{_module.name}")

# Records in these tables are removed only when their own id is generated, never because they point at a generated record
OWN_ID_ONLY = {"products", "categories", "brands", "orders", "customers", "staff_members", "coupons", "deals", "support_tickets", "quote_requests", "media_assets"}
NEVER_TOUCHED = {"audit_events"}  # append-only history


class ResetBlocked(Exception):
    pass


def _foreign_records(session: Session) -> dict[str, list[str]]:
    Order, Line, Product, Category = co.Order, co.OrderLine, cs.Product, cs.Category
    queries = {
        "orders": select(Order.id).where(not_(like_seed(Order.id)), or_(like_seed(Order.customer_id), like_seed(Order.coupon_id),
                                                                       exists().where(Line.order_id == Order.id, like_seed(Line.product_id)))),
        "tickets": select(SupportTicket.id).where(not_(like_seed(SupportTicket.id)), like_seed(SupportTicket.customer_id)),
        "deals": select(cs.Deal.id).where(not_(like_seed(cs.Deal.id)), like_seed(cs.Deal.product_id)),
        "products": select(Product.id).where(not_(like_seed(Product.id)), or_(like_seed(Product.category_id), like_seed(Product.brand_id))),
        "categories": select(Category.id).where(not_(like_seed(Category.id)), like_seed(Category.parent_id)),
    }
    return {name: list(session.execute(query).scalars()) for name, query in queries.items()}


def _purge(session: Session, found: dict[str, list[str]]) -> dict[str, int]:
    orders = found["orders"]
    removed: dict[str, int] = {}
    if orders:
        reservations = session.execute(select(co.StockReservation).where(co.StockReservation.order_id.in_(orders), co.StockReservation.state.in_(("held", "committed")))).scalars().all()
        for held in reservations:  # give the stock back to any product that will survive the reset
            level = session.get(cs.InventoryLevel, held.product_id)
            level.reserved = max(level.reserved - held.quantity, 0)
        for redemption in session.execute(select(co.CouponRedemption).where(co.CouponRedemption.order_id.in_(orders), co.CouponRedemption.released_at.is_(None))).scalars().all():
            coupon = session.get(co.Coupon, redemption.coupon_id)
            coupon.used_count = max(coupon.used_count - 1, 0)
        session.flush()
        for model in (os_.ReplacementRequest, os_.Invoice, co.CouponRedemption):
            session.execute(delete(model).where(model.order_id.in_(orders)))
        session.execute(delete(co.Order).where(co.Order.id.in_(orders)))
        removed["orders (created outside the seed)"] = len(orders)
    for name, model in (("tickets", SupportTicket), ("deals", cs.Deal)):
        if found[name]:
            session.execute(delete(model).where(model.id.in_(found[name])))
            removed[f"{name} (created outside the seed)"] = len(found[name])
    return removed


def reset(session: Session, *, purge_dependents: bool = False) -> dict[str, int]:
    """Runs in the caller's transaction. Returns rows removed per table."""
    found = _foreign_records(session)
    blocked = {k: v for k, v in found.items() if v}
    if blocked:
        never = {k: v for k, v in blocked.items() if k in ("products", "categories")}
        if never:
            raise ResetBlocked("Records you created depend on seeded categories or brands; move or delete them first: " + ", ".join(f"{len(v)} {k} ({', '.join(v[:3])})" for k, v in never.items()))
        if not purge_dependents:
            raise ResetBlocked("Records created outside the seed use seeded data: " + ", ".join(f"{len(v)} {k}" for k, v in blocked.items()) + ". Add --purge-dependents to remove them too.")
    removed = _purge(session, found)

    for table in reversed(Base.metadata.sorted_tables):
        if table.name in NEVER_TOUCHED:
            continue
        columns = [c for c in table.columns if isinstance(c.type, Text) and (c.name == "id" or (c.name.endswith("_id") and table.name not in OWN_ID_ONLY))]
        if table.name == "quote_items":  # a quote you raised keeps its lines (the product link is cleared by the database)
            columns = [c for c in columns if c.name != "product_id"]
        if not columns:
            continue
        condition = or_(*[like_seed(c) for c in columns])
        if table.name == Notification.__tablename__:
            condition = or_(condition, table.c.recipient.like(f"%@{EMAIL_DOMAIN}"))
        if table.name == "categories":  # sub-categories first: the parent key is RESTRICT
            count = session.execute(delete(table).where(condition, table.c.parent_id.is_not(None))).rowcount
            count += session.execute(delete(table).where(condition)).rowcount
        else:
            count = session.execute(delete(table).where(condition)).rowcount
        if count:
            removed[table.name] = count
    removed_manifest = session.execute(delete(cs.SiteSetting).where(cs.SiteSetting.key == MANIFEST_KEY)).rowcount
    if removed_manifest:
        removed["site_settings"] = removed_manifest
    return removed
