"""Replacement-only after-sales (FR-043, FR-048). There is no return, refund or money movement anywhere in this flow.

    requested <-> information_needed
    requested -> approved | stock_waiting | rejected        stock_waiting -> approved | rejected
    approved  -> fulfilled   (when the linked replacement order ships)
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from clients.storage_client import get_storage
from config import AppConfig
from clients.db_client import UnitOfWork
from utils.id_util import new_id
from schemas.commerce_schema import Order, OrderLine
from schemas.order_schema import ReplacementEvidence, ReplacementRequest, Shipment
from modules.inventory.inventory_service import InventoryReservationService
from modules.order.order_notify_service import replacement_email
from modules.order.order_repo import OrderRepo
from modules.order.order_service import OrderWorkflowService, find_order
from modules.order.order_workflow_service import Actor, add_event, lock_order, utcnow
from clients.shipping_client import Parcel
from modules.order.order_exceptions import EvidenceNotUploaded, EvidenceRequired, InvalidTransition, NotDelivered, OrderLineNotFound, OutsideReplacementWindow, PickupExists, QuantityExceeded, ReplacementExists, ReplacementNotFound, TooManyFiles, TooManyUploads, UnsupportedFile
from utils.exceptions import FileTooLarge
from utils.exceptions import AppException

REASONS = ("damaged_on_arrival", "product_fault", "wrong_item", "other_eligible")
EVIDENCE_REQUIRED = {"damaged_on_arrival", "product_fault"}
OPEN = ("requested", "information_needed", "approved", "stock_waiting")
MAX_UNATTACHED_UPLOADS = 20


def sniff_image(data: bytes) -> str | None:
    """Trust the file's own signature, not the Content-Type the client claims."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def deadline_for(order: Order, line: OrderLine) -> datetime | None:
    if order.status != "delivered" or order.delivered_at is None or line.replacement_window_days <= 0:
        return None
    return order.delivered_at + timedelta(days=line.replacement_window_days)


def claimed_units(session: Session, line_id: str) -> int:
    return OrderRepo(session).claimed_units(line_id)


def line_eligibility(session: Session, order: Order, line: OrderLine) -> dict[str, Any]:
    deadline = deadline_for(order, line)
    has_open = OrderRepo(session).has_open_replacement(line.id)
    remaining = max(line.quantity - claimed_units(session, line.id), 0)
    return {"canRequestReplacement": bool(deadline and deadline > utcnow() and not has_open and remaining), "replacementDeadline": deadline, "replaceableQuantity": remaining}


class ReplacementService:
    def __init__(self, uow: UnitOfWork, actor: Actor, request_id: str | None = None) -> None:
        self.uow = uow
        self.s: Session = uow.session
        self.repo = OrderRepo(self.s)
        self.actor = actor
        self.request_id = request_id

    # ── evidence ─────────────────────────────────────────────────────────────
    def upload_evidence(self, customer_id: str, data: bytes) -> ReplacementEvidence:
        cfg = AppConfig.get()
        if len(data) > cfg.evidence_max_bytes:
            raise FileTooLarge(f"Photos can be up to {cfg.evidence_max_bytes // (1024 * 1024)} MB.")
        content_type = sniff_image(data)
        if content_type is None:
            raise UnsupportedFile()
        waiting = self.repo.unattached_evidence_count(customer_id)
        if waiting >= MAX_UNATTACHED_UPLOADS:
            raise TooManyUploads()
        evidence_id = new_id("evidence")
        key = f"evidence/{customer_id}/{evidence_id}.{content_type.split('/')[1]}"
        get_storage().put(key, data, content_type, private=True)  # the database keeps only the key
        row = ReplacementEvidence(id=evidence_id, customer_id=customer_id, content_type=content_type, size_bytes=len(data), storage_key=key)
        self.repo.add_flush(row)
        return row

    def _attach(self, request: ReplacementRequest, ids: list[str]) -> None:
        if not ids:
            return
        ids = list(dict.fromkeys(ids))
        rows = self.repo.unattached_evidence(ids, request.customer_id)
        if len(rows) != len(ids):
            raise EvidenceNotUploaded()
        already = self.repo.attached_evidence_count(request.id)
        if already + len(rows) > AppConfig.get().evidence_max_files:
            raise TooManyFiles(f"Attach up to {AppConfig.get().evidence_max_files} photos.")
        for row in rows:
            row.replacement_id = request.id

    # ── customer ─────────────────────────────────────────────────────────────
    def create(self, customer_id: str, *, order_number: str, order_line_id: str, quantity: int, reason: str, description: str, evidence_ids: list[str]) -> ReplacementRequest:
        order = lock_order(self.s, find_order(self.s, order_number, customer_id).id)  # serialises concurrent requests
        line = self.repo.get_line(order_line_id)
        if line is None or line.order_id != order.id:
            raise OrderLineNotFound()
        if order.status != "delivered" or order.delivered_at is None:
            raise NotDelivered()
        deadline = deadline_for(order, line)
        if deadline is None or deadline <= utcnow():
            raise OutsideReplacementWindow()
        if self.repo.has_open_replacement(line.id):
            raise ReplacementExists()
        remaining = line.quantity - claimed_units(self.s, line.id)
        if quantity > remaining:
            raise QuantityExceeded(f"Only {max(remaining, 0)} unit(s) of this item can still be replaced.")
        if reason in EVIDENCE_REQUIRED and not evidence_ids:
            raise EvidenceRequired(details=[{"field": "evidenceIds", "code": "REQUIRED", "message": "Photo required"}])
        seq = self.repo.next_replacement_number()
        request = ReplacementRequest(
            id=new_id("replacement"), reference=f"RPL-{seq}", order_id=order.id, order_line_id=line.id, customer_id=customer_id, quantity=quantity, reason=reason,
            description=description.strip(), status="requested", history=[{"status": "requested", "at": utcnow().isoformat(), "actor": "customer", "message": ""}],
        )
        self.repo.add_flush(request)
        self._attach(request, evidence_ids)
        self.repo.flush()
        replacement_email(self.uow, request, "We received your replacement request and will review it.")
        return request

    def find(self, reference: str, customer_id: str | None = None, lock: bool = False) -> ReplacementRequest:
        row = self.repo.replacement_by_reference(reference, customer_id, lock=lock)
        if row is None:
            raise ReplacementNotFound()
        return row

    def _lock_for_review(self, reference: str) -> ReplacementRequest:
        """Order row first, then the request: the same lock order as shipping and cancelling."""
        order_id = self.find(reference).order_id
        lock_order(self.s, order_id)
        return self.repo.replacement_by_reference(reference, lock=True, refresh=True)

    def _move(self, request: ReplacementRequest, to: str, allowed: tuple[str, ...], message: str) -> None:
        if request.status not in allowed:
            raise InvalidTransition(f"This request is {request.status.replace('_', ' ')} and cannot become {to.replace('_', ' ')}.")
        request.status = to
        request.history = [*request.history, {"status": to, "at": utcnow().isoformat(), "actor": self.actor.type, "message": message}]

    def provide_information(self, reference: str, customer_id: str, message: str, evidence_ids: list[str]) -> ReplacementRequest:
        self.find(reference, customer_id)
        request = self._lock_for_review(reference)
        self._move(request, "requested", ("information_needed",), message)
        self._attach(request, evidence_ids)
        self.repo.flush()
        return request

    # ── staff review ─────────────────────────────────────────────────────────
    def _reviewed(self, request: ReplacementRequest, internal_note: str) -> None:
        request.reviewed_by = self.actor.id
        if internal_note:
            request.internal_note = internal_note

    def request_information(self, reference: str, message: str, internal_note: str = "") -> ReplacementRequest:
        request = self._lock_for_review(reference)
        self._move(request, "information_needed", ("requested",), message)
        self._reviewed(request, internal_note)
        request.customer_message = message
        replacement_email(self.uow, request, message)
        return request

    def reject(self, reference: str, message: str, internal_note: str = "") -> ReplacementRequest:
        request = self._lock_for_review(reference)
        self._move(request, "rejected", ("requested", "information_needed", "stock_waiting"), message)
        self._reviewed(request, internal_note)
        request.customer_message, request.decided_at = message, utcnow()
        replacement_email(self.uow, request, message)
        return request

    def approve(self, reference: str, message: str = "", internal_note: str = "") -> tuple[ReplacementRequest, bool]:
        """Creates exactly one linked replacement order. Without stock the request waits in `stock_waiting` and can be
        approved again once stock arrives. Repeating an approval returns the existing result."""
        request = self._lock_for_review(reference)
        if request.status in ("approved", "fulfilled"):
            return request, False
        if request.status not in ("requested", "stock_waiting"):
            raise InvalidTransition(f"This request is {request.status.replace('_', ' ')} and cannot be approved.")
        original = self.repo.get_order(request.order_id)
        line = self.repo.get_line(request.order_line_id)
        self._reviewed(request, internal_note)
        try:
            with self.s.begin_nested():
                replacement = self._create_order(original, line, request)
        except AppException as exc:
            if exc.code != "STOCK_UNAVAILABLE":
                raise
            if request.status == "stock_waiting":
                return request, False
            waiting = "Your replacement is approved. We will send it as soon as the item is back in stock."
            self._move(request, "stock_waiting", ("requested",), message or waiting)
            request.customer_message, request.decided_at = message or waiting, utcnow()
            replacement_email(self.uow, request, request.customer_message)
            return request, True
        approved = f"Your replacement is approved. Replacement order {replacement.order_number} is being prepared."
        self._move(request, "approved", ("requested", "stock_waiting"), message or approved)
        request.replacement_order_id, request.customer_message, request.decided_at = replacement.id, message or approved, utcnow()
        self.repo.flush()
        replacement_email(self.uow, request, request.customer_message)
        return request, True

    def _create_order(self, original: Order, line: OrderLine, request: ReplacementRequest) -> Order:
        order_id = new_id("order")
        sequence = self.repo.next_order_number()
        number = f"ZP-{sequence}"
        key = f"repl:{request.id}:{order_id}"
        order = Order(
            id=order_id, order_number=number, customer_id=original.customer_id, kind="replacement", replaces_order_id=original.id, status="processing", payment_status="not_required",
            supply_type=original.supply_type, shipping_address=original.shipping_address, billing_address=original.billing_address, gstin=original.gstin, is_b2b=original.is_b2b,
            subtotal_paise=0, taxable_paise=0, tax_paise=0, total_paise=0, channel="admin", idempotency_key=key, request_hash=key, payment_deadline=utcnow(),
        )
        self.repo.add_flush(order)
        self.repo.add(OrderLine(
            id=new_id("order_line"), order_id=order_id, product_id=line.product_id, sku=line.sku, name=line.name, image_url=line.image_url, spec_snapshot=line.spec_snapshot, hsn=line.hsn,
            gst_rate_percent=line.gst_rate_percent, quantity=request.quantity, unit_paise=0, taxable_paise=0, line_paise=0, weight_grams=line.weight_grams,
            replacement_window_days=line.replacement_window_days,
        ))
        add_event(self.s, order, None, "processing", self.actor, f"Replacement {request.reference} for order {original.order_number}")
        inventory = InventoryReservationService(self.s)
        inventory.reserve(order_id, {line.product_id: request.quantity}, 0)
        inventory.commit_order(order_id)
        return order

    def schedule_reverse_pickup(self, reference: str, *, carrier: str | None, awb: str | None, tracking_url: str | None) -> Shipment:
        """Books the pickup through the courier integration when one is configured; otherwise records a pickup booked by hand."""
        request = self._lock_for_review(reference)
        if request.status not in ("approved", "stock_waiting", "fulfilled"):
            raise InvalidTransition()
        if self.repo.has_active_pickup(request.id):
            raise PickupExists()
        order = self.repo.get_order(request.order_id)
        line = self.repo.get_line(request.order_line_id)
        parcels = [Parcel((line.weight_grams or AppConfig.get().default_weight_grams) * request.quantity)]
        shipment = OrderWorkflowService(self.uow, self.actor, self.request_id).add_reverse_pickup(order, request.id, carrier=carrier, awb=awb, tracking_url=tracking_url, parcels=parcels)
        replacement_email(self.uow, request, f"A pickup has been booked with {shipment.carrier.upper()} (tracking number {shipment.awb}).")
        return shipment
