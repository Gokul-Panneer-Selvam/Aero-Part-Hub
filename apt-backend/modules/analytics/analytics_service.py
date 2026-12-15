"""Dashboard KPIs and Sales Insights (FR-059, FR-065).

Days are Indian days: UTC plus a fixed 5 h 30 min (India has no daylight saving), so no database time-zone data is needed.

A sale counts when its order is a paid, not-cancelled sale order, dated by when it was paid. Replacement orders are never sales; their
units are counted separately for the replacement rate. Money is the order total (items, shipping and GST, after discounts).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from modules.analytics.analytics_period_util import bounds, previous_range
from modules.analytics.analytics_repo import AnalyticsRepo
from modules.analytics.analytics_dto import OverviewOut
from modules.analytics.analytics_dto import SalesInsightsOut

STATUSES = ("placed", "processing", "packed", "shipped", "delivered", "cancelled", "replaced")
BUCKET = {"day": "day", "week": "week", "month": "month"}


def delta_percent(current: int, previous: int) -> float | None:
    return None if previous == 0 else round((current - previous) * 100 / previous, 1)


def _kpi(current: int, previous: int, link: str | None = None, **extra: Any) -> dict[str, Any]:
    return {"value": current, "previous": previous, "deltaPercent": delta_percent(current, previous), **({"link": link} if link else {}), **extra}


class AnalyticsService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = AnalyticsRepo(session)

    def overview(self, a: date, b: date) -> OverviewOut:
        pa, pb = previous_range(a, b)
        r = self.repo
        (s1, e1), (s0, e0) = bounds(a, b), bounds(pa, pb)
        low, out = r.stock_state_counts()
        pending = r.pending_order_count()
        rev, prev_rev = r.sale_revenue(s1, e1), r.sale_revenue(s0, e0)
        return OverviewOut.of({
            "period": {"from": a, "to": b}, "previous": {"from": pa, "to": pb},
            "revenue": {**_kpi(rev, prev_rev, "/admin/orders?paymentStatus=paid"), "valuePaise": rev, "previousPaise": prev_rev},
            "orders": _kpi(r.sale_count(s1, e1), r.sale_count(s0, e0), "/admin/orders?paymentStatus=paid"),
            "newCustomers": _kpi(r.new_customers(s1, e1), r.new_customers(s0, e0), "/admin/customers"),
            "lowStock": {"value": low + out, "lowStockProducts": low, "outOfStockProducts": out, "link": "/admin/inventory?state=low_stock"},
            "pendingOrders": {"value": pending, "link": "/admin/orders?status=placed,processing,packed&paymentStatus=paid"},
        })

    # ── series ───────────────────────────────────────────────────────────────
    def _series(self, count_only: bool, a: date, b: date, granularity: str) -> list[dict[str, Any]]:
        unit = BUCKET[granularity]
        start, end = bounds(a, b)
        found = self.repo.series(unit, start, end, count_only=count_only)
        out, cursor = [], a - timedelta(days=a.weekday()) if unit == "week" else date(a.year, a.month, 1) if unit == "month" else a
        while cursor <= b:
            out.append({"bucket": cursor, "value": found.get(cursor, 0)})
            cursor = cursor + timedelta(days=7) if unit == "week" else (date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)) if unit == "month" else cursor + timedelta(days=1)
        return out

    def revenue_over_time(self, a: date, b: date, granularity: str) -> list[dict[str, Any]]:
        return [{"bucket": r["bucket"], "revenuePaise": r["value"]} for r in self._series(False, a, b, granularity)]

    def orders_over_time(self, a: date, b: date, granularity: str) -> list[dict[str, Any]]:
        return [{"bucket": r["bucket"], "orders": r["value"]} for r in self._series(True, a, b, granularity)]

    # ── breakdowns ───────────────────────────────────────────────────────────
    def top_products(self, a: date, b: date, limit: int = 10) -> list[dict[str, Any]]:
        rows = self.repo.top_products(*bounds(a, b), limit)
        return [{"productId": r.id, "sku": r.sku, "name": r.name, "units": int(r.units), "revenuePaise": int(r.revenue)} for r in rows]

    def revenue_by_category(self, a: date, b: date) -> list[dict[str, Any]]:
        rows = self.repo.by_root_category(*bounds(a, b), metric="revenue")
        total = sum(int(r.revenue) for r in rows) or 1
        return [{"categoryId": r.id, "name": r.name, "revenuePaise": int(r.revenue), "sharePercent": round(int(r.revenue) * 100 / total, 1)} for r in rows]

    def channels(self, a: date, b: date) -> list[dict[str, Any]]:
        """Sales by where the order was placed: web, iOS app, Android app (FR-090: one admin queue, one set of figures)."""
        rows = self.repo.by_channel(*bounds(a, b))
        total = sum(int(r.revenue) for r in rows) or 1
        return [{"channel": r.channel, "orders": r.orders, "revenuePaise": int(r.revenue), "sharePercent": round(int(r.revenue) * 100 / total, 1)} for r in rows]

    def order_status(self, a: date, b: date) -> list[dict[str, Any]]:
        """Sale orders placed in the period by their status today (there is no "returned": after-sales is replacement only)."""
        counts = self.repo.order_status_counts(*bounds(a, b))
        return [{"status": s, "orders": counts.get(s, 0)} for s in STATUSES]

    def units_by_category(self, a: date, b: date) -> list[dict[str, Any]]:
        rows = self.repo.by_root_category(*bounds(a, b), metric="units")
        return [{"categoryId": r.id, "name": r.name, "units": int(r.units)} for r in rows]

    def units_by_brand(self, a: date, b: date) -> list[dict[str, Any]]:
        return [{"brandId": r.id, "name": r.name, "units": int(r.units)} for r in self.repo.units_by_brand(*bounds(a, b))]

    def stock_vs_sold(self, a: date, b: date, limit: int = 10) -> list[dict[str, Any]]:
        rows = self.repo.stock_vs_sold(*bounds(a, b), limit)
        return [{"productId": r.id, "name": r.name, "available": int(r.available), "unitsSold": int(r.units)} for r in rows]

    def replacement_rate(self, a: date, b: date, limit: int = 50) -> list[dict[str, Any]]:
        """replacement units / units sold x 100. A product with no sales is N/A (null), never 0%."""
        rows = self.repo.replacement_rate(*bounds(a, b), limit)
        return [{"productId": r.id, "name": r.name, "replacementUnits": int(r.rep), "unitsSold": int(r.sold), "ratePercent": round(int(r.rep) * 100 / int(r.sold), 1) if int(r.sold) > 0 else None} for r in rows]

    def insights(self, a: date, b: date, granularity: str = "day", limit: int = 10) -> SalesInsightsOut:
        return SalesInsightsOut.of({
            "range": {"from": a, "to": b}, "granularity": granularity,
            "revenueOverTime": self.revenue_over_time(a, b, granularity), "ordersOverTime": self.orders_over_time(a, b, granularity),
            "topProducts": self.top_products(a, b, limit), "revenueByCategory": self.revenue_by_category(a, b), "orderStatus": self.order_status(a, b),
            "stockVsSold": self.stock_vs_sold(a, b, limit), "replacementRate": self.replacement_rate(a, b), "unitsByCategory": self.units_by_category(a, b), "unitsByBrand": self.units_by_brand(a, b),
        })
