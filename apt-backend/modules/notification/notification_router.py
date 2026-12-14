"""Notification preferences and opt-out, push devices, offer broadcasts, delivery receipts and the outbox (FR-072, FR-089 backend, FR-071)."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from clients.db_client import UnitOfWork, get_uow
from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.ratelimit_util import rate_limit
from utils.security_util import AdminContext, CustomerContext, get_customer, require_permission
from schemas.auth_schema import Notification
from schemas.notification_schema import Broadcast
from modules.audit.audit_service import AuditService
from modules.notification.notification_broadcast_service import BroadcastService, available_channels, dispatch_all, find_broadcast, list_broadcasts as list_broadcast_rows
from modules.notification.notification_consent_service import ConsentService, read_unsubscribe_token
from modules.notification.notification_service import MAX_ATTEMPTS
from modules.order.order_router import json_response
from utils.route_util import TypedRoute
from modules.notification.notification_dto import CancelBroadcastOut, CreateBroadcastOut, DeliveryReceiptsOut, GetBroadcastOut, GetPreferencesOut, ListBroadcastsOut, ListOutboxOut, PreviewBroadcastOut, PutPreferencesOut, RegisterMyDeviceOut, RegisterStaffDeviceOut, RetryNotificationOut, UnsubscribeInfoOut, UnsubscribeOneClickOut, UnsubscribeOut
from modules.notification.notification_admin_service import DeviceService, apply_receipts, outbox, retry_failed
from modules.notification.notification_dto import BroadcastIn, DeviceIn, PreferencesIn, TokenIn, UnsubscribeIn
from modules.notification.notification_exceptions import InvalidIdempotencyKey, LinkInvalid
from utils.exceptions import PayloadTooLarge

router = APIRouter(route_class=TypedRoute)
Channel = Literal["email", "push", "whatsapp"]
EXPO_TOKEN = re.compile(r"^(Exponent|Expo)PushToken\[[A-Za-z0-9_\-]{6,200}\]$")


# ───────────── customer: preferences and devices ─────────────
def _prefs_view(uow: UnitOfWork, customer_id: str) -> dict:
    consent = ConsentService(uow.session)
    return {"marketing": consent.prefs(customer_id), "availableChannels": available_channels(), "history": consent.history(customer_id),
            "note": "Order, shipping and payment messages are always sent. These choices cover offers and sales."}


@router.get("/me/notification-preferences", tags=["Notifications"], summary="Which promotional channels I have opted in to", response_model=GetPreferencesOut)
def get_preferences(uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return json_response(_prefs_view(uow, me.id))


@router.put("/me/notification-preferences", tags=["Notifications"], summary="Opt in or out of promotions per channel; each change is recorded", response_model=PutPreferencesOut)
def put_preferences(dto: PreferencesIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    changes = {c: v for c, v in (("email", dto.marketing_email), ("push", dto.marketing_push), ("whatsapp", dto.marketing_whatsapp)) if v is not None}
    ConsentService(uow.session).set_prefs(me.id, changes, "profile")
    return json_response(_prefs_view(uow, me.id))


def _register(uow: UnitOfWork, owner_type: str, owner_id: str, dto: DeviceIn) -> dict:
    return DeviceService(uow.session).register(owner_type, owner_id, dto.token, dto.platform)


def _unregister(uow: UnitOfWork, owner_type: str, owner_id: str, token: str) -> None:
    DeviceService(uow.session).unregister(owner_type, owner_id, token)


@router.post("/me/devices", tags=["Notifications"], status_code=201, summary="Register this phone for push notifications (Expo token)", dependencies=[Depends(rate_limit("devices", 30, 600))], response_model=RegisterMyDeviceOut)
def register_my_device(dto: DeviceIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return json_response(_register(uow, "customer", me.id, dto), 201)


@router.delete("/me/devices", tags=["Notifications"], status_code=204, summary="Stop push notifications to this phone (call on sign-out)")
def unregister_my_device(dto: TokenIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    _unregister(uow, "customer", me.id, dto.token)
    return Response(status_code=204)


@router.post("/admin/devices", tags=["Admin Notifications"], status_code=201, summary="Register a staff phone for alerts such as low stock", response_model=RegisterStaffDeviceOut)
def register_staff_device(dto: DeviceIn, ctx: AdminContext = Depends(require_permission())):
    return json_response(_register(ctx.uow, "staff", ctx.staff.id, dto), 201)


@router.delete("/admin/devices", tags=["Admin Notifications"], status_code=204)
def unregister_staff_device(dto: TokenIn, ctx: AdminContext = Depends(require_permission())):
    _unregister(ctx.uow, "staff", ctx.staff.id, dto.token)
    return Response(status_code=204)


# ───────────── unsubscribe (signed links; opening a link changes nothing) ─────────────
def _do_unsubscribe(uow: UnitOfWork, token: str) -> dict:
    customer_id, channel = read_unsubscribe_token(token)
    if not DeviceService(uow.session).customer_exists(customer_id):
        raise LinkInvalid()
    ConsentService(uow.session).set_prefs(customer_id, {channel: False}, "unsubscribe_link")
    return {"channel": channel, "optedOut": True}


@router.get("/notifications/unsubscribe", tags=["Notifications"], summary="What an unsubscribe link is for. Changes nothing: confirm with POST", response_model=UnsubscribeInfoOut)
def unsubscribe_info(token: str = Query(min_length=10, max_length=2000)):
    _, channel = read_unsubscribe_token(token)
    return json_response({"channel": channel, "confirmRequired": True})


@router.post("/notifications/unsubscribe", tags=["Notifications"], summary="Opt out of promotions on the link's channel", dependencies=[Depends(rate_limit("unsubscribe", 30, 600))], response_model=UnsubscribeOut)
def unsubscribe(dto: UnsubscribeIn, uow: UnitOfWork = Depends(get_uow)):
    return json_response(_do_unsubscribe(uow, dto.token))


@router.post("/notifications/unsubscribe/one-click", tags=["Notifications"], summary="List-Unsubscribe-Post (RFC 8058) target used by mail apps", dependencies=[Depends(rate_limit("unsubscribe", 30, 600))], response_model=UnsubscribeOneClickOut)
def unsubscribe_one_click(token: str = Query(min_length=10, max_length=2000), uow: UnitOfWork = Depends(get_uow)):
    return json_response(_do_unsubscribe(uow, token))


# ───────────── provider delivery receipts (authenticated by signature) ─────────────
@router.post("/webhooks/notifications/{provider}", tags=["Webhooks"], summary="Delivery receipts: delivered, opened, clicked, bounced, complained, failed. Signature over the exact bytes", response_model=DeliveryReceiptsOut)
async def delivery_receipts(provider: str, request: Request, x_signature: str | None = Header(default=None)):
    from starlette.concurrency import run_in_threadpool

    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > 1024 * 1024:
            raise PayloadTooLarge()

    def work() -> dict:
        with UnitOfWork() as uow:
            return _receipts(uow, provider, bytes(raw), x_signature or "")

    return json_response(await run_in_threadpool(work))


def _receipts(uow: UnitOfWork, provider: str, raw: bytes, signature: str) -> dict:
    return apply_receipts(uow.session, provider, raw, signature)


# ───────────── admin: broadcasts (FR-072) ─────────────
def _audit(ctx: AdminContext, action: str, b: Broadcast, **after) -> None:
    AuditService(ctx.uow.session).record(ctx, module="marketing", action=action, entity_type="broadcast", entity_id=b.id, entity_ref=b.title, after={"channels": b.channels, "audience": b.audience, "audienceSize": b.audience_size, **after})


@router.post("/admin/broadcasts/preview", tags=["Admin Notifications"], summary="What each channel will say and how many customers it will reach (opted-out customers are excluded)", response_model=PreviewBroadcastOut)
def preview_broadcast(dto: BroadcastIn, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    return json_response(BroadcastService(ctx.uow.session).preview(dto.as_dict()))


@router.post("/admin/broadcasts", tags=["Admin Notifications"], status_code=201, summary="Send now, or schedule with scheduledFor. Idempotency-Key makes a repeat return the first one", response_model=CreateBroadcastOut)
def create_broadcast(dto: BroadcastIn, idempotency_key: str | None = Header(default=None), ctx: AdminContext = Depends(require_permission("marketing.write"))):
    if idempotency_key is not None and not (8 <= len(idempotency_key) <= 128):
        raise InvalidIdempotencyKey()
    service = BroadcastService(ctx.uow.session)
    b, created = service.create(dto.as_dict(), ctx.staff.id, idempotency_key)
    if created:
        _audit(ctx, "broadcast.scheduled" if b.status == "scheduled" else "broadcast.sent", b, scheduledFor=b.scheduled_for.isoformat() if b.scheduled_for else None)
        if b.status == "sent":
            ctx.uow.after_commit(dispatch_all)
    return json_response(service.view(b, with_metrics=True), 201 if created else 200)


@router.get("/admin/broadcasts", tags=["Admin Notifications"], summary="Broadcast history", response_model=ListBroadcastsOut)
def list_broadcasts(limit: int | None = None, cursor: str | None = None, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    rows = list_broadcast_rows(ctx.uow.session, lim, off)
    service = BroadcastService(ctx.uow.session)
    return json_response({"data": [service.view(b) for b in rows[:lim]], "page": page_info(lim, off, len(rows))})


@router.get("/admin/broadcasts/{broadcast_id}", tags=["Admin Notifications"], summary="One broadcast with delivery metrics", response_model=GetBroadcastOut)
def get_broadcast(broadcast_id: str, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    b = find_broadcast(ctx.uow.session, broadcast_id)
    return json_response(BroadcastService(ctx.uow.session).view(b, with_metrics=True))


@router.post("/admin/broadcasts/{broadcast_id}/cancel", tags=["Admin Notifications"], summary="Cancel a broadcast that has not started", response_model=CancelBroadcastOut)
def cancel_broadcast(broadcast_id: str, ctx: AdminContext = Depends(require_permission("marketing.write"))):
    service = BroadcastService(ctx.uow.session)
    b = service.cancel(broadcast_id)
    _audit(ctx, "broadcast.cancelled", b)
    return json_response(service.view(b))


# ───────────── admin: the outbox ─────────────
@router.get("/admin/notifications", tags=["Admin Notifications"], summary="The outbox: what was sent, what is waiting, what failed (no message bodies)", response_model=ListOutboxOut)
def list_outbox(
    status: Literal["queued", "sent", "skipped", "failed"] | None = None, template: str | None = None, channel: Channel | None = None, category: Literal["transactional", "marketing"] | None = None,
    q: str | None = None, broadcast_id: str | None = Query(default=None, alias="broadcastId"), limit: int | None = None, cursor: str | None = None, ctx: AdminContext = Depends(require_permission("notifications.manage")),
):
    lim, off = clamp_limit(limit), decode_cursor(cursor)
    rows = outbox(ctx.uow.session, filters={"status": status, "template": template, "channel": channel, "category": category, "broadcast_id": broadcast_id}, q=q, limit=lim, offset=off)
    data = [{"id": n.id, "template": n.template, "channel": n.channel, "category": n.category, "recipient": n.recipient, "status": n.status, "attempts": n.attempts, "lastError": n.last_error,
             "nextAttemptAt": n.next_attempt_at, "broadcastId": n.broadcast_id, "createdAt": n.created_at, "sentAt": n.sent_at, "deliveredAt": n.delivered_at, "openedAt": n.opened_at,
             "clickedAt": n.clicked_at, "bouncedAt": n.bounced_at} for n in rows[:lim]]
    return json_response({"data": data, "page": page_info(lim, off, len(rows)), "maxAttempts": MAX_ATTEMPTS})


@router.post("/admin/notifications/{notification_id}/retry", tags=["Admin Notifications"], summary="Try a failed notification again", response_model=RetryNotificationOut)
def retry_notification(notification_id: str, ctx: AdminContext = Depends(require_permission("notifications.manage"))):
    n = retry_failed(ctx.uow.session, notification_id)
    AuditService(ctx.uow.session).record(ctx, module="notifications", action="notification.retried", entity_type="notification", entity_id=n.id, entity_ref=n.template)
    ctx.uow.after_commit(dispatch_all)
    return json_response({"id": n.id, "status": n.status})

