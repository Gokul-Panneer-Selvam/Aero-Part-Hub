"""Notification outbox: rows are written in the business transaction and delivered after commit (never inside it).

Channels are email, push (Expo) and WhatsApp. A failed delivery is retried with backoff (1 min, 5 min, 30 min, 2 h, 6 h) and then
parked as `failed` for staff to see and retry. Promotional rows re-check consent and suppression at the moment of sending, so a
customer who opts out while a message is queued is not sent it.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from clients.db_client import UnitOfWork
from utils.id_util import new_id
from schemas.auth_schema import Notification
from modules.notification.notification_repo import NotificationRepo
from clients.email_client import EmailChannelFactory, OutboundEmail
from modules.notification.notification_consent_service import ConsentService, one_click_url, unsubscribe_url
from clients.push_client import PushChannelFactory, PushMessage, WhatsAppChannelFactory, WhatsAppMessage
from modules.notification.notification_template_util import MARKETING, SENSITIVE, render

log = logging.getLogger("aeroparthub.notifications")
MAX_ATTEMPTS = 5
BACKOFF_SECONDS = (60, 300, 1800, 7200, 21600)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class NotificationService:
    def __init__(self, session: Session, uow: UnitOfWork | None = None) -> None:
        self.s = session
        self.uow = uow
        self.repo = NotificationRepo(session)
        self.consent = ConsentService(session)

    def _add(self, **fields: Any) -> str:
        n = Notification(id=new_id("notification"), **fields)
        self.repo.add_notification(n)
        if self.uow is not None:
            self.uow.after_commit(dispatch_pending)
        return n.id

    def enqueue_email(self, template: str, to: str, params: dict, *, customer_id: str | None = None, broadcast_id: str | None = None) -> str | None:
        """Queue an email. Promotional templates need the customer's consent and a deliverable address; returns None when they are not sent."""
        render(template, {**params, "unsubscribeUrl": "x"} if template in MARKETING else params)  # fail fast on a bad template or params, inside the transaction
        category = "marketing" if template in MARKETING else "transactional"
        if category == "marketing":
            customer_id = customer_id or self.repo.customer_id_by_email(to)
            if customer_id and not self.consent.allowed(customer_id, "email"):
                return None
            if self.consent.is_suppressed(to):
                return None
            if customer_id:
                params = {**params, "unsubscribeUrl": unsubscribe_url(customer_id, "email")}
        return self._add(template=template, channel="email", recipient=to.lower(), params=params, category=category, customer_id=customer_id, broadcast_id=broadcast_id)

    def has_device(self, owner_type: str, owner_id: str) -> bool:
        return self.repo.has_active_device(owner_type, owner_id)

    def enqueue_push(self, owner_type: str, owner_id: str, title: str, body: str, url: str | None = None, *, broadcast_id: str | None = None, category: str = "transactional", deep_link: str | None = None) -> str | None:
        """`url` is the storefront page; `deep_link` (aeroparthub://…) opens the same screen inside the app."""
        if category == "marketing" and owner_type == "customer" and not self.consent.allowed(owner_id, "push"):
            return None
        return self._add(template="push_message", channel="push", recipient=f"{owner_type}:{owner_id}", params={"title": title, "body": body, "url": url or "", "deepLink": deep_link or ""}, category=category,
                         customer_id=owner_id if owner_type == "customer" else None, broadcast_id=broadcast_id)

    def enqueue_whatsapp(self, customer_id: str, phone: str, template: str, params: list[str], link: str, *, broadcast_id: str | None = None) -> str | None:
        if not self.consent.allowed(customer_id, "whatsapp"):
            return None
        return self._add(template="whatsapp_message", channel="whatsapp", recipient=phone, params={"template": template, "values": params, "link": link}, category="marketing",
                         customer_id=customer_id, broadcast_id=broadcast_id)


def _deliver(session: Session, n: Notification) -> str:
    """Send one row. Returns "sent" or "skipped" (nothing to send to, or the customer opted out); raises when the provider fails."""
    consent = ConsentService(session)
    marketing = n.category == "marketing"
    if n.channel == "email":
        if marketing and n.customer_id and (not consent.allowed(n.customer_id, "email") or consent.is_suppressed(n.recipient)):
            n.last_error = "opted_out_or_suppressed"
            return "skipped"
        subject, text, html = render(n.template, n.params)
        headers = {}
        if marketing and n.customer_id:
            headers = {"List-Unsubscribe": f"<{one_click_url(n.customer_id)}>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}
        result = EmailChannelFactory.create().send(OutboundEmail(to=n.recipient, subject=subject, text=text, html=html, template=n.template, params=dict(n.params), headers=headers))
        n.provider_message_id = result.message_id
        return "sent"
    if n.channel == "push":
        if marketing and n.customer_id and not consent.allowed(n.customer_id, "push"):
            n.last_error = "opted_out"
            return "skipped"
        owner_type, _, owner_id = n.recipient.partition(":")
        devices = NotificationRepo(session).active_devices(owner_type, owner_id)
        if not devices:
            n.last_error = "no_device"
            return "skipped"
        results = PushChannelFactory.create().send([d.token for d in devices], PushMessage(n.params["title"], n.params["body"], {"url": n.params.get("url", ""), "deepLink": n.params.get("deepLink", "")}))
        gone = {r.token for r in results if r.invalid}
        for device in devices:
            if device.token in gone:
                device.active = False  # Expo says the app was uninstalled: stop sending to it
        if any(r.ok for r in results):
            return "sent"
        if gone and len(gone) == len(results):
            n.last_error = "devices_gone"
            return "skipped"
        raise RuntimeError("; ".join(sorted({r.error or "rejected" for r in results})))
    if n.channel == "whatsapp":
        if n.customer_id and not consent.allowed(n.customer_id, "whatsapp"):
            n.last_error = "opted_out"
            return "skipped"
        n.provider_message_id = WhatsAppChannelFactory.create().send(n.recipient, WhatsAppMessage(n.params["template"], n.params["values"], n.params.get("link", "")))
        return "sent"
    raise RuntimeError(f"Unknown channel {n.channel}")


def dispatch_pending(limit: int = 25) -> int:
    """Send queued notifications that are due. Safe to run concurrently (rows are claimed with SKIP LOCKED) and to retry."""
    sent = 0
    with UnitOfWork() as uow:
        s = uow.session
        for n in NotificationRepo(s).due_for_dispatch(_now(), limit):
            n.attempts += 1
            try:
                outcome = _deliver(s, n)
                n.status, n.next_attempt_at = outcome, None
                if outcome == "sent":
                    n.sent_at, n.last_error = _now(), None
                    sent += 1
                _after_status(s, n, outcome)
                if n.template in SENSITIVE and outcome == "sent":
                    n.params = {"redacted": True}  # never keep OTP codes / reset links at rest after delivery
            except Exception as exc:  # provider outage etc.: retry later with backoff, give up after MAX_ATTEMPTS
                log.warning("Notification %s failed (attempt %s): %s", n.id, n.attempts, exc)
                n.last_error = str(exc)[:500]
                if n.attempts >= MAX_ATTEMPTS:
                    n.status = "failed"
                    _after_status(s, n, "failed")
                else:
                    n.next_attempt_at = _now() + timedelta(seconds=BACKOFF_SECONDS[min(n.attempts - 1, len(BACKOFF_SECONDS) - 1)])
    return sent


def _after_status(session: Session, n: Notification, outcome: str) -> None:
    """Domain objects that wait for delivery (a recovery offer is 'sent' only once its email really went out)."""
    if n.template == "cart_offer" and n.params.get("offerId"):
        offer = NotificationRepo(session).get_cart_offer(n.params["offerId"])
        if offer is not None and offer.state in ("queued", "failed"):
            offer.state = "sent" if outcome == "sent" else "failed"


def purge_old_notifications(days: int | None = None) -> int:
    """Retention: delete delivered and skipped notifications older than the retention period. Failed ones stay twice as long for diagnosis."""
    from config import AppConfig

    keep = days if days is not None else AppConfig.get().notification_retention_days
    with UnitOfWork() as uow:
        return NotificationRepo(uow.session).purge(_now() - timedelta(days=keep), _now() - timedelta(days=keep * 2))
