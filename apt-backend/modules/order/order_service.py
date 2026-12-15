"""Order management domain operations (FR-039, FR-040, FR-042).

`OrderWorkflowService` is the only place that moves an order forward. M06 (payments) calls `confirm_payment`; M07 (courier)
calls `record_shipment_event` with `source="carrier"`; the admin routes call the rest.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from config import AppConfig
from clients.db_client import UnitOfWork
from utils.id_util import new_id
from schemas.commerce_schema import Order, OrderLine
from schemas.order_schema import Shipment, ShipmentEvent
from modules.inventory.inventory_service import InventoryReservationService
from clients.shipping_client import Parcel
from modules.order.order_invoice_service import InvoiceService
from modules.order.order_notify_service import order_email, replacement_email
from modules.order.order_repo import OrderRepo
from modules.order.order_workflow_service import Actor, cancel_order_record, ensure_allowed, lock_order, set_status, utcnow
from modules.order.order_exceptions import AwbInUse, AwbRequired, InvalidEventTime, NoShipment, OrderNotCancellable, OrderNotFound, ShipmentNotFound, UseDedicatedAction
from utils.exceptions import NoteRequired, OrderNotPayable, PaymentInProgress

PROGRESS = {"shipped": 0, "in_transit": 1, "out_for_delivery": 2, "delivered": 3}


def moves_forward(current: str, new: str) -> bool:
    """Shipment status only moves forward. `exception` flags a problem and clears when the parcel moves again; `rto` and
    `delivered` are final, so late or repeated scans are kept in the history but change nothing."""
    if current in ("delivered", "rto"):
        return False
    if new == "rto":
        return True
    if new == "exception":
        return current != "exception"
    if current == "exception":
        return new in PROGRESS and new != "shipped"
    return PROGRESS[new] > PROGRESS[current]
CLOCK_SKEW = timedelta(minutes=5)
COURIER_LABELS = {
    "dtdc": "DTDC",
    "delhivery": "Delhivery",
    "blue dart": "Blue Dart",
    "st courier": "ST Courier",
    "professional couriers": "Professional Couriers",
    "india post": "India Post",
    "courier": "Courier",
}


def format_courier_name(raw: str) -> str:
    cleaned = " ".join(raw.strip().split())
    return COURIER_LABELS.get(cleaned.lower(), cleaned)


def find_order(session: Session, order_number: str, customer_id: str | None = None) -> Order:
    """`customer_id` scopes the lookup: another customer's order is simply "not found"."""
    order = OrderRepo(session).find_by_number(order_number, customer_id)
    if order is None:
        raise OrderNotFound()
    return order


def order_lines(session: Session, order_id: str) -> list[OrderLine]:
    return OrderRepo(session).lines(order_id)


class OrderWorkflowService:
    def __init__(self, uow: UnitOfWork, actor: Actor | None = None, request_id: str | None = None) -> None:
        self.uow = uow
        self.s: Session = uow.session
        self.repo = OrderRepo(self.s)
        self.actor = actor or Actor.system()
        self.request_id = request_id
        self.inventory = InventoryReservationService(self.s)
        self.invoices = InvoiceService(self.s)

    def _locked(self, order_number: str, customer_id: str | None = None) -> Order:
        return lock_order(self.s, find_order(self.s, order_number, customer_id).id)

    # ── payment hook (M06) ───────────────────────────────────────────────────
    def confirm_payment(self, order_number: str, note: str = "") -> Order:
        """Call ONLY after server-side verification of the payment. Safe to repeat."""
        order = self._locked(order_number)
        if order.payment_status == "paid":
            return order
        if order.status != "placed" or order.payment_status != "pending":
            raise OrderNotPayable(f"This order is {order.status} and its payment is {order.payment_status}.")
        order.payment_status, order.paid_at, order.version = "paid", utcnow(), order.version + 1
        self.inventory.commit_order(order.id)
        self.repo.flush()
        order_email(self.uow, "order_confirmed", order, note=note)
        return order

    # ── staff transitions ────────────────────────────────────────────────────
    def advance(self, order_number: str, to: str, note: str = "") -> tuple[Order, bool]:
        """processing | packed | delivered | replaced. Returns (order, changed); asking for the current status is a harmless replay."""
        order = self._locked(order_number)
        if order.status == to:
            return order, False
        if to == "delivered":
            ensure_allowed(order, to)
            if not note.strip():
                raise NoteRequired("Add a note explaining why you are marking this delivered by hand.", details=[{"field": "note", "code": "REQUIRED", "message": "Required"}])
            self.record_shipment_event(self._forward_shipment(order.id).id, "delivered", note=note)
            return order, True
        if to not in ("processing", "packed", "replaced"):
            ensure_allowed(order, to)
            raise UseDedicatedAction()
        ensure_allowed(order, to)
        if to == "packed":
            self._reserve_outstanding(order)
        set_status(self.s, order, to, self.actor, note)
        if order.kind == "sale" and to == AppConfig.get().invoice_issue_at:
            self.invoices.issue(order)
        self.repo.flush()
        return order, True

    def _reserve_outstanding(self, order: Order) -> None:
        """Pre-order lines were not reserved at checkout; the stock has to exist before the order can be packed."""
        have = self.inventory.reserved_products(order.id)
        wants: dict[str, int] = {}
        for line in order_lines(self.s, order.id):
            if line.product_id not in have:
                wants[line.product_id] = wants.get(line.product_id, 0) + line.quantity
        if wants:
            self.inventory.reserve(order.id, wants, 0)
            self.inventory.commit_order(order.id)

    # ── cancellation ─────────────────────────────────────────────────────────
    def cancel_by_customer(self, order_number: str, customer_id: str, reason: str) -> Order:
        order = self._locked(order_number, customer_id)
        if order.status == "cancelled":
            return order
        if order.status != "placed" or order.payment_status != "pending":
            # no refund exists in the current scope, so paid orders are cancelled only by staff, who arrange any reversal
            raise OrderNotCancellable()
        if self.repo.has_pending_payment(order.id):
            raise PaymentInProgress()
        cancel_order_record(self.s, order, self.actor, reason=reason, payment_status="expired")
        order_email(self.uow, "order_cancelled", order, reason=reason)
        return order

    def cancel_by_staff(self, order_number: str, reason: str) -> tuple[Order, bool]:
        order = self._locked(order_number)
        if order.status == "cancelled":
            return order, False
        unpaid = order.payment_status == "pending"
        cancel_order_record(self.s, order, self.actor, reason=reason, payment_status="expired" if unpaid else None)
        if order.kind == "replacement":
            self._reopen_replacement(order)
        order_email(self.uow, "order_cancelled", order, reason=reason)
        return order, True

    def _reopen_replacement(self, order: Order) -> None:
        """The customer is still owed a replacement: put the request back in the review queue."""
        request = self.repo.replacement_for_order(order.id, lock=True)
        if request and request.status == "approved":
            request.status, request.replacement_order_id = "requested", None
            request.history = [*request.history, {"status": "requested", "at": utcnow().isoformat(), "actor": self.actor.type, "message": f"Replacement order {order.order_number} was cancelled."}]

    # ── shipments & tracking ─────────────────────────────────────────────────
    def _parcels(self, order: Order, packages: list[dict] | None) -> list[Parcel]:
        if packages:
            return [Parcel(p["weight_grams"], p.get("length_cm"), p.get("width_cm"), p.get("height_cm")) for p in packages]
        total = sum(l.weight_grams * l.quantity for l in order_lines(self.s, order.id))
        return [Parcel(total or AppConfig.get().default_weight_grams)]

    def _new_shipment(
        self,
        order: Order,
        *,
        carrier: str,
        awb: str,
        tracking_url: str | None,
        kind: str,
        replacement_id: str | None = None,
        parcels: list[Parcel] | None = None,
        dispatch_date: date | None = None,
        expected_delivery_date: date | None = None,
        remarks: str = "",
        notified_at: datetime | None = None,
    ) -> Shipment:
        carrier_name = format_courier_name(carrier)
        carrier, awb = carrier_name.lower(), awb.strip()
        if self.repo.awb_in_use(carrier, awb):
            raise AwbInUse()
        template = AppConfig.get().carrier_tracking_url_template
        if not tracking_url and template:
            tracking_url = template.replace("{awb}", awb)
        shipment = Shipment(
            id=new_id("shipment"), order_id=order.id, kind=kind, replacement_id=replacement_id, carrier=carrier, carrier_name=carrier_name, awb=awb, tracking_url=tracking_url,
            dispatch_date=dispatch_date, expected_delivery_date=expected_delivery_date, remarks=remarks.strip(), last_notified_at=notified_at,
            status="shipped", created_by=self.actor.id,
            packages=[{"weightGrams": p.weight_grams, "lengthCm": p.length_cm, "widthCm": p.width_cm, "heightCm": p.height_cm} for p in parcels or []],
        )
        self.repo.add_flush(shipment)
        self.repo.add(ShipmentEvent(id=new_id("shipment_event"), shipment_id=shipment.id, status="shipped", source="manual", occurred_at=utcnow(), location="", note=remarks.strip()))
        return shipment

    def ship(
        self,
        order_number: str,
        *,
        carrier: str | None = None,
        awb: str | None = None,
        tracking_url: str | None = None,
        note: str = "",
        dispatch_date: date | None = None,
        expected_delivery_date: date | None = None,
        remarks: str = "",
        packages: list[dict] | None = None,
    ) -> tuple[Order, Shipment]:
        """processing | packed -> shipped. Staff enter manual courier booking details; stock is deducted and email is sent."""
        order = self._locked(order_number)
        event_note = (note or remarks).strip()
        if order.status == "processing":
            ensure_allowed(order, "packed")
            self._reserve_outstanding(order)
            set_status(self.s, order, "packed", self.actor, event_note)
            if order.kind == "sale" and AppConfig.get().invoice_issue_at == "packed":
                self.invoices.issue(order)
        ensure_allowed(order, "shipped")
        if not awb:
            raise AwbRequired(details=[{"field": "awb", "code": "REQUIRED", "message": "Required"}])
        parcels = self._parcels(order, packages)
        now = utcnow()
        shipment = self._new_shipment(
            order, carrier=carrier or "courier", awb=awb, tracking_url=tracking_url, kind="forward", parcels=parcels,
            dispatch_date=dispatch_date or now.date(), expected_delivery_date=expected_delivery_date, remarks=remarks, notified_at=now,
        )
        self.inventory.dispatch(order.id, ledger_type="replacement_dispatch" if order.kind == "replacement" else "dispatch", actor_id=self.actor.id, note=order.order_number, request_id=self.request_id)
        set_status(self.s, order, "shipped", self.actor, event_note)
        order_email(self.uow, "order_shipped", order, shipment)
        if order.kind == "replacement":
            request = self.repo.replacement_for_order(order.id, lock=True)
            request.status = "fulfilled"
            request.history = [*request.history, {"status": "fulfilled", "at": utcnow().isoformat(), "actor": self.actor.type, "message": f"Shipped as {order.order_number}."}]
            replacement_email(self.uow, request, f"Your replacement has been shipped as order {order.order_number}.")
        self.repo.flush()
        return order, shipment

    def resend_shipment_notification(self, order_number: str, shipment_id: str) -> tuple[Order, Shipment]:
        """Re-queue the shipment notification email for an existing forward shipment."""
        order = self._locked(order_number)
        shipment = self.repo.get_shipment(shipment_id)
        if shipment is None or shipment.order_id != order.id:
            raise ShipmentNotFound()
        shipment = self.repo.locked_shipment(shipment_id)
        order_email(self.uow, "order_shipped", order, shipment)
        shipment.last_notified_at = utcnow()
        self.repo.flush()
        return order, shipment

    def add_reverse_pickup(self, order: Order, replacement_id: str, *, carrier: str | None, awb: str | None, tracking_url: str | None, parcels: list[Parcel]) -> Shipment:
        if not awb:
            raise AwbRequired(details=[{"field": "awb", "code": "REQUIRED", "message": "Required"}])
        return self._new_shipment(order, carrier=carrier or "courier", awb=awb, tracking_url=tracking_url, kind="reverse_pickup", replacement_id=replacement_id, parcels=parcels)

    def _forward_shipment(self, order_id: str) -> Shipment:
        shipment = self.repo.forward_shipment(order_id)
        if shipment is None:
            raise NoShipment()
        return shipment

    def record_shipment_event(
        self, shipment_id: str, status: str, *, occurred_at: datetime | None = None, location: str = "", note: str = "", source: str = "manual", source_event_id: str | None = None,
    ) -> bool:
        """Append a tracking scan. Duplicates are ignored (returns False) and late or out-of-order scans are kept in the
        history without ever moving the shipment or order backwards."""
        order_id = self.repo.shipment_order_id(shipment_id)
        if order_id is None:
            raise ShipmentNotFound()
        order = lock_order(self.s, order_id)  # same lock order as every other order change
        shipment = self.repo.locked_shipment(shipment_id)
        now = utcnow()
        occurred = occurred_at or now
        if occurred.tzinfo is None or occurred > now + CLOCK_SKEW:
            raise InvalidEventTime()
        if occurred < order.placed_at - CLOCK_SKEW:
            raise InvalidEventTime("The event time cannot be earlier than the order.")
        if source_event_id and self.repo.has_shipment_event(shipment.id, source_event_id):
            return False
        self.repo.add(ShipmentEvent(id=new_id("shipment_event"), shipment_id=shipment.id, status=status, location=location, note=note, source=source, source_event_id=source_event_id, occurred_at=occurred))

        if moves_forward(shipment.status, status):
            previous, shipment.status = shipment.status, status
            if shipment.kind == "forward":
                if status == "in_transit" and previous == "shipped":
                    order_email(self.uow, "order_in_transit", order, shipment)
                elif status == "out_for_delivery":
                    order_email(self.uow, "order_out_for_delivery", order, shipment)
                elif status == "delivered" and order.status == "shipped":
                    order.delivered_at = occurred  # the replacement window is counted from here
                    set_status(self.s, order, "delivered", self.actor, note)
                    order_email(self.uow, "order_delivered", order, shipment)
        self.repo.flush()
        return True


def refresh_sales_stats(session: Session, days: int = 30) -> int:
    """Popular products (FR-003) rank by units sold: paid, not cancelled sale orders in the last `days` days."""
    now = datetime.now(timezone.utc)
    return OrderRepo(session).refresh_sales_stats(days, now, now - timedelta(days=days))
