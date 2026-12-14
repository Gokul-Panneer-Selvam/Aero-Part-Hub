"""Courier tracking into the order record (FR-039, FR-049, FR-051): a poller and a webhook feed the same code path.

Both turn carrier scans (already in our vocabulary, via the adapter) into `OrderWorkflowService.record_shipment_event`, which stores
each scan once, never moves a shipment backwards and marks the order delivered. Scans are untrusted: duplicates, late and
out-of-order events are normal, and an event with an impossible time is skipped rather than failing the batch.
"""
from __future__ import annotations

from modules.shipping.shipping_repo import ShippingRepo

import hmac
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from clients.db_client import UnitOfWork
from schemas.order_schema import Shipment
from modules.order.order_service import OrderWorkflowService
from modules.order.order_workflow_service import Actor
from clients.shipping_client import ShippingCarrier, ShippingCarrierFactory, TrackEvent
from utils.exceptions import Unauthorized
from utils.exceptions import AppException

FINAL = ("delivered", "rto")


def _record(service: OrderWorkflowService, shipment_id: str, event: TrackEvent) -> int:
    # the carrier's own id when it sends one, otherwise (status, timestamp) as the design notes describe
    event_id = event.event_id or f"{event.status}:{event.occurred_at.astimezone(timezone.utc).isoformat()}"
    try:
        with service.s.begin_nested():
            stored = service.record_shipment_event(shipment_id, event.status, occurred_at=event.occurred_at, location=event.location, note=event.note, source="carrier", source_event_id=event_id)
    except AppException:
        return 0  # impossible time or unknown shipment: skip this scan, keep the rest
    return 1 if stored else 0


def sync_shipment(service: OrderWorkflowService, shipment: Shipment, carrier: ShippingCarrier) -> int:
    """Pull one shipment's scans from the courier. Returns how many were new."""
    events = carrier.track(shipment.awb)
    shipment.last_polled_at = datetime.now(timezone.utc)
    return sum(_record(service, shipment.id, e) for e in sorted(events, key=lambda e: e.occurred_at) if e.awb == shipment.awb)


def poll_open_shipments(limit: int | None = None) -> int:
    """Fallback for missed webhooks (run every ~30 minutes): oldest-polled open shipments first. Returns the number of new scans."""
    with UnitOfWork() as uow:
        carrier = ShippingCarrierFactory.create(uow.session)
        if not carrier.supports_booking:
            return 0
        repo = ShippingRepo(uow.session)
        ids = repo.open_shipment_ids(carrier.code, FINAL, limit or AppConfig.get().shipment_poll_limit)
        service, new = OrderWorkflowService(uow, Actor.system()), 0
        for shipment_id in ids:
            shipment = repo.get_shipment(shipment_id)
            try:
                with uow.session.begin_nested():
                    new += sync_shipment(service, shipment, carrier)
            except AppException:
                shipment.last_polled_at = datetime.now(timezone.utc)  # courier unavailable: rotate on, retry next run
        return new


def handle_carrier_webhook(session: Session, uow: UnitOfWork, raw_body: bytes, key: str) -> dict[str, Any]:
    """Authenticated by a shared secret (and the courier's IP allow-list at the proxy, where one is published)."""
    expected = AppConfig.get().carrier_webhook_key
    if not expected or not key or not hmac.compare_digest(expected, key):
        raise Unauthorized("Invalid key.")
    carrier = ShippingCarrierFactory.create(session)
    events = carrier.parse_webhook(raw_body)
    service = OrderWorkflowService(uow, Actor.system())
    recorded = unknown = 0
    for event in sorted(events, key=lambda e: e.occurred_at):
        shipment_id = ShippingRepo(session).shipment_id_by_awb(carrier.code, event.awb)
        if shipment_id is None:
            unknown += 1
            continue
        recorded += _record(service, shipment_id, event)
    return {"received": len(events), "recorded": recorded, "unknown": unknown}
