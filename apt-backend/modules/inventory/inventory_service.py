"""Stock reservation and dispatch. `available = on_hand - reserved`; stock rows are locked in a fixed order so concurrent
checkouts cannot oversell and cannot deadlock. A reservation goes held (unpaid) -> committed (paid) -> dispatched, or released.
Dispatch is the only step here that changes `on_hand`, and it writes a ledger row. (Adjustments, receipts and alerts arrive with M09.)"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from utils.id_util import new_id
from schemas.catalogue_schema import StockLedger
from schemas.commerce_schema import StockReservation
from modules.inventory.inventory_repo import InventoryRepo
from modules.inventory.inventory_stock_service import after_change, available_of
from modules.inventory.inventory_exceptions import StockUnavailable


class InventoryReservationService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = InventoryRepo(session)

    def reserve(self, order_id: str, wants: dict[str, int], hold_minutes: int) -> list[StockReservation]:
        """wants: product_id -> quantity (pre-order lines are not passed). Raises 409 stock_unavailable listing every short line."""
        if not wants:
            return []
        rows = self.repo.levels_for_update(wants)
        short = []
        for pid, qty in wants.items():
            lvl = rows.get(pid)
            avail = (lvl.on_hand - lvl.reserved) if lvl else 0
            if avail < qty:
                short.append({"field": pid, "code": "STOCK_UNAVAILABLE", "message": f"Only {max(avail, 0)} left in stock", "available": max(avail, 0), "requested": qty})
        if short:
            raise StockUnavailable(details=short)
        expires = datetime.now(timezone.utc) + timedelta(minutes=hold_minutes)
        out = []
        for pid in sorted(wants):
            before = available_of(rows[pid])
            rows[pid].reserved += wants[pid]
            rows[pid].version += 1
            res = StockReservation(id=new_id("reservation"), order_id=order_id, product_id=pid, quantity=wants[pid], state="held", expires_at=expires)
            self.repo.add(res)
            out.append(res)
            self.repo.flush()
            after_change(self.s, pid, before)
        return out

    def release_order(self, order_id: str) -> int:
        """Give back every undispatched reservation of an order (cancel / payment timeout). Idempotent."""
        held = self._open(order_id, ("held", "committed"))
        for res in held:
            lvl = self.repo.level_for_update(res.product_id)
            before = available_of(lvl)
            lvl.reserved = max(lvl.reserved - res.quantity, 0)
            lvl.version += 1
            res.state = "released"
            self.repo.flush()
            after_change(self.s, res.product_id, before)
        return len(held)

    def _open(self, order_id: str, states: tuple[str, ...]) -> list[StockReservation]:
        return self.repo.open_reservations(order_id, states)

    def commit_order(self, order_id: str) -> None:
        """Payment received: the hold no longer expires."""
        for res in self._open(order_id, ("held",)):
            res.state = "committed"
        self.repo.flush()

    def reserved_products(self, order_id: str) -> set[str]:
        return {r.product_id for r in self._open(order_id, ("held", "committed"))}

    def dispatch(self, order_id: str, *, ledger_type: str, actor_id: str | None, note: str, request_id: str | None = None) -> None:
        """Goods leave the warehouse: reduce on_hand and reserved together and write one ledger row per product."""
        for res in self._open(order_id, ("held", "committed")):
            lvl = self.repo.level_for_update(res.product_id)
            if lvl.on_hand < res.quantity:
                raise StockUnavailable("Recorded stock is lower than the quantity being dispatched.")
            before = available_of(lvl)
            lvl.reserved = max(lvl.reserved - res.quantity, 0)
            lvl.on_hand -= res.quantity
            lvl.version += 1
            res.state = "dispatched"
            self.repo.add(StockLedger(id=new_id("ledger"), product_id=res.product_id, type=ledger_type, delta=-res.quantity, balance_after=lvl.on_hand,
                                   reason=ledger_type, note=note, actor_type="staff" if actor_id else "system", actor_id=actor_id, request_id=request_id))
            self.repo.flush()
            after_change(self.s, res.product_id, before)
