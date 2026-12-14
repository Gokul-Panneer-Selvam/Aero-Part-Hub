"""Database access for notifications (ORM): the outbox, push devices, consent, suppression and broadcasts."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from schemas.auth_schema import Customer, Notification, WishlistItem
from schemas.catalogue_schema import Deal, Product
from schemas.commerce_schema import CartOffer, Coupon, Order
from schemas.notification_schema import Broadcast, ConsentEvent, EmailSuppression, NotificationPreference, PushDevice
from utils.query_util import like


class NotificationRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def flush(self) -> None:
        self.s.flush()

    # ── outbox ──
    def add_notification(self, n: Notification) -> None:
        self.s.add(n)

    def due_for_dispatch(self, now: datetime, limit: int) -> list[Notification]:
        """Queued rows whose time has come; claimed with SKIP LOCKED so concurrent workers never double-send."""
        stmt = (
            select(Notification).where(Notification.status == "queued", (Notification.next_attempt_at.is_(None)) | (Notification.next_attempt_at <= now))
            .order_by(Notification.created_at).limit(limit).with_for_update(skip_locked=True)
        )
        return list(self.s.execute(stmt).scalars())

    def get_notification(self, notification_id: str, lock: bool = False) -> Notification | None:
        stmt = select(Notification).where(Notification.id == notification_id)
        return self.s.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()

    def notification_by_provider_id(self, message_id: str) -> Notification | None:
        return self.s.execute(select(Notification).where(Notification.provider_message_id == message_id).with_for_update()).scalars().first()

    def outbox_page(self, *, filters: dict[str, str | None], q: str | None, limit: int, offset: int) -> list[Notification]:
        """`filters` maps Notification column names (status, template, channel, category, broadcast_id) to wanted values; empty ones are ignored."""
        stmt = select(Notification)
        for column, value in filters.items():
            if value:
                stmt = stmt.where(getattr(Notification, column) == value)
        if q:
            stmt = stmt.where(Notification.recipient.ilike(like(q)))
        return list(self.s.execute(stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).offset(offset).limit(limit + 1)).scalars())

    def purge(self, delivered_before: datetime, failed_before: datetime) -> int:
        done = self.s.execute(delete(Notification).where(Notification.status.in_(("sent", "skipped")), Notification.created_at < delivered_before))
        failed = self.s.execute(delete(Notification).where(Notification.status == "failed", Notification.created_at < failed_before))
        return (done.rowcount or 0) + (failed.rowcount or 0)

    def get_cart_offer(self, offer_id: str) -> CartOffer | None:
        return self.s.get(CartOffer, offer_id)

    # ── customers and devices ──
    def customer_id_by_email(self, email: str) -> str | None:
        return self.s.execute(select(Customer.id).where(func.lower(Customer.email) == email.strip().lower())).scalar_one_or_none()

    def customer_exists(self, customer_id: str) -> bool:
        return self.s.get(Customer, customer_id) is not None

    def has_active_device(self, owner_type: str, owner_id: str) -> bool:
        return self.s.execute(select(PushDevice.id).where(PushDevice.owner_type == owner_type, PushDevice.owner_id == owner_id, PushDevice.active).limit(1)).first() is not None

    def active_devices(self, owner_type: str, owner_id: str) -> list[PushDevice]:
        return list(self.s.execute(select(PushDevice).where(PushDevice.owner_type == owner_type, PushDevice.owner_id == owner_id, PushDevice.active)).scalars())

    def device_by_token(self, token: str, lock: bool = False) -> PushDevice | None:
        stmt = select(PushDevice).where(PushDevice.token == token)
        return self.s.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()

    def owned_device(self, token: str, owner_type: str, owner_id: str) -> PushDevice | None:
        return self.s.execute(select(PushDevice).where(PushDevice.token == token, PushDevice.owner_type == owner_type, PushDevice.owner_id == owner_id)).scalar_one_or_none()

    def add_device(self, device: PushDevice) -> None:
        self.s.add(device)
        self.s.flush()

    def customers_with_devices(self) -> set[str]:
        return set(self.s.execute(select(PushDevice.owner_id).where(PushDevice.owner_type == "customer", PushDevice.active)).scalars())

    # ── consent and suppression ──
    def get_preferences(self, customer_id: str) -> NotificationPreference | None:
        return self.s.get(NotificationPreference, customer_id)

    def preferences_for(self, customer_ids: list[str]) -> dict[str, NotificationPreference]:
        if not customer_ids:
            return {}
        return {r.customer_id: r for r in self.s.execute(select(NotificationPreference).where(NotificationPreference.customer_id.in_(customer_ids))).scalars()}

    def add_preferences(self, row: NotificationPreference) -> None:
        self.s.add(row)

    def add_consent_event(self, event: ConsentEvent) -> None:
        self.s.add(event)

    def consent_history(self, customer_id: str, limit: int = 50) -> list[ConsentEvent]:
        return list(self.s.execute(select(ConsentEvent).where(ConsentEvent.customer_id == customer_id).order_by(ConsentEvent.at.desc(), ConsentEvent.id.desc()).limit(limit)).scalars())

    def is_suppressed(self, email: str) -> bool:
        return self.s.get(EmailSuppression, email) is not None

    def add_suppression(self, email: str, reason: str) -> None:
        if self.s.get(EmailSuppression, email) is None:
            self.s.add(EmailSuppression(email=email, reason=reason))
            self.s.flush()

    # ── broadcasts ──
    def get_deal(self, deal_id: str) -> Deal | None:
        return self.s.get(Deal, deal_id)

    def get_product(self, product_id: str) -> Product | None:
        return self.s.get(Product, product_id)

    def get_coupon(self, coupon_id: str) -> Coupon | None:
        return self.s.get(Coupon, coupon_id)

    def audience(self, *, account_type: str | None, bought_since: datetime | None, wishlisted_product: str | None, limit: int) -> list[Customer]:
        """Active customers, optionally only business/consumer accounts, recent paying buyers or people with a product on their wishlist."""
        stmt = select(Customer).where(Customer.status == "active")
        if account_type:
            stmt = stmt.where(Customer.account_type == account_type)
        if bought_since is not None:
            stmt = stmt.where(Customer.id.in_(select(Order.customer_id).where(Order.kind == "sale", Order.payment_status == "paid", Order.paid_at >= bought_since)))
        if wishlisted_product is not None:
            stmt = stmt.where(Customer.id.in_(select(WishlistItem.customer_id).where(WishlistItem.product_id == wishlisted_product)))
        return list(self.s.execute(stmt.order_by(Customer.id).limit(limit)).scalars())

    def broadcast_by_key(self, key: str) -> Broadcast | None:
        return self.s.execute(select(Broadcast).where(Broadcast.idempotency_key == key)).scalar_one_or_none()

    def add_broadcast(self, b: Broadcast) -> None:
        self.s.add(b)
        self.s.flush()

    def get_broadcast(self, broadcast_id: str, lock: bool = False) -> Broadcast | None:
        stmt = select(Broadcast).where(Broadcast.id == broadcast_id)
        return self.s.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()

    def broadcasts_page(self, limit: int, offset: int) -> list[Broadcast]:
        return list(self.s.execute(select(Broadcast).order_by(Broadcast.created_at.desc(), Broadcast.id.desc()).offset(offset).limit(limit + 1)).scalars())

    def due_broadcast_ids(self, now: datetime) -> list[str]:
        return list(self.s.execute(select(Broadcast.id).where(Broadcast.status == "scheduled", Broadcast.scheduled_for <= now).order_by(Broadcast.scheduled_for)).scalars())

    def broadcast_metrics(self, broadcast_id: str) -> list[Any]:
        stmt = select(
            Notification.channel, func.count().label("total"), func.count().filter(Notification.status == "queued").label("queued"), func.count().filter(Notification.status == "sent").label("sent"),
            func.count().filter(Notification.status == "skipped").label("skipped"), func.count().filter(Notification.status == "failed").label("failed"),
            func.count(Notification.delivered_at).label("delivered"), func.count(Notification.opened_at).label("opened"), func.count(Notification.clicked_at).label("clicked"), func.count(Notification.bounced_at).label("bounced"),
        ).where(Notification.broadcast_id == broadcast_id).group_by(Notification.channel)
        return list(self.s.execute(stmt).all())

