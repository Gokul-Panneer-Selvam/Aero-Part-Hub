"""Inventory management for staff (FR-060, FR-082): stock levels, ledger, adjustments, thresholds, incoming purchases, alerts, demand.

Stock changes only through ledger rows written in the same transaction. Creating an incoming purchase changes nothing; receiving it
adds its quantity exactly once.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from utils.security_util import AdminContext
from schemas.catalogue_schema import InventoryLevel, Product, StockLedger
from schemas.inventory_schema import BackInStockSubscription, IncomingPurchase
from modules.audit.audit_service import AuditService
from modules.inventory.inventory_repo import InventoryRepo
from modules.inventory.inventory_stock_service import ACTIVE, after_change, available_of, refresh_alert, utcnow
from modules.inventory.inventory_exceptions import IncomingClosed, IncomingNotFound, InvalidDate, InvalidDelta, ProductAvailable, WouldGoNegative
from utils.exceptions import InvalidQuantity, NoteRequired, ProductNotFound
from modules.inventory.inventory_dto import StockItemOut
from modules.inventory.inventory_dto import StockSummaryOut
from modules.inventory.inventory_dto import IncomingCreateOut
from modules.inventory.inventory_dto import IncomingUpdateOut
from modules.inventory.inventory_dto import IncomingCancelOut

REASONS = ("stock_count_correction", "damaged", "lost", "found", "returned_to_supplier", "other")
STATES = ("in_stock", "low_stock", "out_of_stock", "pre_order")


class InventoryAdminService:
    def __init__(self, ctx: AdminContext) -> None:
        self.ctx = ctx
        self.s: Session = ctx.uow.session
        self.audit = AuditService(self.s)
        self.repo = InventoryRepo(self.s)

    def _record(self, action: str, entity_type: str, entity_id: str, ref: str | None, **after: Any) -> None:
        self.audit.record(self.ctx, module="inventory", action=action, entity_type=entity_type, entity_id=entity_id, entity_ref=ref, after=after or None)

    def _product(self, product_id: str) -> Product:
        p = self.repo.get_product(product_id)
        if p is None:
            raise ProductNotFound()
        return p

    def _level(self, product_id: str, lock: bool = False) -> InventoryLevel:
        return self.repo.level_or_create(product_id, lock)

    # ── stock levels ─────────────────────────────────────────────────────────
    def list(self, *, q: str | None, state: str | None, category_id: str | None, brand_id: str | None, publication: str | None, limit: int, offset: int) -> tuple[list[dict], int, int]:
        rows, total = self.repo.stock_page(q=q, state=state, category_id=category_id, brand_id=brand_id, publication=publication, limit=limit, offset=offset)
        return [self._item(r) for r in rows[:limit]], len(rows), total

    @staticmethod
    def _item(r) -> dict[str, Any]:
        return {
            "productId": r.id, "sku": r.sku, "name": r.name, "publication": r.publication, "brand": {"id": r.brand_id, "name": r.brand_name}, "category": {"id": r.category_id, "name": r.category_name},
            "onHand": r.on_hand, "reserved": r.reserved, "available": r.available, "threshold": r.threshold, "state": r.availability_state, "incoming": int(r.incoming), "preOrder": r.pre_order,
        }

    def item(self, product_id: str) -> StockItemOut:
        self._product(product_id)
        return StockItemOut.of(self._item(self.repo.stock_item(product_id)))

    def summary(self) -> StockSummaryOut:
        row = self.repo.stock_summary()
        incoming = self.repo.incoming_units_ordered()
        alerts = self.repo.open_alert_count()
        return StockSummaryOut.of({"skusOnSale": row.skus, "unitsOnHand": int(row.on_hand), "lowStock": row.low, "outOfStock": row.out_, "preOrder": row.pre, "incomingUnits": int(incoming), "openAlerts": alerts})

    # ── ledger and adjustments ───────────────────────────────────────────────
    def ledger(self, product_id: str, *, type_: str | None, start: datetime | None, end: datetime | None, limit: int, offset: int) -> tuple[list[dict], int]:
        self._product(product_id)
        rows = self.repo.ledger(product_id, type_=type_, start=start, end=end, limit=limit, offset=offset)
        return [{"id": r.id, "type": r.type, "delta": r.delta, "balanceAfter": r.balance_after, "reason": r.reason, "note": r.note, "actorType": r.actor_type, "actorId": r.actor_id, "at": r.at} for r in rows[:limit]], len(rows)

    def adjust(self, product_id: str, delta: int, reason: str, note: str | None) -> StockItemOut:
        product = self._product(product_id)
        if delta == 0 or abs(delta) > AppConfig.get().adjustment_max_delta:
            raise InvalidDelta(details=[{"field": "delta", "code": "INVALID", "message": "Non-zero"}])
        if reason == "other" and not (note or "").strip():
            raise NoteRequired(details=[{"field": "note", "code": "REQUIRED", "message": "Required for reason 'other'"}])
        lvl = self._level(product_id, lock=True)
        new_on_hand = lvl.on_hand + delta
        if new_on_hand < max(lvl.reserved, 0):
            raise WouldGoNegative(f"That would leave less stock than is already reserved ({lvl.reserved}).", details=[{"field": "delta", "code": "BELOW_RESERVED", "message": f"Reserved: {lvl.reserved}"}])
        before = available_of(lvl)
        lvl.on_hand, lvl.version = new_on_hand, lvl.version + 1
        self.repo.add(StockLedger(id=new_id("ledger"), product_id=product_id, type="adjustment", delta=delta, balance_after=new_on_hand, reason=reason, note=(note or "").strip() or None,
                               actor_type="staff", actor_id=self.ctx.staff.id, request_id=self.ctx.request_id))
        self.repo.flush()
        after_change(self.s, product_id, before)
        self._record("stock.adjusted", "product", product_id, product.sku, delta=delta, reason=reason, onHandBefore=new_on_hand - delta, onHandAfter=new_on_hand)
        return self.item(product_id)

    def set_threshold(self, product_id: str, threshold: int) -> StockItemOut:
        product = self._product(product_id)
        lvl = self._level(product_id, lock=True)
        before = lvl.threshold
        lvl.threshold, lvl.version = threshold, lvl.version + 1
        self.repo.flush()
        refresh_alert(self.s, product_id)
        self._record("stock.threshold_changed", "product", product_id, product.sku, before=before, after=threshold)
        return self.item(product_id)

    # ── incoming purchases ───────────────────────────────────────────────────
    def _incoming_view(self, i: IncomingPurchase) -> dict[str, Any]:
        p = self.repo.get_product(i.product_id)
        return {"id": i.id, "productId": i.product_id, "sku": p.sku, "name": p.name, "quantity": i.quantity, "expectedOn": i.expected_on, "reference": i.reference, "supplier": i.supplier, "status": i.status,
                "alertId": i.alert_id, "receivedQuantity": i.received_quantity, "receivedAt": i.received_at, "createdAt": i.created_at, "version": i.version}

    def incoming_list(self, status: str | None, limit: int, offset: int) -> tuple[list[dict], int]:
        rows = self.repo.incoming_page(status, limit, offset)
        return [self._incoming_view(r) for r in rows[:limit]], len(rows)

    def incoming_create(self, product_id: str, quantity: int, expected_on: date, reference: str | None, supplier: str | None) -> IncomingCreateOut:
        product = self._product(product_id)
        if expected_on < date.today() - timedelta(days=1):
            raise InvalidDate(details=[{"field": "expectedOn", "code": "PAST", "message": "In the past"}])
        inc = IncomingPurchase(id=new_id("incoming"), product_id=product_id, quantity=quantity, expected_on=expected_on, reference=reference, supplier=supplier, created_by=self.ctx.staff.id)
        alert = self.repo.action_needed_alert_for_update(product_id)
        if alert is not None:  # stock is on order for the product that raised the alert
            inc.alert_id, alert.state, alert.incoming_id = alert.id, "ordered", inc.id
        self.repo.add(inc)
        self.repo.flush()
        self._record("incoming.created", "incoming", inc.id, product.sku, quantity=quantity, expectedOn=expected_on.isoformat())
        return IncomingCreateOut.of(self._incoming_view(inc))

    def _incoming(self, incoming_id: str) -> IncomingPurchase:
        inc = self.repo.incoming_for_update(incoming_id)
        if inc is None:
            raise IncomingNotFound()
        return inc

    def incoming_update(self, incoming_id: str, changes: dict[str, Any]) -> IncomingUpdateOut:
        inc = self._incoming(incoming_id)
        if inc.status != "ordered":
            raise IncomingClosed(f"This purchase is already {inc.status}.")
        for key in ("quantity", "expected_on", "reference", "supplier"):
            if key in changes:
                setattr(inc, key, changes[key])
        inc.version += 1
        self.repo.flush()
        self._record("incoming.updated", "incoming", inc.id, self.repo.get_product(inc.product_id).sku, **{k: str(v) for k, v in changes.items()})
        return IncomingUpdateOut.of(self._incoming_view(inc))

    def incoming_receive(self, incoming_id: str, quantity_received: int | None) -> tuple[dict[str, Any], bool]:
        """Adds the stock once. Receiving the same purchase again returns it unchanged."""
        inc = self._incoming(incoming_id)
        if inc.status == "received":
            return self._incoming_view(inc), False
        if inc.status == "cancelled":
            raise IncomingClosed()
        qty = quantity_received if quantity_received is not None else inc.quantity
        if qty < 1 or qty > AppConfig.get().adjustment_max_delta:
            raise InvalidQuantity(details=[{"field": "quantityReceived", "code": "INVALID", "message": "At least 1"}])
        product = self._product(inc.product_id)
        lvl = self._level(inc.product_id, lock=True)
        before = available_of(lvl)
        lvl.on_hand, lvl.version = lvl.on_hand + qty, lvl.version + 1
        self.repo.add(StockLedger(id=new_id("ledger"), product_id=inc.product_id, type="receipt", delta=qty, balance_after=lvl.on_hand, reason="incoming_purchase", note=inc.reference,
                               actor_type="staff", actor_id=self.ctx.staff.id, request_id=self.ctx.request_id))
        inc.status, inc.received_quantity, inc.received_at, inc.version = "received", qty, utcnow(), inc.version + 1
        if inc.alert_id:  # the linked alert is done; if stock is still low a new one opens right away
            alert = self.repo.get_alert(inc.alert_id)
            if alert is not None and alert.state in ACTIVE:
                alert.state, alert.resolved_at = "fulfilled", utcnow()
        self.repo.flush()
        after_change(self.s, inc.product_id, before)
        self._record("incoming.received", "incoming", inc.id, product.sku, quantity=qty, onHandAfter=lvl.on_hand)
        return self._incoming_view(inc), True

    def incoming_cancel(self, incoming_id: str) -> IncomingCancelOut:
        inc = self._incoming(incoming_id)
        if inc.status == "cancelled":
            return IncomingCancelOut.of(self._incoming_view(inc))
        if inc.status == "received":
            raise IncomingClosed("This purchase was already received.")
        inc.status, inc.version = "cancelled", inc.version + 1
        if inc.alert_id:
            alert = self.repo.get_alert(inc.alert_id)
            if alert is not None and alert.state == "ordered":
                alert.state, alert.incoming_id = "action_needed", None
        self.repo.flush()
        self._record("incoming.cancelled", "incoming", inc.id, self.repo.get_product(inc.product_id).sku)
        return IncomingCancelOut.of(self._incoming_view(inc))

    # ── alerts and demand ────────────────────────────────────────────────────
    def alerts(self, state: str | None, limit: int, offset: int) -> tuple[list[dict], int]:
        rows = self.repo.alerts_page(state, limit, offset)
        out = []
        for a, p in rows[:limit]:
            lvl = self.repo.get_level(p.id)
            out.append({"id": a.id, "state": a.state, "productId": p.id, "sku": p.sku, "name": p.name, "availableAtOpen": a.available_at_open, "thresholdAtOpen": a.threshold_at_open,
                        "available": available_of(lvl), "threshold": lvl.threshold if lvl else 0, "incomingId": a.incoming_id, "openedAt": a.opened_at, "resolvedAt": a.resolved_at})
        return out, len(rows)

    def demand(self, limit: int, offset: int) -> tuple[list[dict], int]:
        """Per product on sale: units sold in 30 days, wishlist and "notify me" counts, pre-order units, and a suggested reorder:
        max(0, sold in 30 days + pre-order units + threshold - available - already on order)."""
        rows = self.repo.demand_page(limit, offset)
        out = []
        for r in rows[:limit]:
            preorder = int(r.preorder_units) if r.pre_order and r.incoming > 0 else 0  # pre-order demand counts only with stock on order
            suggested = max(0, int(r.sold_30d) + preorder + r.threshold - r.available - int(r.incoming))
            out.append({"productId": r.id, "sku": r.sku, "name": r.name, "available": r.available, "threshold": r.threshold, "unitsSold30d": int(r.sold_30d), "wishlistCount": r.wishlist,
                        "notifyMeCount": r.waiting, "preOrderUnits": preorder, "incomingUnits": int(r.incoming), "suggestedReorder": suggested})
        return out, len(rows)


def subscribe_back_in_stock(session: Session, product_key: str, email: str) -> dict[str, Any]:
    """Public "Notify me when available": no account needed. Repeating it for the same address changes nothing."""
    from modules.catalogue import catalogue_repo as catalogue_queries

    row = catalogue_queries.fetch_row(session, product_key, public=True)
    if row is None:
        raise ProductNotFound()
    if row["availability_state"] != "out_of_stock":
        raise ProductAvailable()
    repo = InventoryRepo(session)
    if not repo.has_open_subscription(row["id"], email):
        repo.add(BackInStockSubscription(id=new_id("subscription"), product_id=row["id"], email=email))
        repo.flush()
    return {"productId": row["id"], "email": email, "subscribed": True}

