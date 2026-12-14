"""Push devices, delivery receipts and the staff view of the outbox."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from datetime import datetime
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from schemas.auth_schema import Notification
from schemas.notification_schema import PushDevice
from modules.notification.notification_consent_service import ConsentService
from modules.notification.notification_repo import NotificationRepo
from modules.notification.notification_exceptions import InvalidPushToken, NotFailed, NotificationNotFound, ProviderNotSupported
from utils.exceptions import InvalidPayload, Unauthorized

EXPO_TOKEN = re.compile(r"^(Exponent|Expo)PushToken\[[A-Za-z0-9_\-]{6,200}\]$")


class DeviceService:
    def __init__(self, session: Session) -> None:
        self.repo = NotificationRepo(session)

    def register(self, owner_type: str, owner_id: str, token: str, platform: str) -> dict[str, Any]:
        if not EXPO_TOKEN.match(token):
            raise InvalidPushToken(details=[{"field": "token", "code": "INVALID", "message": "Expected ExponentPushToken[...]"}])
        device = self.repo.device_by_token(token, lock=True)
        if device is None:
            device = PushDevice(id=new_id("device"), owner_type=owner_type, owner_id=owner_id, token=token, platform=platform)
        else:  # the same phone signed in as someone else: the token belongs to the latest owner
            device.owner_type, device.owner_id, device.platform, device.active = owner_type, owner_id, platform, True
            device.last_seen_at = func.now()
        self.repo.add_device(device)
        return {"id": device.id, "platform": device.platform, "active": True}

    def unregister(self, owner_type: str, owner_id: str, token: str) -> None:
        device = self.repo.owned_device(token, owner_type, owner_id)
        if device is not None:
            device.active = False

    def customer_exists(self, customer_id: str) -> bool:
        return self.repo.customer_exists(customer_id)


def apply_receipts(session: Session, provider: str, raw: bytes, signature: str) -> dict[str, Any]:
    """Provider delivery receipts (delivered / opened / clicked / bounced / complained / failed), authenticated by an HMAC of the body."""
    secret = AppConfig.get().notification_webhook_secret
    if provider != "generic":
        raise ProviderNotSupported()
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest() if secret else ""
    if not secret or not signature or not hmac.compare_digest(expected, signature):
        raise Unauthorized("Invalid signature.")
    try:
        events = json.loads(raw)["events"]
        assert isinstance(events, list) and len(events) <= 1000
    except (ValueError, KeyError, AssertionError, TypeError):
        raise InvalidPayload()
    repo, consent = NotificationRepo(session), ConsentService(session)
    matched = unknown = 0
    for e in events:
        n = repo.notification_by_provider_id(str(e.get("messageId", ""))) if e.get("messageId") else None
        if n is None:
            unknown += 1
            continue
        matched += 1
        at = datetime.fromisoformat(e["at"]) if e.get("at") else datetime.now().astimezone()
        kind = e.get("event")
        if kind == "delivered" and n.delivered_at is None:
            n.delivered_at = at
        elif kind == "opened" and n.opened_at is None:
            n.opened_at = at
        elif kind == "clicked" and n.clicked_at is None:
            n.clicked_at = at
        elif kind == "bounced":
            n.bounced_at = n.bounced_at or at
            if e.get("bounceType", "hard") == "hard" and n.channel == "email":
                consent.suppress(n.recipient, "bounce")  # a dead address: no more promotions there
        elif kind == "complained" and n.channel == "email":
            consent.suppress(n.recipient, "complaint")
            if n.customer_id:
                consent.set_prefs(n.customer_id, {"email": False}, "complaint")
        elif kind == "failed":
            n.status, n.last_error = "failed", str(e.get("reason", "provider reported a failure"))[:500]
    return {"received": len(events), "matched": matched, "unknown": unknown}


def outbox(session: Session, *, filters: dict[str, str | None], q: str | None, limit: int, offset: int) -> list[Notification]:
    return NotificationRepo(session).outbox_page(filters=filters, q=q, limit=limit, offset=offset)


def retry_failed(session: Session, notification_id: str) -> Notification:
    n = NotificationRepo(session).get_notification(notification_id, lock=True)
    if n is None:
        raise NotificationNotFound()
    if n.status != "failed":
        raise NotFailed()
    n.status, n.attempts, n.next_attempt_at, n.last_error = "queued", 0, None, None
    return n
