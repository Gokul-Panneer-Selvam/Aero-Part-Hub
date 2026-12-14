"""Reporting periods. Every date is an Indian calendar day (Asia/Kolkata) and both ends are inclusive."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from modules.order.order_invoice_service import IST
from modules.analytics.analytics_exceptions import InvalidPeriod
from utils.exceptions import InvalidRange

MAX_DAYS = 400
PRESETS = ("today", "7d", "30d", "month", "quarter", "fy")


def today_ist() -> date:
    return datetime.now(IST).date()


def fy_start(d: date) -> date:
    return date(d.year if d.month >= 4 else d.year - 1, 4, 1)


def quarter_start(d: date) -> date:
    """Financial quarters: Apr-Jun, Jul-Sep, Oct-Dec, Jan-Mar."""
    month = ((d.month - 4) // 3) * 3 + 4 if d.month >= 4 else 1
    return date(d.year, month, 1)


def month_end(d: date) -> date:
    return (date(d.year + (d.month == 12), d.month % 12 + 1, 1)) - timedelta(days=1)


def period_for(kind: str, on: date) -> tuple[date, date]:
    if kind == "month":
        return date(on.year, on.month, 1), month_end(on)
    if kind == "quarter":
        start = quarter_start(on)
        end_month = start.month + 2
        return start, month_end(date(start.year, end_month, 1))
    if kind == "fy":
        start = fy_start(on)
        return start, date(start.year + 1, 3, 31)
    raise InvalidPeriod()


def parse_range(preset: str | None, start: date | None, end: date | None, default: str = "30d") -> tuple[date, date]:
    today = today_ist()
    if start or end:
        if not (start and end):
            raise InvalidRange("Give both from and to.")
        a, b = start, end
    else:
        kind = preset or default
        if kind not in PRESETS:
            raise InvalidPeriod(f"period must be one of {', '.join(PRESETS)}.")
        a, b = {
            "today": (today, today), "7d": (today - timedelta(days=6), today), "30d": (today - timedelta(days=29), today),
            "month": period_for("month", today), "quarter": period_for("quarter", today), "fy": period_for("fy", today),
        }[kind]
        b = min(b, today) if kind in ("month", "quarter", "fy") else b
    if b < a or (b - a).days >= MAX_DAYS:
        raise InvalidRange(f"Choose a range of at most {MAX_DAYS} days with the end on or after the start.")
    return a, b


def previous_range(a: date, b: date) -> tuple[date, date]:
    days = (b - a).days + 1
    return a - timedelta(days=days), a - timedelta(days=1)


def bounds(a: date, b: date) -> tuple[datetime, datetime]:
    return datetime.combine(a, time.min, IST), datetime.combine(b + timedelta(days=1), time.min, IST)
