"""Integrity checks over the generated rows, run inside the seeding transaction (a failure rolls it back) and by `--validate`.
The database already enforces keys, foreign keys, uniqueness and value checks; these cover the rules it cannot express."""
from __future__ import annotations

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from schemas import catalogue_schema as cs, commerce_schema as co, order_schema as os_
from schemas.auth_schema import Notification
from schemas.payment_schema import Payment

from seed.generator.config import like_seed


def checks() -> list[tuple[str, object]]:
    """(rule, query returning the ids that break it)"""
    Order, Line, Level, Ledger = co.Order, co.OrderLine, cs.InventoryLevel, cs.StockLedger
    lines = (
        select(Line.order_id, func.sum(Line.unit_paise * Line.quantity).label("gross"), func.sum(Line.discount_paise).label("discount"), func.sum(Line.line_paise).label("payable"),
               func.sum(Line.cgst_paise).label("cgst"), func.sum(Line.sgst_paise).label("sgst"), func.sum(Line.igst_paise).label("igst"))
        .group_by(Line.order_id).subquery()
    )
    seeded_orders = like_seed(Order.id)
    moved = select(Ledger.product_id, func.sum(Ledger.delta).label("total")).group_by(Ledger.product_id).subquery()
    held = select(co.StockReservation.product_id, func.sum(co.StockReservation.quantity).label("total")).where(co.StockReservation.state.in_(("held", "committed"))).group_by(co.StockReservation.product_id).subquery()
    paid = select(Payment.order_id, func.count().label("n"), func.sum(Payment.amount_paise).label("amount")).where(Payment.status == "paid").group_by(Payment.order_id).subquery()
    ratings = select(cs.Review.product_id, func.count().label("n"), func.round(func.avg(cs.Review.rating), 2).label("avg")).where(cs.Review.status == "published").group_by(cs.Review.product_id).subquery()
    uses = select(co.CouponRedemption.coupon_id, func.count().label("n")).where(co.CouponRedemption.released_at.is_(None)).group_by(co.CouponRedemption.coupon_id).subquery()

    pictured = select(cs.ProductImage.product_id).where(cs.ProductImage.is_primary.is_(True))
    P = cs.Product

    return [
        ("products on sale meet the publishing rules (image, price, HSN, GST, description)", select(P.id).where(like_seed(P.id), P.publication == "on_sale", or_(
            P.id.not_in(pictured), P.selling_paise <= 0, P.hsn.is_(None), P.gst_rate_percent.is_(None), func.btrim(P.description) == ""))),
        ("order totals match their lines", select(Order.id).join(lines, lines.c.order_id == Order.id).where(seeded_orders, or_(
            Order.subtotal_paise != lines.c.gross, Order.discount_paise != lines.c.discount, Order.total_paise != lines.c.payable + Order.shipping_paise,
            Order.total_paise != Order.taxable_paise + Order.cgst_paise + Order.sgst_paise + Order.igst_paise, Order.tax_paise != Order.cgst_paise + Order.sgst_paise + Order.igst_paise))),
        ("every order has lines", select(Order.id).outerjoin(lines, lines.c.order_id == Order.id).where(seeded_orders, lines.c.order_id.is_(None))),
        ("paid sale orders have exactly one successful payment of the order total", select(Order.id).outerjoin(paid, paid.c.order_id == Order.id).where(
            seeded_orders, Order.kind == "sale", Order.payment_status == "paid", or_(paid.c.n.is_(None), paid.c.n != 1, paid.c.amount != Order.total_paise))),
        ("unpaid orders have no successful payment", select(Order.id).join(paid, paid.c.order_id == Order.id).where(seeded_orders, Order.payment_status != "paid")),
        ("order dates are in order", select(Order.id).where(seeded_orders, or_(Order.paid_at < Order.placed_at, Order.delivered_at < Order.paid_at, Order.cancelled_at < Order.placed_at))),
        ("delivery is not before shipment", select(Order.id).join(os_.Shipment, os_.Shipment.order_id == Order.id).where(seeded_orders, or_(os_.Shipment.created_at < Order.placed_at, Order.delivered_at < os_.Shipment.created_at))),
        ("delivered and shipped orders have a shipment", select(Order.id).outerjoin(os_.Shipment, os_.Shipment.order_id == Order.id).where(seeded_orders, Order.status.in_(("shipped", "delivered")), os_.Shipment.id.is_(None))),
        ("invoice total equals order total", select(os_.Invoice.id).join(Order, Order.id == os_.Invoice.order_id).where(like_seed(os_.Invoice.id), os_.Invoice.total_paise != Order.total_paise)),
        ("stock on hand equals the sum of its ledger", select(Level.product_id).outerjoin(moved, moved.c.product_id == Level.product_id).where(like_seed(Level.product_id), Level.on_hand != func.coalesce(moved.c.total, 0))),
        ("stock ledger balances never go negative", select(Ledger.id).where(like_seed(Ledger.id), Ledger.balance_after < 0)),
        ("reserved stock equals open reservations", select(Level.product_id).outerjoin(held, held.c.product_id == Level.product_id).where(like_seed(Level.product_id), Level.reserved != func.coalesce(held.c.total, 0))),
        ("ratings match published reviews", select(cs.Product.id).outerjoin(ratings, ratings.c.product_id == cs.Product.id).where(like_seed(cs.Product.id), or_(
            cs.Product.rating_count != func.coalesce(ratings.c.n, 0), cs.Product.rating_avg != func.coalesce(ratings.c.avg, 0)))),
        ("verified reviews belong to a delivered line of the same customer and product", select(cs.Review.id).outerjoin(Line, Line.id == cs.Review.order_line_id).outerjoin(Order, Order.id == Line.order_id).where(
            like_seed(cs.Review.id), cs.Review.verified_purchase.is_(True), or_(Order.id.is_(None), Order.status != "delivered", Order.customer_id != cs.Review.customer_id,
                                                                                Line.product_id != cs.Review.product_id, cs.Review.created_at < Order.delivered_at))),
        ("coupon use counts match redemptions and limits", select(co.Coupon.id).outerjoin(uses, uses.c.coupon_id == co.Coupon.id).where(like_seed(co.Coupon.id), or_(
            co.Coupon.used_count != func.coalesce(uses.c.n, 0), and_(co.Coupon.usage_limit.is_not(None), co.Coupon.used_count > co.Coupon.usage_limit)))),
        ("no generated e-mail is waiting to be sent", select(Notification.id).where(like_seed(Notification.id), Notification.status != "sent")),
    ]


def validate(session: Session) -> list[dict]:
    """One result per rule: {"rule", "passed", "failures", "examples"}."""
    out = []
    for rule, query in checks():
        bad = session.execute(select(func.count()).select_from(query.subquery())).scalar_one()
        examples = list(session.execute(query.limit(3)).scalars()) if bad else []
        out.append({"rule": rule, "passed": bad == 0, "failures": bad, "examples": examples})
    return out
