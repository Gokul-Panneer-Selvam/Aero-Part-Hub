"""CSV and PDF output of the reports (FR-066, FR-091). CSV cells that could run as spreadsheet formulas are neutralised.

The PDF writer is text only (no graphics), so charts are drawn as text bars next to the figures.
"""
from __future__ import annotations

import csv
import io
from typing import Any, Callable

from modules.order.order_pdf_util import render_pdf, wrap

BAR_WIDTH = 40


def safe(value: Any) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def to_csv(columns: list[tuple[str, str]], rows: list[dict[str, Any]]) -> str:
    """columns: (key, header). Money columns are written in paise, as the API returns them."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([h for _, h in columns])
    for row in rows:
        writer.writerow([safe(row.get(k)) for k, _ in columns])
    return out.getvalue()


def money(paise: int | None) -> str:
    return "-" if paise is None else f"{paise / 100:,.2f}"


def bar(value: float, peak: float) -> str:
    return "#" * (0 if peak <= 0 else max(1 if value > 0 else 0, round(value / peak * BAR_WIDTH)))


def section(title: str, rows: list[dict[str, Any]], label: Callable[[dict], str], value: Callable[[dict], float], shown: Callable[[dict], str]) -> list[str]:
    peak = max((value(r) for r in rows), default=0)
    lines = ["", title, "-" * len(title)]
    if not rows:
        return lines + ["(no data)"]
    for r in rows:
        lines.append(f"{label(r)[:34]:<34} {bar(value(r), peak):<{BAR_WIDTH}} {shown(r)}")
    return lines


def insights_pdf(data: dict[str, Any], filters: str) -> bytes:
    r = data["range"]
    out = ["SALES INSIGHTS", f"{r['from']} to {r['to']} (India dates)   {filters}", "Sales = paid, not cancelled sale orders, dated by payment. Amounts in Rs."]
    out += section(f"Revenue over time ({data['granularity']})", data["revenueOverTime"], lambda x: str(x["bucket"]), lambda x: x["revenuePaise"], lambda x: money(x["revenuePaise"]))
    out += section(f"Orders over time ({data['granularity']})", data["ordersOverTime"], lambda x: str(x["bucket"]), lambda x: x["orders"], lambda x: str(x["orders"]))
    out += section("Top products by units", data["topProducts"], lambda x: x["name"], lambda x: x["units"], lambda x: f"{x['units']} units, Rs. {money(x['revenuePaise'])}")
    out += section("Revenue by category", data["revenueByCategory"], lambda x: x["name"], lambda x: x["revenuePaise"], lambda x: f"Rs. {money(x['revenuePaise'])} ({x['sharePercent']}%)")
    out += section("Orders by status (placed in the period)", data["orderStatus"], lambda x: x["status"], lambda x: x["orders"], lambda x: str(x["orders"]))
    out += section("Stock versus units sold", data["stockVsSold"], lambda x: x["name"], lambda x: x["unitsSold"], lambda x: f"sold {x['unitsSold']}, available {x['available']}")
    out += section("Replacement rate", data["replacementRate"], lambda x: x["name"], lambda x: x["ratePercent"] or 0, lambda x: "N/A" if x["ratePercent"] is None else f"{x['ratePercent']}% ({x['replacementUnits']}/{x['unitsSold']})")
    out += section("Units by category", data["unitsByCategory"], lambda x: x["name"], lambda x: x["units"], lambda x: str(x["units"]))
    out += section("Units by brand", data["unitsByBrand"], lambda x: x["name"], lambda x: x["units"], lambda x: str(x["units"]))
    return render_pdf([line for text in out for line in wrap(text) or [""]])


def gst_pdf(report: dict[str, Any]) -> bytes:
    p, t, f = report["period"], report["totals"], report["filters"]
    out = ["GST SUMMARY REPORT", f"Period: {p['type']}  {p['from']} to {p['to']}   Customers: {f['customerType']}   HSN: {f['hsn'] or 'all'}   Rate: {f['ratePercent'] if f['ratePercent'] is not None else 'all'}",
           "From issued invoices only. Amounts in Rs. For the accountant's review: not tax advice.", ""]
    out += [f"Invoices: {t['invoiceCount']}   Taxable: {money(t['taxablePaise'])}   CGST: {money(t['cgstPaise'])}   SGST: {money(t['sgstPaise'])}   IGST: {money(t['igstPaise'])}   Total tax: {money(t['taxPaise'])}   Invoice total: {money(t['totalPaise'])}"]
    for kind in ("b2b", "b2c"):
        s = report["customerSplit"][kind]
        out.append(f"{kind.upper()}: {s['invoiceCount']} invoices, taxable {money(s['taxablePaise'])}, CGST {money(s['cgstPaise'])}, SGST {money(s['sgstPaise'])}, IGST {money(s['igstPaise'])}, total {money(s['totalPaise'])}")
    rec = report["reconciliation"]
    out.append(f"Reconciliation: {'invoice lines match invoice totals' if rec['matchesInvoiceLines'] else 'MISMATCH of Rs. ' + money(rec['differencePaise'])}")
    row = "{:<16} {:<11} {:<9} {:>12} {:>11} {:>11} {:>11} {:>13}"
    head = row.format("Invoice", "Date", "GSTIN?", "Taxable", "CGST", "SGST", "IGST", "Total")
    out += ["", "By invoice", head, "-" * len(head)]
    for r in report["byInvoice"]:
        out.append(row.format(r["invoiceNumber"], str(r["date"]), "B2B" if r["gstin"] else "B2C", money(r["taxablePaise"]), money(r["cgstPaise"]), money(r["sgstPaise"]), money(r["igstPaise"]), money(r["totalPaise"])))
    hrow = "{:<18} {:>6} {:>8} {:>12} {:>11} {:>11} {:>11} {:>13}"
    hhead = hrow.format("HSN", "Rate%", "Qty", "Taxable", "CGST", "SGST", "IGST", "Total")
    out += ["", "By HSN", hhead, "-" * len(hhead)]
    for g in report["byHsn"]:
        out.append(hrow.format(g["hsn"][:18], f"{g['ratePercent']:g}", g["quantity"], money(g["taxablePaise"]), money(g["cgstPaise"]), money(g["sgstPaise"]), money(g["igstPaise"]), money(g["totalPaise"])))
    return render_pdf(out)
