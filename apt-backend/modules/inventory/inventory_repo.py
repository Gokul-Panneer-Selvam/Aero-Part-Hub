"""Database access for stock (ORM): levels, reservations, the ledger, alerts, incoming purchases and "notify me" subscriptions."""
from __future__ import annotations

from contextlib import AbstractContextManager
from datetime import datetime, timedelta
from typing import Any, Iterable

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from schemas.auth_schema import Customer, StaffMember, StaffRole
from schemas.catalogue_schema import InventoryLevel, Product, StockLedger
from schemas.auth_schema import WishlistItem
from schemas.commerce_schema import Order, OrderLine, StockReservation
from schemas.inventory_schema import BackInStockSubscription, IncomingPurchase, StockAlert
from modules.catalogue.catalogue_repo import priced_cte
from utils.query_util import like

ACTIVE_ALERT_STATES = ("action_needed", "ordered")


class InventoryRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def flush(self) -> None:
        self.s.flush()

    def savepoint(self) -> AbstractContextManager:
        return self.s.begin_nested()

    def add(self, row: Any) -> None:
        self.s.add(row)

    # ── products and levels ──
    def get_product(self, product_id: str) -> Product | None:
        return self.s.get(Product, product_id)

    def get_level(self, product_id: str) -> InventoryLevel | None:
        return self.s.get(InventoryLevel, product_id)

    def level_for_update(self, product_id: str) -> InventoryLevel | None:
        return self.s.execute(select(InventoryLevel).where(InventoryLevel.product_id == product_id).with_for_update()).scalar_one_or_none()

    def levels_for_update(self, product_ids: Iterable[str]) -> dict[str, InventoryLevel]:
        """Locked in product-id order so concurrent checkouts cannot deadlock."""
        stmt = select(InventoryLevel).where(InventoryLevel.product_id.in_(list(product_ids))).order_by(InventoryLevel.product_id).with_for_update()
        return {r.product_id: r for r in self.s.execute(stmt).scalars()}

    def level_or_create(self, product_id: str, lock: bool = False) -> InventoryLevel:
        stmt = select(InventoryLevel).where(InventoryLevel.product_id == product_id)
        lvl = self.s.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()
        if lvl is None:
            lvl = InventoryLevel(product_id=product_id, on_hand=0, reserved=0, threshold=0)
            self.s.add(lvl)
            self.s.flush()
        return lvl

    # ── reservations ──
    def open_reservations(self, order_id: str, states: tuple[str, ...]) -> list[StockReservation]:
        stmt = select(StockReservation).where(StockReservation.order_id == order_id, StockReservation.state.in_(states)).order_by(StockReservation.product_id).with_for_update()
        return list(self.s.execute(stmt).scalars())

    # ── ledger ──
    def ledger(self, product_id: str, *, type_: str | None, start: datetime | None, end: datetime | None, limit: int, offset: int) -> list[StockLedger]:
        stmt = select(StockLedger).where(StockLedger.product_id == product_id)
        if type_:
            stmt = stmt.where(StockLedger.type == type_)
        if start:
            stmt = stmt.where(StockLedger.at >= start)
        if end:
            stmt = stmt.where(StockLedger.at < end)
        return list(self.s.execute(stmt.order_by(StockLedger.at.desc(), StockLedger.id.desc()).offset(offset).limit(limit + 1)).scalars())

    # ── alerts ──
    def active_alert_for_update(self, product_id: str) -> StockAlert | None:
        return self.s.execute(select(StockAlert).where(StockAlert.product_id == product_id, StockAlert.state.in_(ACTIVE_ALERT_STATES)).with_for_update()).scalar_one_or_none()

    def action_needed_alert_for_update(self, product_id: str) -> StockAlert | None:
        return self.s.execute(select(StockAlert).where(StockAlert.product_id == product_id, StockAlert.state == "action_needed").with_for_update()).scalar_one_or_none()

    def open_alert(self, alert: StockAlert) -> bool:
        """False when a concurrent change opened one first (the one-active-alert index refused this insert)."""
        try:
            with self.s.begin_nested():
                self.s.add(alert)
                self.s.flush()
        except IntegrityError:
            return False
        return True

    def get_alert(self, alert_id: str) -> StockAlert | None:
        return self.s.get(StockAlert, alert_id)

    def alert_recipients(self, roles: tuple[str, ...]) -> list[tuple[str, str, str]]:
        stmt = (
            select(StaffMember.id, StaffMember.email, StaffMember.full_name).join(StaffRole, StaffRole.staff_id == StaffMember.id)
            .where(StaffMember.state == "active", StaffRole.role.in_(roles)).distinct().order_by(StaffMember.email)
        )
        return [(r.id, r.email, r.full_name) for r in self.s.execute(stmt).all()]

    def alerts_page(self, state: str | None, limit: int, offset: int) -> list[tuple[StockAlert, Product]]:
        stmt = select(StockAlert, Product).join(Product, Product.id == StockAlert.product_id)
        if state:
            stmt = stmt.where(StockAlert.state == state)
        return [(a, p) for a, p in self.s.execute(stmt.order_by(StockAlert.opened_at.desc(), StockAlert.id.desc()).offset(offset).limit(limit + 1)).all()]

    def open_alert_count(self) -> int:
        return self.s.execute(select(func.count()).select_from(StockAlert).where(StockAlert.state.in_(ACTIVE_ALERT_STATES))).scalar_one()

    # ── "notify me" subscriptions ──
    def waiting_subscriptions(self, product_id: str) -> list[BackInStockSubscription]:
        stmt = select(BackInStockSubscription).where(BackInStockSubscription.product_id == product_id, BackInStockSubscription.notified_at.is_(None)).with_for_update(skip_locked=True)
        return list(self.s.execute(stmt).scalars())

    def has_open_subscription(self, product_id: str, email: str) -> bool:
        stmt = select(BackInStockSubscription.id).where(BackInStockSubscription.product_id == product_id, BackInStockSubscription.email == email, BackInStockSubscription.notified_at.is_(None))
        return self.s.execute(stmt).first() is not None

    def active_customer_by_email(self, email: str) -> Customer | None:
        return self.s.execute(select(Customer).where(func.lower(Customer.email) == email.lower(), Customer.status == "active")).scalar_one_or_none()

    # ── incoming purchases ──
    def incoming_for_update(self, incoming_id: str) -> IncomingPurchase | None:
        return self.s.execute(select(IncomingPurchase).where(IncomingPurchase.id == incoming_id).with_for_update()).scalar_one_or_none()

    def incoming_page(self, status: str | None, limit: int, offset: int) -> list[IncomingPurchase]:
        stmt = select(IncomingPurchase)
        if status:
            stmt = stmt.where(IncomingPurchase.status == status)
        return list(self.s.execute(stmt.order_by(IncomingPurchase.expected_on, IncomingPurchase.id).offset(offset).limit(limit + 1)).scalars())

    def incoming_units_ordered(self) -> int:
        return int(self.s.execute(select(func.coalesce(func.sum(IncomingPurchase.quantity), 0)).where(IncomingPurchase.status == "ordered")).scalar_one())

    # ── stock screens (built on the priced view) ──
    @staticmethod
    def _incoming_for(product_id_col):
        return (
            select(func.coalesce(func.sum(IncomingPurchase.quantity), 0)).where(IncomingPurchase.product_id == product_id_col, IncomingPurchase.status == "ordered").scalar_subquery()
        )

    def _stock_columns(self, c):
        return [
            c.id, c.sku, c.name, c.publication, c.brand_id, c.brand_name, c.category_id, c.category_name, c.pre_order, c.availability_state,
            func.coalesce(InventoryLevel.on_hand, 0).label("on_hand"), func.coalesce(InventoryLevel.reserved, 0).label("reserved"), c.available, c.threshold,
            self._incoming_for(c.id).label("incoming"),
        ]

    def stock_page(self, *, q: str | None, state: str | None, category_id: str | None, brand_id: str | None, publication: str | None, limit: int, offset: int) -> tuple[list[Any], int]:
        priced = priced_cte(False)
        c = priced.c
        conds = []
        if q:
            pattern = like(q.lower())
            conds.append(or_(func.lower(c.name).like(pattern, escape="\\"), func.lower(c.sku).like(pattern, escape="\\")))
        if state:
            conds.append(c.availability_state == state)
        if category_id:
            conds.append(c.category_id == category_id)
        if brand_id:
            conds.append(c.brand_id == brand_id)
        if publication:
            conds.append(c.publication == publication)
        stmt = select(*self._stock_columns(c)).select_from(priced).outerjoin(InventoryLevel, InventoryLevel.product_id == c.id).where(*conds).order_by(c.name, c.id).limit(limit + 1).offset(offset)
        total = self.s.execute(select(func.count()).select_from(priced).where(*conds)).scalar_one()
        return list(self.s.execute(stmt).all()), total

    def stock_item(self, product_id: str) -> Any:
        priced = priced_cte(False)
        stmt = select(*self._stock_columns(priced.c)).select_from(priced).outerjoin(InventoryLevel, InventoryLevel.product_id == priced.c.id).where(priced.c.id == product_id)
        return self.s.execute(stmt).one()

    def stock_summary(self) -> Any:
        priced = priced_cte(False)
        c = priced.c
        on_sale = c.publication == "on_sale"
        stmt = (
            select(
                func.count().filter(on_sale).label("skus"), func.coalesce(func.sum(InventoryLevel.on_hand), 0).label("on_hand"),
                func.count().filter(on_sale, c.availability_state == "low_stock").label("low"), func.count().filter(on_sale, c.availability_state == "out_of_stock").label("out_"),
                func.count().filter(on_sale, c.availability_state == "pre_order").label("pre"),
            ).select_from(priced).outerjoin(InventoryLevel, InventoryLevel.product_id == c.id)
        )
        return self.s.execute(stmt).one()

    def demand_page(self, limit: int, offset: int) -> list[Any]:
        """Per on-sale product: 30-day units, pre-order units, wishlist and waiting counts, units already on order."""
        priced = priced_cte(False)
        c = priced.c
        paid_sale = (Order.kind == "sale", Order.payment_status == "paid", Order.status != "cancelled")
        sold_30d = (
            select(func.coalesce(func.sum(OrderLine.quantity), 0)).select_from(OrderLine).join(Order, Order.id == OrderLine.order_id)
            .where(OrderLine.product_id == c.id, *paid_sale, Order.paid_at >= func.now() - timedelta(days=30)).scalar_subquery().label("sold_30d")
        )
        preorder_units = (
            select(func.coalesce(func.sum(OrderLine.quantity), 0)).select_from(OrderLine).join(Order, Order.id == OrderLine.order_id)
            .where(OrderLine.product_id == c.id, OrderLine.pre_order, *paid_sale, Order.status.in_(["placed", "processing"])).scalar_subquery().label("preorder_units")
        )
        wishlist = select(func.count()).select_from(WishlistItem).where(WishlistItem.product_id == c.id).scalar_subquery().label("wishlist")
        waiting = select(func.count()).select_from(BackInStockSubscription).where(BackInStockSubscription.product_id == c.id, BackInStockSubscription.notified_at.is_(None)).scalar_subquery().label("waiting")
        stmt = (
            select(c.id, c.sku, c.name, c.available, c.threshold, c.pre_order, sold_30d, preorder_units, wishlist, waiting, self._incoming_for(c.id).label("incoming"))
            .select_from(priced).where(c.publication == "on_sale").order_by(sold_30d.desc(), c.name, c.id).limit(limit + 1).offset(offset)
        )
        return list(self.s.execute(stmt).all())
