"""Database access for orders (ORM): orders and lines, status events, invoices, shipments, notes, replacements and sales statistics."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import Sequence, and_, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from schemas.auth_schema import Customer
from schemas.catalogue_schema import ProductSalesStat
from schemas.commerce_schema import CartOffer, Coupon, CouponRedemption, Order, OrderLine
from schemas.order_schema import Invoice, InvoiceCounter, OrderEvent, OrderNote, ReplacementEvidence, ReplacementRequest, Shipment, ShipmentEvent
from schemas.payment_schema import Payment
from utils.query_util import date_range, like

order_number_seq = Sequence("order_number_seq")
replacement_reference_seq = Sequence("replacement_reference_seq")
OPEN_REPLACEMENT = ("requested", "information_needed", "approved", "stock_waiting")


class OrderRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def flush(self) -> None:
        self.s.flush()

    def add(self, row: object) -> None:
        self.s.add(row)

    def add_flush(self, row: object) -> None:
        self.s.add(row)
        self.s.flush()

    # ── orders and lines ──
    def get_order(self, order_id: str) -> Order | None:
        return self.s.get(Order, order_id)

    def find_by_number(self, order_number: str, customer_id: str | None = None) -> Order | None:
        stmt = select(Order).where(Order.order_number == order_number)
        if customer_id:
            stmt = stmt.where(Order.customer_id == customer_id)
        return self.s.execute(stmt).scalar_one_or_none()

    def lock_order(self, order_id: str) -> Order:
        return self.s.execute(select(Order).where(Order.id == order_id).with_for_update().execution_options(populate_existing=True)).scalar_one()

    def lines(self, order_id: str) -> list[OrderLine]:
        return list(self.s.execute(select(OrderLine).where(OrderLine.order_id == order_id).order_by(OrderLine.id)).scalars())

    def lines_for(self, order_ids: list[str]) -> dict[str, list[OrderLine]]:
        out: dict[str, list[OrderLine]] = {}
        for line in self.s.execute(select(OrderLine).where(OrderLine.order_id.in_(order_ids)).order_by(OrderLine.id)).scalars():
            out.setdefault(line.order_id, []).append(line)
        return out

    def get_line(self, line_id: str) -> OrderLine | None:
        return self.s.get(OrderLine, line_id)

    def line_item_names(self, order_id: str) -> list[tuple[str, int]]:
        return [(n, q) for n, q in self.s.execute(select(OrderLine.name, OrderLine.quantity).where(OrderLine.order_id == order_id).order_by(OrderLine.id)).all()]

    def get_customer(self, customer_id: str) -> Customer | None:
        return self.s.get(Customer, customer_id)

    def next_order_number(self) -> int:
        return self.s.execute(select(order_number_seq.next_value())).scalar_one()

    def customer_orders(self, customer_id: str, *, status: str | None, start: date | None, end: date | None, q: str | None, limit: int, offset: int) -> list[Order]:
        where = [Order.customer_id == customer_id, *date_range(Order.placed_at, start, end)]
        if status:
            where.append(Order.status == status)
        if q:
            pattern = like(q)
            where.append(or_(Order.order_number.ilike(pattern), exists().where(OrderLine.order_id == Order.id, OrderLine.name.ilike(pattern))))
        return list(self.s.execute(select(Order).where(*where).order_by(Order.placed_at.desc(), Order.id.desc()).offset(offset).limit(limit + 1)).scalars())

    def admin_orders(
        self, *, statuses: list[str], shipment_statuses: list[str], payment_status: str | None, b2b: bool | None, kind: str | None, customer_id: str | None, carrier: str | None, channel: str | None,
        start: date | None, end: date | None, q: str | None, limit: int, offset: int,
    ) -> tuple[list[tuple[Order, Customer]], int]:
        """One page of orders with their customers (limit + 1 rows, to detect a next page) and the total match count."""
        where = date_range(Order.placed_at, start, end)
        if statuses:
            where.append(Order.status.in_(statuses))
        if shipment_statuses:
            where.append(exists().where(Shipment.order_id == Order.id, Shipment.kind == "forward", Shipment.status.in_(shipment_statuses)))
        if payment_status:
            where.append(Order.payment_status == payment_status)
        if b2b is not None:
            where.append(Order.is_b2b == b2b)
        if kind:
            where.append(Order.kind == kind)
        if customer_id:
            where.append(Order.customer_id == customer_id)
        if channel:
            where.append(Order.channel == channel)
        if carrier:
            where.append(exists().where(Shipment.order_id == Order.id, Shipment.carrier == carrier.strip().lower()))
        if q:
            pattern = like(q)
            where.append(or_(Order.order_number.ilike(pattern), Customer.full_name.ilike(pattern), Customer.email.ilike(pattern), exists().where(and_(Shipment.order_id == Order.id, Shipment.awb.ilike(pattern)))))
        base = select(Order, Customer).join(Customer, Customer.id == Order.customer_id).where(*where)
        total = self.s.execute(select(func.count()).select_from(base.subquery())).scalar_one()
        rows = self.s.execute(base.order_by(Order.placed_at.desc(), Order.id.desc()).offset(offset).limit(limit + 1)).all()
        return [(o, c) for o, c in rows], total

    # ── status events and notes ──
    def timeline(self, order_id: str) -> list[OrderEvent]:
        return list(self.s.execute(select(OrderEvent).where(OrderEvent.order_id == order_id).order_by(OrderEvent.at, OrderEvent.id)).scalars())

    def notes(self, order_id: str) -> list[OrderNote]:
        return list(self.s.execute(select(OrderNote).where(OrderNote.order_id == order_id).order_by(OrderNote.created_at, OrderNote.id)).scalars())

    # ── payments ──
    def has_pending_payment(self, order_id: str) -> bool:
        return self.s.execute(select(Payment.id).where(Payment.order_id == order_id, Payment.status == "pending")).first() is not None

    def latest_payment(self, order_id: str) -> Payment | None:
        return self.s.execute(select(Payment).where(Payment.order_id == order_id).order_by(Payment.attempt.desc()).limit(1)).scalar_one_or_none()

    def payments(self, order_id: str) -> list[Payment]:
        return list(self.s.execute(select(Payment).where(Payment.order_id == order_id).order_by(Payment.attempt)).scalars())

    def expire_open_payments(self, order_id: str) -> None:
        self.s.execute(update(Payment).where(Payment.order_id == order_id, Payment.status.in_(("created", "pending"))).values(status="expired"))

    # ── cancellation: coupon use and offer ──
    def release_redemptions(self, order_id: str, now: datetime) -> list[str]:
        """Mark the order's coupon redemptions as released and return the coupon ids that got a use back."""
        stmt = update(CouponRedemption).where(CouponRedemption.order_id == order_id, CouponRedemption.released_at.is_(None)).values(released_at=now).returning(CouponRedemption.coupon_id)
        return list(self.s.execute(stmt).scalars())

    def locked_coupon(self, coupon_id: str) -> Coupon:
        return self.s.execute(select(Coupon).where(Coupon.id == coupon_id).with_for_update()).scalar_one()

    def get_offer(self, offer_id: str) -> CartOffer | None:
        return self.s.get(CartOffer, offer_id)

    # ── invoices ──
    def invoice_of(self, order_id: str) -> Invoice | None:
        return self.s.execute(select(Invoice).where(Invoice.order_id == order_id)).scalar_one_or_none()

    def invoice_numbers(self, order_ids: list[str]) -> dict[str, str]:
        return dict(self.s.execute(select(Invoice.order_id, Invoice.number).where(Invoice.order_id.in_(order_ids))).all())

    def next_invoice_sequence(self, financial_year: str) -> int:
        """Consecutive per financial year: the counter row is created or incremented under its own lock."""
        stmt = pg_insert(InvoiceCounter).values(financial_year=financial_year, last_number=1)
        stmt = stmt.on_conflict_do_update(index_elements=[InvoiceCounter.financial_year], set_={"last_number": InvoiceCounter.last_number + 1}).returning(InvoiceCounter.last_number)
        return self.s.execute(stmt).scalar_one()

    # ── shipments ──
    def get_shipment(self, shipment_id: str) -> Shipment | None:
        return self.s.get(Shipment, shipment_id)

    def locked_shipment(self, shipment_id: str) -> Shipment:
        return self.s.execute(select(Shipment).where(Shipment.id == shipment_id).with_for_update()).scalar_one()

    def shipment_order_id(self, shipment_id: str) -> str | None:
        return self.s.execute(select(Shipment.order_id).where(Shipment.id == shipment_id)).scalar_one_or_none()

    def shipments(self, order_id: str, kind: str | None = None) -> list[Shipment]:
        stmt = select(Shipment).where(Shipment.order_id == order_id).order_by(Shipment.created_at, Shipment.id)
        if kind:
            stmt = stmt.where(Shipment.kind == kind)
        return list(self.s.execute(stmt).scalars())

    def forward_shipment(self, order_id: str) -> Shipment | None:
        return self.s.execute(select(Shipment).where(Shipment.order_id == order_id, Shipment.kind == "forward")).scalar_one_or_none()

    def forward_shipments_for(self, order_ids: list[str]) -> list[Shipment]:
        return list(self.s.execute(select(Shipment).where(Shipment.order_id.in_(order_ids), Shipment.kind == "forward")).scalars())

    def awb_in_use(self, carrier: str, awb: str) -> bool:
        return self.s.execute(select(Shipment.id).where(Shipment.carrier == carrier, Shipment.awb == awb)).first() is not None

    def shipment_events(self, shipment_id: str) -> list[ShipmentEvent]:
        return list(self.s.execute(select(ShipmentEvent).where(ShipmentEvent.shipment_id == shipment_id).order_by(ShipmentEvent.occurred_at, ShipmentEvent.recorded_at)).scalars())

    def has_shipment_event(self, shipment_id: str, source_event_id: str) -> bool:
        return self.s.execute(select(ShipmentEvent.id).where(ShipmentEvent.shipment_id == shipment_id, ShipmentEvent.source_event_id == source_event_id)).first() is not None

    def pickup_of(self, replacement_id: str) -> Shipment | None:
        return self.s.execute(select(Shipment).where(Shipment.replacement_id == replacement_id, Shipment.kind == "reverse_pickup").order_by(Shipment.created_at.desc()).limit(1)).scalar_one_or_none()

    def has_active_pickup(self, replacement_id: str) -> bool:
        return self.s.execute(select(Shipment.id).where(Shipment.replacement_id == replacement_id, Shipment.kind == "reverse_pickup", Shipment.status != "rto")).first() is not None

    # ── replacements ──
    def claimed_units(self, line_id: str) -> int:
        return self.s.execute(select(func.coalesce(func.sum(ReplacementRequest.quantity), 0)).where(ReplacementRequest.order_line_id == line_id, ReplacementRequest.status != "rejected")).scalar_one()

    def has_open_replacement(self, line_id: str) -> bool:
        return self.s.execute(select(ReplacementRequest.id).where(ReplacementRequest.order_line_id == line_id, ReplacementRequest.status.in_(OPEN_REPLACEMENT))).first() is not None

    def next_replacement_number(self) -> int:
        return self.s.execute(select(replacement_reference_seq.next_value())).scalar_one()

    def replacement_by_reference(self, reference: str, customer_id: str | None = None, lock: bool = False, refresh: bool = False) -> ReplacementRequest | None:
        stmt = select(ReplacementRequest).where(ReplacementRequest.reference == reference)
        if customer_id:
            stmt = stmt.where(ReplacementRequest.customer_id == customer_id)
        if lock:
            stmt = stmt.with_for_update()
        if refresh:
            stmt = stmt.execution_options(populate_existing=True)
        return self.s.execute(stmt).scalar_one_or_none()

    def replacement_for_order(self, replacement_order_id: str, lock: bool = False) -> ReplacementRequest | None:
        stmt = select(ReplacementRequest).where(ReplacementRequest.replacement_order_id == replacement_order_id)
        return self.s.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()

    def replacements_of_order(self, order_id: str) -> list[ReplacementRequest]:
        return list(self.s.execute(select(ReplacementRequest).where(ReplacementRequest.order_id == order_id).order_by(ReplacementRequest.created_at)).scalars())

    def customer_replacements(self, customer_id: str, limit: int, offset: int) -> list[ReplacementRequest]:
        stmt = select(ReplacementRequest).where(ReplacementRequest.customer_id == customer_id).order_by(ReplacementRequest.created_at.desc(), ReplacementRequest.id.desc()).offset(offset).limit(limit + 1)
        return list(self.s.execute(stmt).scalars())

    def replacement_queue(self, *, status: str | None, q: str | None, start: date | None, end: date | None, limit: int, offset: int) -> list[ReplacementRequest]:
        where = date_range(ReplacementRequest.created_at, start, end)
        if status:
            where.append(ReplacementRequest.status.in_(status.split(",")))
        stmt = select(ReplacementRequest).join(Order, Order.id == ReplacementRequest.order_id).where(*where)
        if q:
            pattern = like(q)
            stmt = stmt.where(ReplacementRequest.reference.ilike(pattern) | Order.order_number.ilike(pattern))
        return list(self.s.execute(stmt.order_by(ReplacementRequest.created_at.desc(), ReplacementRequest.id.desc()).offset(offset).limit(limit + 1)).scalars())

    # ── replacement evidence ──
    def get_evidence(self, evidence_id: str) -> ReplacementEvidence | None:
        return self.s.get(ReplacementEvidence, evidence_id)

    def unattached_evidence_count(self, customer_id: str) -> int:
        return self.s.execute(select(func.count()).select_from(ReplacementEvidence).where(ReplacementEvidence.customer_id == customer_id, ReplacementEvidence.replacement_id.is_(None))).scalar_one()

    def unattached_evidence(self, ids: list[str], customer_id: str) -> list[ReplacementEvidence]:
        stmt = select(ReplacementEvidence).where(ReplacementEvidence.id.in_(ids), ReplacementEvidence.customer_id == customer_id, ReplacementEvidence.replacement_id.is_(None)).with_for_update()
        return list(self.s.execute(stmt).scalars())

    def attached_evidence_count(self, replacement_id: str) -> int:
        return self.s.execute(select(func.count()).select_from(ReplacementEvidence).where(ReplacementEvidence.replacement_id == replacement_id)).scalar_one()

    def evidence_summaries(self, replacement_id: str) -> list[Any]:
        stmt = select(ReplacementEvidence.id, ReplacementEvidence.content_type, ReplacementEvidence.size_bytes).where(ReplacementEvidence.replacement_id == replacement_id).order_by(ReplacementEvidence.created_at)
        return list(self.s.execute(stmt).all())

    # ── statistics ──
    def refresh_sales_stats(self, days: int, now: datetime, since: datetime) -> int:
        """Units sold in the last `days` days (paid, not cancelled sale orders) per product; products with no sales go back to zero."""
        self.s.execute(update(ProductSalesStat).values(units_30d=0, updated_at=now))
        units = func.sum(OrderLine.quantity)
        sold = (
            select(OrderLine.product_id, units, func.now()).join(Order, Order.id == OrderLine.order_id)
            .where(Order.kind == "sale", Order.payment_status == "paid", Order.status != "cancelled", Order.paid_at >= since).group_by(OrderLine.product_id)
        )
        stmt = pg_insert(ProductSalesStat).from_select(["product_id", "units_30d", "updated_at"], sold)
        stmt = stmt.on_conflict_do_update(index_elements=[ProductSalesStat.product_id], set_={"units_30d": stmt.excluded.units_30d, "updated_at": now})
        return self.s.execute(stmt).rowcount
