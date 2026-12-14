"""B2B section for the Owner/Admin (FR-075): business buyers, their orders and the bulk-quote pipeline. Tags come from GST use (FR-028), never from registration."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from modules.analytics.analytics_period_util import bounds, previous_range
from modules.analytics.analytics_repo import AnalyticsRepo
from modules.analytics.analytics_service import delta_percent


def quote_stats(s: Session) -> dict[str, Any]:
    repo = AnalyticsRepo(s)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=AppConfig.get().quote_sla_hours)
    row = repo.quote_status_counts(cutoff)
    avg = repo.average_quote_response_hours()
    return {"new": row.new_, "quoted": row.quoted, "closed": row.closed, "overdue": row.overdue, "slaHours": AppConfig.get().quote_sla_hours, "averageResponseHours": round(float(avg), 1) if avg is not None else None}


def overview(s: Session, a: date, b: date, top: int = 5) -> dict[str, Any]:
    repo = AnalyticsRepo(s)
    pa, pb = previous_range(a, b)
    start, end = bounds(a, b)
    pstart, pend = bounds(pa, pb)
    b2b_rev, b2b_prev = repo.sale_revenue(start, end, b2b_only=True), repo.sale_revenue(pstart, pend, b2b_only=True)
    b2b_orders, b2b_orders_prev = repo.sale_count(start, end, b2b_only=True), repo.sale_count(pstart, pend, b2b_only=True)
    all_rev, all_orders = repo.sale_revenue(start, end), repo.sale_count(start, end)
    top_rows = repo.top_b2b_buyers(start, end, top)
    waiting = repo.quotes_waiting(top)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=AppConfig.get().quote_sla_hours)
    return {
        "period": {"from": a, "to": b}, "previous": {"from": pa, "to": pb},
        "businessBuyers": {"total": repo.b2b_buyer_total(), "buyingInPeriod": repo.b2b_buyers_in_period(start, end), "link": "/admin/customers?type=b2b"},
        "b2bRevenue": {"valuePaise": b2b_rev, "previousPaise": b2b_prev, "changePercent": delta_percent(b2b_rev, b2b_prev), "sharePercent": round(b2b_rev * 100 / all_rev, 1) if all_rev else None, "link": "/admin/orders?b2b=true&paymentStatus=paid"},
        "b2bOrders": {"value": b2b_orders, "previous": b2b_orders_prev, "changePercent": delta_percent(b2b_orders, b2b_orders_prev), "sharePercent": round(b2b_orders * 100 / all_orders, 1) if all_orders else None},
        "quotes": {**quote_stats(s), "requestedInPeriod": repo.quotes_created_between(start, end), "link": "/admin/quotes"},
        "topBuyers": [{"customerId": r.id, "name": r.full_name, "email": r.email, "gstin": r.gstin, "orders": r.orders, "spendPaise": int(r.spend)} for r in top_rows],
        "quotesWaiting": [{"reference": r.reference, "company": r.company, "contactName": r.contact_name, "productName": r.product_name, "quantity": r.quantity, "requestedAt": r.created_at, "overdue": r.created_at < cutoff} for r in waiting],
    }
