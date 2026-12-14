"""Database access for payments (ORM): payment attempts, provider events and the staff listing."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from schemas.auth_schema import Customer
from schemas.commerce_schema import Order
from schemas.payment_schema import Payment, PaymentEvent
from utils.query_util import like


class PaymentRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def flush(self) -> None:
        self.s.flush()

    def get_customer(self, customer_id: str) -> Customer | None:
        return self.s.get(Customer, customer_id)

    def attempts_locked(self, order_id: str) -> list[Payment]:
        """Every attempt of an order, newest first, locked so two sessions cannot start the same attempt."""
        return list(self.s.execute(select(Payment).where(Payment.order_id == order_id).order_by(Payment.attempt.desc()).with_for_update()).scalars())

    def attempts(self, order_id: str) -> list[Payment]:
        return list(self.s.execute(select(Payment).where(Payment.order_id == order_id).order_by(Payment.attempt)).scalars())

    def add_payment(self, payment: Payment) -> None:
        self.s.add(payment)
        self.s.flush()

    def payment_with_order(self, payment_id: str) -> tuple[Payment, Order] | None:
        row = self.s.execute(select(Payment, Order).join(Order, Order.id == Payment.order_id).where(Payment.id == payment_id)).first()
        return (row[0], row[1]) if row else None

    def payment_locked(self, payment_id: str) -> Payment:
        return self.s.execute(select(Payment).where(Payment.id == payment_id).with_for_update().execution_options(populate_existing=True)).scalar_one()

    def by_provider_order(self, provider_order_id: str) -> Payment | None:
        return self.s.execute(select(Payment).where(Payment.provider_order_id == provider_order_id)).scalar_one_or_none()

    def open_attempt_ids(self, statuses: tuple[str, ...], created_before: datetime, limit: int) -> list[str]:
        return list(self.s.execute(select(Payment.id).where(Payment.status.in_(statuses), Payment.created_at < created_before).order_by(Payment.created_at).limit(limit)).scalars())

    def record_event(self, *, event_pk: str, provider: str, event_id: str, event_type: str, payment_id: str | None, payload: dict[str, Any]) -> str | None:
        """Store a provider event once. Returns its id, or None when this provider event id was already stored."""
        stmt = (
            pg_insert(PaymentEvent).values(id=event_pk, provider=provider, event_id=event_id, event_type=event_type, payment_id=payment_id, payload=payload, result="")
            .on_conflict_do_nothing(index_elements=["provider", "event_id"]).returning(PaymentEvent.id)
        )
        return self.s.execute(stmt).scalar_one_or_none()

    def set_event_result(self, event_pk: str, result: str) -> None:
        self.s.execute(update(PaymentEvent).where(PaymentEvent.id == event_pk).values(result=result))

    def staff_page(self, *, statuses: list[str] | None, needs_review: bool | None, q: str | None, limit: int, offset: int) -> list[tuple[Payment, Order, Customer]]:
        stmt = select(Payment, Order, Customer).join(Order, Order.id == Payment.order_id).join(Customer, Customer.id == Order.customer_id)
        if statuses:
            stmt = stmt.where(Payment.status.in_(statuses))
        if needs_review is not None:
            stmt = stmt.where(Payment.review_reason.is_not(None) if needs_review else Payment.review_reason.is_(None))
        if q:
            pattern = like(q)
            stmt = stmt.where(or_(Order.order_number.ilike(pattern), Customer.email.ilike(pattern), Payment.provider_payment_id.ilike(pattern), Payment.provider_order_id.ilike(pattern)))
        rows = self.s.execute(stmt.order_by(Payment.created_at.desc(), Payment.id.desc()).offset(offset).limit(limit + 1)).all()
        return [(p, o, c) for p, o, c in rows]
