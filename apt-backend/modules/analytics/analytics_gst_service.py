"""GST period reports (FR-091) computed only from issued invoices (their immutable snapshots), never from live prices.

Invoices of orders cancelled after invoicing are still included: there is no credit-note process yet, so the accountant needs to see
them (`orderStatus` shows it). Reconciliation proves the report: every invoice's lines add up to the invoice total.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from modules.analytics.analytics_repo import AnalyticsRepo
from modules.analytics.analytics_period_util import MAX_DAYS, bounds, period_for, today_ist
from utils.exceptions import InvalidRange, RangeTooLarge

SHIPPING = "Shipping (no HSN)"
LIMIT = 20000


def resolve_period(kind: str, on: date | None, start: date | None, end: date | None) -> tuple[str, date, date]:
    if kind == "custom":
        if not (start and end):
            raise InvalidRange("A custom period needs from and to.")
        if end < start or (end - start).days >= MAX_DAYS:
            raise InvalidRange(f"Choose a range of at most {MAX_DAYS} days with the end on or after the start.")
        return kind, start, end
    a, b = period_for(kind, on or today_ist())
    return kind, a, b


def _zero() -> dict[str, int]:
    return {"invoiceCount": 0, "taxablePaise": 0, "cgstPaise": 0, "sgstPaise": 0, "igstPaise": 0, "totalPaise": 0}


class GstReportService:
    def __init__(self, session: Session) -> None:
        self.s = session

    def report(self, kind: str, a: date, b: date, customer_type: str = "all", hsn: str | None = None, rate: float | None = None) -> dict[str, Any]:
        start, end = bounds(a, b)
        rows = AnalyticsRepo(self.s).invoices_between(start, end, LIMIT + 1)
        if len(rows) > LIMIT:
            raise RangeTooLarge("Too many invoices in that period. Choose a shorter one.")
        by_invoice, by_hsn, split = [], {}, {"b2b": _zero(), "b2c": _zero()}
        totals, mismatch, unfiltered = _zero(), 0, 0
        for inv, order_status in rows:
            snap = inv.snapshot
            gstin = snap["buyer"].get("gstin")
            line_sum = sum(l["totalPaise"] for l in snap["lines"])
            mismatch += abs(inv.total_paise - line_sum)
            unfiltered += 1
            if customer_type != "all" and (customer_type == "b2b") != bool(gstin):
                continue
            lines = [l for l in snap["lines"] if (hsn is None or (l["hsn"] or SHIPPING) == hsn) and (rate is None or float(l["gstRatePercent"]) == rate)]
            if not lines:
                continue
            row = {
                "invoiceNumber": inv.number, "orderNumber": snap["orderNumber"], "orderStatus": order_status, "date": inv.issued_at.astimezone(bounds(a, b)[0].tzinfo).date(), "customer": snap["buyer"]["name"],
                "gstin": gstin, "placeOfSupply": snap["placeOfSupply"]["state"], "supply": snap["supply"],
                "taxablePaise": sum(l["taxablePaise"] for l in lines), "cgstPaise": sum(l["cgstPaise"] for l in lines), "sgstPaise": sum(l["sgstPaise"] for l in lines),
                "igstPaise": sum(l["igstPaise"] for l in lines), "totalPaise": sum(l["totalPaise"] for l in lines),
            }
            by_invoice.append(row)
            bucket = split["b2b" if gstin else "b2c"]
            for target in (totals, bucket):
                target["invoiceCount"] += 1
                for key in ("taxablePaise", "cgstPaise", "sgstPaise", "igstPaise", "totalPaise"):
                    target[key] += row[key]
            for l in lines:
                g = by_hsn.setdefault((l["hsn"] or SHIPPING, float(l["gstRatePercent"])), {"hsn": l["hsn"] or SHIPPING, "ratePercent": float(l["gstRatePercent"]), "taxablePaise": 0, "cgstPaise": 0, "sgstPaise": 0, "igstPaise": 0, "totalPaise": 0, "quantity": 0})
                for key in ("taxablePaise", "cgstPaise", "sgstPaise", "igstPaise", "totalPaise"):
                    g[key] += l[key]
                g["quantity"] += l["quantity"] if l["hsn"] else 0
        hsn_rows = sorted(by_hsn.values(), key=lambda g: (g["hsn"] == SHIPPING, g["hsn"], g["ratePercent"]))
        tax_total = totals["cgstPaise"] + totals["sgstPaise"] + totals["igstPaise"]
        return {
            "period": {"type": kind, "from": a, "to": b}, "filters": {"customerType": customer_type, "hsn": hsn, "ratePercent": rate},
            "totals": {**totals, "taxPaise": tax_total}, "customerSplit": split, "byInvoice": by_invoice, "byHsn": hsn_rows,
            "reconciliation": {"matchesInvoiceLines": mismatch == 0 and sum(g["totalPaise"] for g in hsn_rows) == totals["totalPaise"] and sum(r["totalPaise"] for r in by_invoice) == totals["totalPaise"],
                               "differencePaise": mismatch, "invoicesChecked": unfiltered},
        }
