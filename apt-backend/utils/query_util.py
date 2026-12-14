"""Small helpers every repo uses to build queries: LIKE patterns and Indian calendar-day ranges."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def like(term: str) -> str:
    """`%term%` with the LIKE wildcards in the term escaped (use with `ilike(pattern, escape="\\\\")` or plain `ilike`)."""
    escaped = term.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def date_range(column, start: date | None, end: date | None) -> list:
    """Both days are inclusive and read as Indian calendar days."""
    conditions = []
    if start:
        conditions.append(column >= datetime.combine(start, time.min, IST))
    if end:
        conditions.append(column < datetime.combine(end + timedelta(days=1), time.min, IST))
    return conditions
