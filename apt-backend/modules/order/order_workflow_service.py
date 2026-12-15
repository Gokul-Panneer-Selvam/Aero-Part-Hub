"""Order state machine, timeline and the shared "cancel this order" step.

    placed -> processing -> packed -> shipped -> delivered -> replaced
    placed | processing | packed -> cancelled

There is no On-hold state. Payment state is separate; an order cannot start processing until it is paid
(replacement orders need no payment).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from utils.id_util import new_id
from schemas.commerce_schema import Order
from schemas.order_schema import OrderEvent
from modules.inventory.inventory_service import InventoryReservationService
from modules.order.order_repo import OrderRepo
from modules.order.order_exceptions import InvalidTransition, PaymentRequired

TRANSITIONS: dict[str, tuple[str, ...]] = {
    "placed": ("processing", "cancelled"),
    "processing": ("packed", "cancelled"),
    "packed": ("shipped", "cancelled"),
    "shipped": ("delivered",),
    "delivered": ("replaced",),
    "cancelled": (),
    "replaced": (),
}
SETTLED_PAYMENT = ("paid", "not_required")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Actor:
    type: str  # system | staff | customer
    id: str | None = None
    name: str | None = None

    @classmethod
    def system(cls) -> "Actor":
        return cls("system")


def allowed_transitions(order: Order) -> list[str]:
    allowed = list(TRANSITIONS.get(order.status, ()))
    if order.payment_status not in SETTLED_PAYMENT and "processing" in allowed:
        allowed.remove("processing")
    return allowed


def ensure_allowed(order: Order, to: str) -> None:
    allowed = allowed_transitions(order)
    if to in allowed:
        return
    if order.status == "placed" and to == "processing":
        raise PaymentRequired()
    raise InvalidTransition(f"An order that is {order.status} cannot become {to}.", details=[{"field": "to", "code": "ALLOWED", "message": ",".join(allowed)}])


def add_event(session: Session, order: Order, from_status: str | None, to_status: str, actor: Actor, note: str = "") -> None:
    OrderRepo(session).add(OrderEvent(id=new_id("order_event"), order_id=order.id, from_status=from_status, to_status=to_status, actor_type=actor.type, actor_id=actor.id, actor_name=actor.name, note=note))


def set_status(session: Session, order: Order, to: str, actor: Actor, note: str = "") -> None:
    ensure_allowed(order, to)
    before, order.status, order.version = order.status, to, order.version + 1
    add_event(session, order, before, to, actor, note)


def lock_order(session: Session, order_id: str) -> Order:
    return OrderRepo(session).lock_order(order_id)


def cancel_order_record(session: Session, order: Order, actor: Actor, *, reason: str, payment_status: str | None = None) -> None:
    """Cancel an already-locked order: release stock, give back the coupon use and free the offer. Runs at most once,
    because a cancelled order has no further transitions."""
    set_status(session, order, "cancelled", actor, reason)
    order.cancel_reason, order.cancelled_at = reason, utcnow()
    InventoryReservationService(session).release_order(order.id)
    repo = OrderRepo(session)
    for coupon_id in repo.release_redemptions(order.id, utcnow()):
        coupon = repo.locked_coupon(coupon_id)
        coupon.used_count = max(coupon.used_count - 1, 0)
    if order.offer_id:
        offer = repo.get_offer(order.offer_id)
        if offer and offer.state == "redeemed":
            offer.state = "sent" if offer.expires_at > utcnow() else "expired"
    repo.expire_open_payments(order.id)
    if payment_status:
        order.payment_status = payment_status
    repo.flush()
