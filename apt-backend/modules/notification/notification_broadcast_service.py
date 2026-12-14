"""Offer and sale broadcasts (FR-072): preview, send now or later, and delivery metrics.

An admin picks the channels and the audience, optionally links a deal or coupon (its title, discount, products and validity fill the
message), previews exactly what each channel will say and how many people it will reach, then sends. Only customers who have not
opted out of promotions on a channel receive it there, and only on channels that are configured. Consent is checked again when each
message is actually sent.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from clients.db_client import UnitOfWork
from utils.id_util import new_id
from schemas.auth_schema import Customer
from schemas.notification_schema import Broadcast
from modules.notification.notification_repo import NotificationRepo
from modules.notification.notification_consent_service import CHANNELS, ConsentService
from clients.push_client import PushChannelFactory, WhatsAppChannelFactory
from modules.notification.notification_service import NotificationService, dispatch_pending
from modules.notification.notification_template_util import render
from modules.order.order_invoice_service import IST
from modules.notification.notification_exceptions import AudienceTooLarge, BroadcastNotFound, ChannelNotConfigured, EmptyAudience, InvalidLink, InvalidSchedule, NotCancellable, TitleRequired
from utils.exceptions import CouponNotFound, DealNotFound, ReferencedProductNotFound
from modules.notification.notification_dto import PreviewBroadcastOut

AUDIENCES = ("all_customers", "b2c", "b2b", "recent_buyers", "wishlist_of")
WHATSAPP_TEMPLATE = "offer_announcement"  # must exist, approved, in the WhatsApp Business account


def _now() -> datetime:
    return datetime.now(timezone.utc)


def available_channels() -> dict[str, bool]:
    return {"email": True, "push": PushChannelFactory.create().configured, "whatsapp": WhatsAppChannelFactory.create().configured}


def money_label(discount_type: str, value: float | Decimal) -> str:
    return f"{float(value):g}% off" if discount_type == "percentage" else f"₹{float(value) / 100:,.0f} off"


class BroadcastService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = NotificationRepo(session)
        self.cfg = AppConfig.get()
        self.consent = ConsentService(session)

    # ── content ──────────────────────────────────────────────────────────────
    def _link(self, url: str | None, default_path: str = "") -> str:
        """Only links into our own storefront: a broadcast must not become a way to send customers anywhere else."""
        base = self.cfg.store_base_url.rstrip("/")
        if not url:
            return base + default_path
        if url.startswith("/") and not url.startswith("//"):
            return base + url
        if url == base or url.startswith(base + "/"):
            return url
        raise InvalidLink(details=[{"field": "ctaUrl", "code": "EXTERNAL", "message": "Use a storefront link"}])

    def content(self, d: dict[str, Any]) -> dict[str, Any]:
        title, details, valid, cta = d.get("title"), list(d.get("details") or []), d.get("valid_until"), d.get("cta_url")
        deal_id, coupon_id = d.get("deal_id"), d.get("coupon_id")
        default_path = ""
        if deal_id:
            deal = self.repo.get_deal(deal_id)
            if deal is None:
                raise DealNotFound()
            product = self.repo.get_product(deal.product_id)
            title = title or deal.name
            details = details or [f"{product.name}: {money_label(deal.discount_type, deal.value)}"]
            valid = valid or deal.ends_at.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")
            default_path = f"/products/{product.slug}"
        if coupon_id:
            coupon = self.repo.get_coupon(coupon_id)
            if coupon is None:
                raise CouponNotFound()
            title = title or f"Use code {coupon.code}"
            details = details or [f"Code {coupon.code}: {money_label(coupon.discount_type, coupon.value)}"] + ([f"On orders above ₹{coupon.min_order_paise / 100:,.0f}"] if coupon.min_order_paise else [])
            valid = valid or (coupon.expires_on.strftime("%d %b %Y") if coupon.expires_on else None)
        if not title:
            raise TitleRequired(details=[{"field": "title", "code": "REQUIRED", "message": "Required"}])
        return {"title": title, "subject": d.get("subject") or title, "message": d["message"], "details": details, "valid_until": valid, "cta_url": self._link(cta, default_path)}

    def _email_params(self, c: dict[str, Any], name: str) -> dict[str, Any]:
        return {"name": name, "subject": c["subject"], "title": c["title"], "message": c["message"], "details": c["details"], "validUntil": c["valid_until"], "url": c["cta_url"]}

    # ── audience ─────────────────────────────────────────────────────────────
    def customers(self, audience: dict[str, Any]) -> list[Customer]:
        kind = audience["type"]
        account_type, bought_since, wishlisted = None, None, None
        if kind in ("b2c", "b2b"):
            account_type = kind
        elif kind == "recent_buyers":
            bought_since = _now() - timedelta(days=int(audience.get("days") or 30))
        elif kind == "wishlist_of":
            product_id = audience.get("product_id")
            if not product_id or self.repo.get_product(product_id) is None:
                raise ReferencedProductNotFound("Choose an existing product for this audience.", details=[{"field": "audience.productId", "code": "NOT_FOUND", "message": str(product_id)}])
            wishlisted = product_id
        rows = self.repo.audience(account_type=account_type, bought_since=bought_since, wishlisted_product=wishlisted, limit=self.cfg.broadcast_max_audience + 1)
        if len(rows) > self.cfg.broadcast_max_audience:
            raise AudienceTooLarge(f"A broadcast can reach at most {self.cfg.broadcast_max_audience} customers. Narrow the audience.")
        return rows

    def reach(self, customers: list[Customer], channels: list[str]) -> dict[str, Any]:
        """Who can receive it on which channel, and why the others cannot."""
        prefs = self.consent.prefs_for([c.id for c in customers])
        devices = self.repo.customers_with_devices() if "push" in channels else set()
        recipients: dict[str, list[Customer]] = {ch: [] for ch in channels}
        stats = {ch: {"recipients": 0, "optedOut": 0, "suppressed": 0, "noDestination": 0} for ch in channels}
        for c in customers:
            for ch in channels:
                if not prefs[c.id][ch]:
                    stats[ch]["optedOut"] += 1
                elif ch == "email" and self.consent.is_suppressed(c.email):
                    stats[ch]["suppressed"] += 1
                elif (ch == "push" and c.id not in devices) or (ch == "whatsapp" and not c.phone):
                    stats[ch]["noDestination"] += 1
                else:
                    recipients[ch].append(c)
                    stats[ch]["recipients"] += 1
        reached = {c.id for lst in recipients.values() for c in lst}
        return {"recipients": recipients, "channels": stats, "audienceSize": len(reached), "audienceCustomers": len(customers)}

    def _check_channels(self, channels: list[str]) -> dict[str, bool]:
        available = available_channels()
        missing = [c for c in channels if not available[c]]
        if missing:
            raise ChannelNotConfigured(f"{', '.join(missing)} is not set up yet, so it cannot be used.", details=[{"field": "channels", "code": "NOT_CONFIGURED", "message": m} for m in missing])
        return available

    def preview(self, d: dict[str, Any]) -> PreviewBroadcastOut:
        c = self.content(d)
        available = available_channels()
        warnings = [{"code": "CHANNEL_NOT_CONFIGURED", "channel": ch} for ch in d["channels"] if not available[ch]]
        reach = self.reach(self.customers(d["audience"]), [ch for ch in d["channels"] if available[ch]])
        _, text_, html = render("broadcast", {**self._email_params(c, "Customer"), "unsubscribeUrl": "https://example.invalid/unsubscribe"})
        previews: dict[str, Any] = {}
        if "email" in d["channels"]:
            previews["email"] = {"subject": c["subject"], "text": text_, "html": html}
        if "push" in d["channels"]:
            previews["push"] = {"title": c["title"], "body": c["message"][:140], "url": c["cta_url"]}
        if "whatsapp" in d["channels"]:
            previews["whatsapp"] = {"template": WHATSAPP_TEMPLATE, "values": [c["title"], "; ".join(c["details"]), c["cta_url"]]}
        if reach["audienceSize"] == 0:
            warnings.append({"code": "EMPTY_AUDIENCE"})
        if d.get("scheduled_for"):
            warnings.append({"code": "AUDIENCE_RECHECKED_AT_SEND_TIME"})
        return PreviewBroadcastOut.of({"content": {**c, "details": c["details"]}, "audienceSize": reach["audienceSize"], "audienceCustomers": reach["audienceCustomers"], "channels": reach["channels"], "previews": previews, "warnings": warnings,
                "availableChannels": available})

    # ── create / send ────────────────────────────────────────────────────────
    def create(self, d: dict[str, Any], staff_id: str, idempotency_key: str | None) -> tuple[Broadcast, bool]:
        if idempotency_key:
            existing = self.repo.broadcast_by_key(idempotency_key)
            if existing is not None:
                return existing, False
        self._check_channels(d["channels"])
        c = self.content(d)
        reach = self.reach(self.customers(d["audience"]), d["channels"])
        if reach["audienceSize"] == 0:
            raise EmptyAudience()
        when = d.get("scheduled_for")
        if when is not None and (when <= _now() or when > _now() + timedelta(days=30)):
            raise InvalidSchedule(details=[{"field": "scheduledFor", "code": "INVALID", "message": "Future time, up to 30 days"}])
        b = Broadcast(
            id=new_id("broadcast"), title=c["title"], subject=c["subject"], message=c["message"], cta_url=c["cta_url"], details=c["details"], valid_until=c["valid_until"], channels=list(d["channels"]),
            audience=d["audience"], deal_id=d.get("deal_id"), coupon_id=d.get("coupon_id"), status="scheduled", scheduled_for=when, audience_size=reach["audienceSize"], created_by=staff_id, idempotency_key=idempotency_key,
        )
        self.repo.add_broadcast(b)
        if when is None:
            self.materialize(b.id)
        return b, True

    def materialize(self, broadcast_id: str, uow: UnitOfWork | None = None) -> int:
        """Turn a due broadcast into outbox rows, once. Customers are chosen now, so later opt-outs are honoured."""
        b = self.repo.get_broadcast(broadcast_id, lock=True)
        if b.status != "scheduled":
            return 0
        reach = self.reach(self.customers(b.audience), [ch for ch in b.channels if available_channels()[ch]])
        content = {"title": b.title, "subject": b.subject, "message": b.message, "details": b.details, "valid_until": b.valid_until, "cta_url": b.cta_url}
        notifications = NotificationService(self.s, uow)
        created = 0
        for customer in reach["recipients"].get("email", []):
            created += bool(notifications.enqueue_email("broadcast", customer.email, self._email_params(content, customer.full_name.split(" ")[0]), customer_id=customer.id, broadcast_id=b.id))
        for customer in reach["recipients"].get("push", []):
            created += bool(notifications.enqueue_push("customer", customer.id, b.title, b.message[:140], b.cta_url, broadcast_id=b.id, category="marketing"))
        for customer in reach["recipients"].get("whatsapp", []):
            created += bool(notifications.enqueue_whatsapp(customer.id, customer.phone, WHATSAPP_TEMPLATE, [b.title, "; ".join(b.details), b.cta_url], b.cta_url, broadcast_id=b.id))
        b.status, b.sent_at, b.audience_size = "sent", _now(), reach["audienceSize"]
        self.repo.flush()
        return created

    def cancel(self, broadcast_id: str) -> Broadcast:
        b = self.repo.get_broadcast(broadcast_id, lock=True)
        if b is None:
            raise BroadcastNotFound()
        if b.status != "scheduled":
            raise NotCancellable(f"This broadcast is already {b.status}.")
        b.status, b.cancelled_at = "cancelled", _now()
        return b

    # ── views ────────────────────────────────────────────────────────────────
    def view(self, b: Broadcast, *, with_metrics: bool = False) -> dict[str, Any]:
        out = {
            "id": b.id, "title": b.title, "subject": b.subject, "message": b.message, "details": b.details, "validUntil": b.valid_until, "ctaUrl": b.cta_url, "channels": b.channels, "audience": b.audience,
            "dealId": b.deal_id, "couponId": b.coupon_id, "status": b.status, "scheduledFor": b.scheduled_for, "audienceSize": b.audience_size, "createdAt": b.created_at, "sentAt": b.sent_at, "cancelledAt": b.cancelled_at,
        }
        if with_metrics:
            out["metrics"] = self.metrics(b.id)
        return out

    def metrics(self, broadcast_id: str) -> dict[str, Any]:
        rows = self.repo.broadcast_metrics(broadcast_id)
        by_channel = {r.channel: {k: getattr(r, k) for k in ("total", "queued", "sent", "skipped", "failed", "delivered", "opened", "clicked", "bounced")} for r in rows}
        totals = {k: sum(v[k] for v in by_channel.values()) for k in ("total", "queued", "sent", "skipped", "failed", "delivered", "opened", "clicked", "bounced")}
        return {"totals": totals, "byChannel": by_channel, "deliveryComplete": totals["queued"] == 0, "conversions": None, "note": "Delivered, opened and clicked come from the provider's receipts, where it sends them. Conversions are not tracked."}


def send_due_broadcasts() -> int:
    """Run the broadcasts whose time has come (scheduled sends). Returns how many were started."""
    with UnitOfWork() as uow:
        ids = NotificationRepo(uow.session).due_broadcast_ids(_now())
    started = 0
    for broadcast_id in ids:
        with UnitOfWork() as uow:
            if BroadcastService(uow.session).materialize(broadcast_id, uow) or True:
                started += 1
    return started


def dispatch_all() -> int:
    return dispatch_pending(AppConfig.get().notification_dispatch_batch)


__all__ = ["BroadcastService", "send_due_broadcasts", "dispatch_all", "available_channels", "CHANNELS", "AUDIENCES"]


def list_broadcasts(session: Session, limit: int, offset: int) -> list[Broadcast]:
    return NotificationRepo(session).broadcasts_page(limit, offset)


def find_broadcast(session: Session, broadcast_id: str) -> Broadcast:
    b = NotificationRepo(session).get_broadcast(broadcast_id)
    if b is None:
        raise BroadcastNotFound()
    return b
