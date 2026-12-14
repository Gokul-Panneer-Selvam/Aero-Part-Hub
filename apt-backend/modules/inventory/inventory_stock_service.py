"""Stock rules shared by checkout, orders and the inventory screens (FR-060).

`available = on_hand - reserved`. out of stock: available <= 0; low stock: available <= the product's threshold. When a product
becomes low an alert opens once and Owner/Admin and Inventory Managers are emailed; when stock recovers the alert closes. People
waiting on "notify me" get one email when a sold-out product is available again.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from schemas.catalogue_schema import InventoryLevel
from schemas.inventory_schema import StockAlert
from modules.inventory.inventory_repo import ACTIVE_ALERT_STATES, InventoryRepo
from modules.mobile.mobile_deeplink_util import deep_link
from modules.notification.notification_service import NotificationService

ALERT_ROLES = ("owner_admin", "inventory_manager")
ACTIVE = ACTIVE_ALERT_STATES


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def available_of(lvl: InventoryLevel | None) -> int:
    return (lvl.on_hand - lvl.reserved) if lvl else 0


def alert_recipients(session: Session) -> list[tuple[str, str, str]]:
    return InventoryRepo(session).alert_recipients(ALERT_ROLES)


def refresh_alert(session: Session, product_id: str) -> None:
    """Open an alert when a product on sale is low, close it when it is not. Safe to call after any stock change."""
    repo = InventoryRepo(session)
    product = repo.get_product(product_id)
    lvl = repo.get_level(product_id)
    if product is None or lvl is None:
        return
    available = available_of(lvl)
    low = product.publication == "on_sale" and not product.pre_order and available <= lvl.threshold
    active = repo.active_alert_for_update(product_id)
    if active is not None and not low:
        active.state, active.resolved_at = "fulfilled", utcnow()
        repo.flush()
        return
    if active is None and low:
        alert = StockAlert(id=new_id("stock_alert"), product_id=product_id, state="action_needed", available_at_open=available, threshold_at_open=lvl.threshold)
        if not repo.open_alert(alert):
            return  # a concurrent change opened it first
        notifications = NotificationService(session)
        for staff_id, email, name in alert_recipients(session):
            notifications.enqueue_email("low_stock_alert", email, {"name": name, "product": product.name, "sku": product.sku, "available": available, "threshold": lvl.threshold})
            notifications.enqueue_push("staff", staff_id, f"Low stock: {product.name}", f"{available} available (threshold {lvl.threshold})", f"/admin/inventory?state=low_stock")


def notify_back_in_stock(session: Session, product_id: str) -> int:
    """One email per waiting address, then they are marked notified. Returns how many were sent."""
    repo = InventoryRepo(session)
    product = repo.get_product(product_id)
    if product is None or product.publication != "on_sale":
        return 0
    subs = repo.waiting_subscriptions(product_id)
    notifications = NotificationService(session)
    for sub in subs:
        notifications.enqueue_email("back_in_stock", sub.email, {"product": product.name, "url": f"{AppConfig.get().store_base_url.rstrip('/')}/products/{product.slug}"})
        customer = repo.active_customer_by_email(sub.email)
        if customer and notifications.has_device("customer", customer.id):  # a signed-in app user also gets it on their phone
            notifications.enqueue_push("customer", customer.id, "Back in stock", f"{product.name} is available again.", f"{AppConfig.get().store_base_url.rstrip('/')}/products/{product.slug}", deep_link=deep_link(f"products/{product.slug}"))
        sub.notified_at = utcnow()
    repo.flush()
    return len(subs)


def after_change(session: Session, product_id: str, before_available: int) -> None:
    """Call after on_hand or reserved moved. `before_available` is the value before the change."""
    lvl = InventoryRepo(session).get_level(product_id)
    now = available_of(lvl)
    refresh_alert(session, product_id)
    if before_available <= 0 < now:
        notify_back_in_stock(session, product_id)
