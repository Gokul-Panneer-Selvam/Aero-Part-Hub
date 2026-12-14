"""Database access for analytics (ORM aggregates). A sale is a paid, not-cancelled `sale` order, dated by when it was paid."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import Date, cast, distinct, func, select
from sqlalchemy.orm import Session

from schemas.auth_schema import Customer
from schemas.catalogue_schema import Brand, Category, InventoryLevel, Product
from schemas.commerce_schema import Order, OrderLine, QuoteRequest, QuoteResponse
from schemas.order_schema import Invoice, ReplacementRequest


def sold(start: datetime, end: datetime) -> list:
    """Conditions for a sale paid inside [start, end)."""
    return [Order.kind == "sale", Order.payment_status == "paid", Order.status != "cancelled", Order.paid_at >= start, Order.paid_at < end]


def _root_category(path_col):
    """The top-level category id of a category path such as '/drones/fpv' (second '/'-separated part)."""
    return func.split_part(path_col, "/", 2)


class AnalyticsRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    # ── totals ──
    def sale_revenue(self, start: datetime, end: datetime, *, b2b_only: bool = False) -> int:
        stmt = select(func.coalesce(func.sum(Order.total_paise), 0)).where(*sold(start, end))
        if b2b_only:
            stmt = stmt.where(Order.is_b2b)
        return int(self.s.execute(stmt).scalar_one() or 0)

    def sale_count(self, start: datetime, end: datetime, *, b2b_only: bool = False) -> int:
        stmt = select(func.count()).select_from(Order).where(*sold(start, end))
        if b2b_only:
            stmt = stmt.where(Order.is_b2b)
        return int(self.s.execute(stmt).scalar_one() or 0)

    def new_customers(self, start: datetime, end: datetime) -> int:
        return int(self.s.execute(select(func.count()).select_from(Customer).where(Customer.created_at >= start, Customer.created_at < end)).scalar_one() or 0)

    def stock_state_counts(self) -> tuple[int, int]:
        """(low-stock, out-of-stock) among on-sale products; a pre-order product is never "out of stock"."""
        available = func.coalesce(InventoryLevel.on_hand, 0) - func.coalesce(InventoryLevel.reserved, 0)
        threshold = func.coalesce(InventoryLevel.threshold, 0)
        low = func.count().filter(available > 0, available <= threshold)
        out = func.count().filter(available <= 0, Product.pre_order.is_(False))
        row = self.s.execute(select(low, out).select_from(Product).outerjoin(InventoryLevel, InventoryLevel.product_id == Product.id).where(Product.publication == "on_sale")).one()
        return int(row[0]), int(row[1])

    def pending_order_count(self) -> int:
        stmt = select(func.count()).select_from(Order).where(Order.kind == "sale", Order.payment_status == "paid", Order.status.in_(["placed", "processing", "packed"]))
        return int(self.s.execute(stmt).scalar_one())

    # ── series and breakdowns ──
    def series(self, unit: str, start: datetime, end: datetime, *, count_only: bool) -> dict[date, int]:
        """Sales per day/week/month bucket (Indian calendar days: UTC + 5h30)."""
        bucket = cast(func.date_trunc(unit, func.timezone("UTC", Order.paid_at) + timedelta(hours=5, minutes=30)), Date).label("bucket")
        value = func.count() if count_only else func.coalesce(func.sum(Order.total_paise), 0)
        rows = self.s.execute(select(bucket, value.label("v")).where(*sold(start, end)).group_by(bucket).order_by(bucket)).all()
        return {r.bucket: int(r.v) for r in rows}

    def top_products(self, start: datetime, end: datetime, limit: int) -> list[Any]:
        units, revenue = func.sum(OrderLine.quantity).label("units"), func.sum(OrderLine.line_paise).label("revenue")
        stmt = (select(Product.id, Product.name, Product.sku, units, revenue).select_from(OrderLine).join(Order, Order.id == OrderLine.order_id).join(Product, Product.id == OrderLine.product_id)
                .where(*sold(start, end)).group_by(Product.id, Product.name, Product.sku).order_by(units.desc(), Product.name).limit(limit))
        return list(self.s.execute(stmt).all())

    def by_root_category(self, start: datetime, end: datetime, *, metric: str) -> list[Any]:
        """`metric` is 'revenue' (line_paise) or 'units' (quantity), per top-level category, largest first."""
        root = Category.__table__.alias("root")
        leaf = Category.__table__.alias("leaf")
        value = (func.sum(OrderLine.line_paise) if metric == "revenue" else func.sum(OrderLine.quantity)).label(metric)
        stmt = (select(root.c.id, root.c.name, value).select_from(OrderLine).join(Order, Order.id == OrderLine.order_id).join(Product, Product.id == OrderLine.product_id)
                .join(leaf, leaf.c.id == Product.category_id).join(root, root.c.id == _root_category(leaf.c.path)).where(*sold(start, end)).group_by(root.c.id, root.c.name).order_by(value.desc(), root.c.name))
        return list(self.s.execute(stmt).all())

    def units_by_brand(self, start: datetime, end: datetime) -> list[Any]:
        units = func.sum(OrderLine.quantity).label("units")
        stmt = (select(Brand.id, Brand.name, units).select_from(OrderLine).join(Order, Order.id == OrderLine.order_id).join(Product, Product.id == OrderLine.product_id)
                .join(Brand, Brand.id == Product.brand_id).where(*sold(start, end)).group_by(Brand.id, Brand.name).order_by(units.desc(), Brand.name))
        return list(self.s.execute(stmt).all())

    def by_channel(self, start: datetime, end: datetime) -> list[Any]:
        revenue = func.coalesce(func.sum(Order.total_paise), 0).label("revenue")
        stmt = select(Order.channel, func.count().label("orders"), revenue).where(*sold(start, end)).group_by(Order.channel).order_by(revenue.desc(), Order.channel)
        return list(self.s.execute(stmt).all())

    def order_status_counts(self, start: datetime, end: datetime) -> dict[str, int]:
        stmt = select(Order.status, func.count().label("n")).where(Order.kind == "sale", Order.placed_at >= start, Order.placed_at < end).group_by(Order.status)
        return {r.status: int(r.n) for r in self.s.execute(stmt).all()}

    def stock_vs_sold(self, start: datetime, end: datetime, limit: int) -> list[Any]:
        units = func.sum(OrderLine.quantity).label("units")
        available = func.coalesce(InventoryLevel.on_hand - InventoryLevel.reserved, 0).label("available")
        stmt = (select(Product.id, Product.name, units, available).select_from(OrderLine).join(Order, Order.id == OrderLine.order_id).join(Product, Product.id == OrderLine.product_id)
                .outerjoin(InventoryLevel, InventoryLevel.product_id == Product.id).where(*sold(start, end))
                .group_by(Product.id, Product.name, InventoryLevel.on_hand, InventoryLevel.reserved).order_by(units.desc(), Product.name).limit(limit))
        return list(self.s.execute(stmt).all())

    def replacement_rate(self, start: datetime, end: datetime, limit: int) -> list[Any]:
        sold_cte = (select(OrderLine.product_id, func.sum(OrderLine.quantity).label("units")).select_from(OrderLine).join(Order, Order.id == OrderLine.order_id)
                    .where(*sold(start, end)).group_by(OrderLine.product_id).cte("sold"))
        rep_cte = (select(OrderLine.product_id, func.sum(ReplacementRequest.quantity).label("units")).select_from(ReplacementRequest).join(OrderLine, OrderLine.id == ReplacementRequest.order_line_id)
                   .where(ReplacementRequest.status.in_(["approved", "fulfilled"]), ReplacementRequest.created_at >= start, ReplacementRequest.created_at < end).group_by(OrderLine.product_id).cte("rep"))
        sold_n, rep_n = func.coalesce(sold_cte.c.units, 0).label("sold"), func.coalesce(rep_cte.c.units, 0).label("rep")
        stmt = (select(Product.id, Product.name, sold_n, rep_n).select_from(Product).outerjoin(sold_cte, sold_cte.c.product_id == Product.id).outerjoin(rep_cte, rep_cte.c.product_id == Product.id)
                .where((sold_cte.c.units.is_not(None)) | (rep_cte.c.units.is_not(None))).order_by(sold_n.desc(), Product.name).limit(limit))
        return list(self.s.execute(stmt).all())

    # ── B2B section ──
    def b2b_buyer_total(self) -> int:
        return int(self.s.execute(select(func.count()).select_from(Customer).where(Customer.account_type == "b2b")).scalar_one())

    def b2b_buyers_in_period(self, start: datetime, end: datetime) -> int:
        return int(self.s.execute(select(func.count(distinct(Order.customer_id))).where(*sold(start, end), Order.is_b2b)).scalar_one())

    def top_b2b_buyers(self, start: datetime, end: datetime, limit: int) -> list[Any]:
        spend = func.sum(Order.total_paise).label("spend")
        stmt = (select(Customer.id, Customer.full_name, Customer.email, func.count().label("orders"), spend, func.max(Order.gstin).label("gstin")).select_from(Order).join(Customer, Customer.id == Order.customer_id)
                .where(*sold(start, end), Order.is_b2b).group_by(Customer.id, Customer.full_name, Customer.email).order_by(spend.desc(), Customer.id).limit(limit))
        return list(self.s.execute(stmt).all())

    def quote_status_counts(self, overdue_before: datetime) -> Any:
        status = QuoteRequest.status
        stmt = select(
            func.count().filter(status == "new").label("new_"), func.count().filter(status == "quoted").label("quoted"), func.count().filter(status == "closed").label("closed"),
            func.count().filter(status == "new", QuoteRequest.created_at < overdue_before).label("overdue"),
        )
        return self.s.execute(stmt).one()

    def average_quote_response_hours(self) -> float | None:
        stmt = select(func.avg(func.extract("epoch", QuoteResponse.responded_at - QuoteRequest.created_at) / 3600.0)).select_from(QuoteResponse).join(QuoteRequest, QuoteRequest.id == QuoteResponse.quote_id)
        value = self.s.execute(stmt).scalar()
        return float(value) if value is not None else None

    def quotes_created_between(self, start: datetime, end: datetime) -> int:
        return int(self.s.execute(select(func.count()).select_from(QuoteRequest).where(QuoteRequest.created_at >= start, QuoteRequest.created_at < end)).scalar_one())

    def quotes_waiting(self, limit: int) -> list[Any]:
        stmt = select(QuoteRequest.reference, QuoteRequest.company, QuoteRequest.contact_name, QuoteRequest.product_name, QuoteRequest.quantity, QuoteRequest.created_at).where(QuoteRequest.status == "new").order_by(QuoteRequest.created_at, QuoteRequest.id).limit(limit)
        return list(self.s.execute(stmt).all())


    def invoices_between(self, start: datetime, end: datetime, limit: int) -> list[tuple[Invoice, str]]:
        """(invoice, order status) for invoices issued in [start, end), oldest first; fetches `limit` rows."""
        stmt = select(Invoice, Order.status).join(Order, Order.id == Invoice.order_id).where(Invoice.issued_at >= start, Invoice.issued_at < end).order_by(Invoice.issued_at, Invoice.number).limit(limit)
        return [(inv, status) for inv, status in self.s.execute(stmt).all()]
