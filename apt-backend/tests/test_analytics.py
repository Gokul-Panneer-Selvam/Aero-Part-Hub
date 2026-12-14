"""M09 — KPIs, Sales Insights, GST period reports and exports (FR-059, FR-065, FR-066, FR-091)."""
import csv
import io
from datetime import date, datetime, timedelta, timezone

import pytest
from conftest import staff_login
from helpers import API, MAHARASHTRA, download, make_product, uid
from sqlalchemy import text
from test_orders import customer, delivered_order, move, new_order, pay
from test_replacements import review

GSTIN = "27AAPFU0939F1ZV"
IST = timezone(timedelta(hours=5, minutes=30))
D = date(2026, 1, 15)  # a quiet day: tests move their own orders onto it, so the figures below are exact


def ist(day: date, hour=12, minute=0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)


def put_on(db, number, day: date, hour=12, minute=0):
    """Move an order's placement, payment (and invoice, if any) onto a given Indian day."""
    when = ist(day, hour, minute)
    db.execute(text("UPDATE orders SET placed_at = :w, paid_at = CASE WHEN paid_at IS NULL THEN NULL ELSE :w END WHERE order_number = :n"), {"w": when, "n": number})
    db.execute(text("UPDATE invoices SET issued_at = :w WHERE order_id = (SELECT id FROM orders WHERE order_number = :n)"), {"w": when, "n": number})
    db.commit()


def paid(client, admin, db, day=D, hour=12, minute=0, qty=1, products=None, address=None, gstin=None, invoice=False):
    kw = {}
    if gstin:
        kw["gstin"] = gstin
    email, h, order, prods = new_order(client, admin, qty=qty, products=products, address=address, **kw)
    number = order["orderNumber"]
    pay(number)
    if invoice:
        move(client, admin, number, "processing")
        move(client, admin, number, "packed")
    put_on(db, number, day, hour, minute)
    return {"number": number, "total": order["totalPaise"], "email": email, "products": prods, "order": order}


def get(client, admin, path, **params):
    r = client.get(f"{API}/admin/{path}", params=params, headers=admin)
    assert r.status_code == 200, r.text
    return download(client, r) if "export" in path else r


def day(d):
    return {"from": d.isoformat(), "to": d.isoformat()}


# ───────────────────────── periods ─────────────────────────
def test_period_helpers():
    from utils.exceptions import AppException
    from modules.analytics.analytics_period_util import bounds, fy_start, month_end, parse_range, period_for, previous_range, quarter_start

    assert period_for("month", date(2026, 2, 10)) == (date(2026, 2, 1), date(2026, 2, 28))
    assert period_for("month", date(2024, 2, 10)) == (date(2024, 2, 1), date(2024, 2, 29)) and month_end(date(2026, 12, 5)) == date(2026, 12, 31)
    assert period_for("quarter", date(2026, 1, 15)) == (date(2026, 1, 1), date(2026, 3, 31))  # financial Q4
    assert period_for("quarter", date(2026, 5, 2)) == (date(2026, 4, 1), date(2026, 6, 30)) and period_for("quarter", date(2026, 12, 31)) == (date(2026, 10, 1), date(2026, 12, 31))
    assert period_for("fy", date(2026, 1, 15)) == (date(2025, 4, 1), date(2026, 3, 31)) and period_for("fy", date(2026, 4, 1)) == (date(2026, 4, 1), date(2027, 3, 31))
    assert fy_start(date(2026, 3, 31)) == date(2025, 4, 1) and quarter_start(date(2026, 8, 8)) == date(2026, 7, 1)
    assert previous_range(date(2026, 1, 10), date(2026, 1, 15)) == (date(2026, 1, 4), date(2026, 1, 9)) and previous_range(D, D) == (D - timedelta(days=1), D - timedelta(days=1))
    a, b = bounds(D, D)
    assert (a.isoformat(), b.isoformat()) == ("2026-01-15T00:00:00+05:30", "2026-01-16T00:00:00+05:30")
    assert parse_range("7d", None, None)[1] - parse_range("7d", None, None)[0] == timedelta(days=6) and parse_range(None, None, None, default="today")[0] == parse_range("today", None, None)[1]
    for args in (("bogus", None, None), (None, D, None), (None, D, D - timedelta(days=1)), (None, D - timedelta(days=500), D)):
        with pytest.raises(AppException) as e:
            parse_range(*args)
        assert e.value.status == 422


# ───────────────────────── KPIs (FR-065) ─────────────────────────
def test_overview_counts_only_paid_active_sales_and_compares_with_the_previous_period(client, admin, db):
    a = paid(client, admin, db, D)
    b = paid(client, admin, db, D, hour=22)
    prev = paid(client, admin, db, D - timedelta(days=1))
    cancelled = paid(client, admin, db, D)
    client.post(f"{API}/admin/orders/{cancelled['number']}/cancel", json={"reason": "duplicate order"}, headers=admin)
    _, _, unpaid, _ = new_order(client, admin)
    put_on(db, unpaid["orderNumber"], D)
    for who in (a, b):
        db.execute(text("UPDATE customers SET created_at = :w WHERE email = :e"), {"w": ist(D), "e": who["email"]})
    db.execute(text("UPDATE customers SET created_at = :w WHERE email = :e"), {"w": ist(D - timedelta(days=1)), "e": prev["email"]})
    db.commit()
    o = get(client, admin, "analytics/overview", **day(D)).json()["data"]
    assert o["period"] == {"from": "2026-01-15", "to": "2026-01-15"} and o["previous"] == {"from": "2026-01-14", "to": "2026-01-14"}
    assert o["revenue"]["valuePaise"] == a["total"] + b["total"] and o["revenue"]["previousPaise"] == prev["total"] and o["revenue"]["value"] == o["revenue"]["valuePaise"]
    assert o["revenue"]["deltaPercent"] == round((a["total"] + b["total"] - prev["total"]) * 100 / prev["total"], 1)
    assert (o["orders"]["value"], o["orders"]["previous"], o["orders"]["deltaPercent"]) == (2, 1, 100.0)
    assert (o["newCustomers"]["value"], o["newCustomers"]["previous"]) == (2, 1)
    assert o["lowStock"]["value"] == o["lowStock"]["lowStockProducts"] + o["lowStock"]["outOfStockProducts"] and o["pendingOrders"]["value"] >= 3
    assert o["revenue"]["link"].startswith("/admin/orders") and o["lowStock"]["link"].startswith("/admin/inventory")
    empty = get(client, admin, "analytics/overview", **day(date(2025, 6, 1))).json()["data"]
    assert empty["orders"]["value"] == 0 and empty["orders"]["deltaPercent"] is None  # no previous figure to compare with: not a made-up percentage
    assert get(client, admin, "analytics/overview").json()["data"]["period"]["from"] == get(client, admin, "analytics/overview", period="today").json()["data"]["period"]["from"]


def test_indian_midnight_decides_the_day(client, admin, db):
    day_end = date(2026, 2, 10)
    late = paid(client, admin, db, day_end, hour=23, minute=59)
    early = paid(client, admin, db, day_end + timedelta(days=1), hour=0, minute=0)
    first = get(client, admin, "analytics/overview", **day(day_end)).json()["data"]
    second = get(client, admin, "analytics/overview", **day(day_end + timedelta(days=1))).json()["data"]
    assert first["revenue"]["valuePaise"] == late["total"] and second["revenue"]["valuePaise"] == early["total"]


# ───────────────────────── Sales Insights (FR-059) ─────────────────────────
def build_insight_data(client, admin, db, on=D):
    """Two products in two categories, three sales on D, one replacement, one sale the day before."""
    bat = make_product(client, admin, price=100000, stock=40)
    other_brand = make_product(client, admin, price=200000, stock=40)
    s1 = paid(client, admin, db, on, qty=3, products=[bat])
    s2 = paid(client, admin, db, on, qty=1, products=[other_brand])
    s3 = paid(client, admin, db, on, qty=2, products=[bat])
    return bat, other_brand, s1, s2, s3


def test_sales_insights_figures_reconcile_with_the_orders(client, admin, db):
    X = date(2026, 2, 20)
    bat, other, s1, s2, s3 = build_insight_data(client, admin, db, X)
    client.post(f"{API}/admin/orders/{s3['number']}/cancel", json={"reason": "duplicate order"}, headers=admin)  # cancelled: not a sale
    r = get(client, admin, "analytics/sales-insights", **day(X)).json()["data"]
    assert r["range"] == {"from": "2026-02-20", "to": "2026-02-20"} and r["granularity"] == "day"
    top = {p["productId"]: p for p in r["topProducts"]}
    assert top[bat["id"]]["units"] == 3 and top[other["id"]]["units"] == 1 and [p["units"] for p in r["topProducts"]] == sorted((p["units"] for p in r["topProducts"]), reverse=True)
    assert top[bat["id"]]["revenuePaise"] > 0 and r["topProducts"][0]["productId"] == bat["id"]
    assert sum(c["revenuePaise"] for c in r["revenueByCategory"]) == top[bat["id"]]["revenuePaise"] + top[other["id"]]["revenuePaise"]
    assert r["revenueByCategory"][0]["name"] == "Batteries" and abs(sum(c["sharePercent"] for c in r["revenueByCategory"]) - 100) < 0.2
    assert {c["name"]: c["units"] for c in r["unitsByCategory"]} == {"Batteries": 4} and sum(b["units"] for b in r["unitsByBrand"]) == 4 and len(r["unitsByBrand"]) == 2
    sv = {x["productId"]: x for x in r["stockVsSold"]}
    assert sv[bat["id"]]["unitsSold"] == 3 and sv[bat["id"]]["available"] == 40 - 3  # 3 are reserved by the sale; the cancelled order's 2 were released
    status = {s["status"]: s["orders"] for s in r["orderStatus"]}
    assert [s["status"] for s in r["orderStatus"]] == ["placed", "processing", "packed", "shipped", "delivered", "cancelled"] and status["placed"] == 2 and status["cancelled"] == 1 and "returned" not in status
    assert r["revenueOverTime"] == [{"bucket": "2026-02-20", "revenuePaise": s1["total"] + s2["total"]}] and r["ordersOverTime"] == [{"bucket": "2026-02-20", "orders": 2}]


def test_time_series_are_filled_and_bucketed(client, admin, db):
    a = paid(client, admin, db, date(2025, 10, 7))  # a Tuesday
    b = paid(client, admin, db, date(2025, 10, 9))
    r = get(client, admin, "analytics/sales-insights", **{"from": "2025-10-06", "to": "2025-10-12"}).json()["data"]
    assert [x["bucket"] for x in r["revenueOverTime"]] == [f"2025-10-{i:02d}" for i in range(6, 13)]
    assert [x["orders"] for x in r["ordersOverTime"]] == [0, 1, 0, 1, 0, 0, 0]
    week = get(client, admin, "analytics/sales-insights", granularity="week", **{"from": "2025-10-06", "to": "2025-10-19"}).json()["data"]
    assert week["revenueOverTime"] == [{"bucket": "2025-10-06", "revenuePaise": a["total"] + b["total"]}, {"bucket": "2025-10-13", "revenuePaise": 0}]
    month = get(client, admin, "analytics/sales-insights", granularity="month", **{"from": "2025-09-10", "to": "2025-10-20"}).json()["data"]
    assert [(x["bucket"], x["orders"]) for x in month["ordersOverTime"]] == [("2025-09-01", 0), ("2025-10-01", 2)]
    assert client.get(f"{API}/admin/analytics/sales-insights", params={"granularity": "hour", **day(D)}, headers=admin).status_code == 422
    assert client.get(f"{API}/admin/analytics/sales-insights", params={"from": "2026-01-02", "to": "2026-01-01"}, headers=admin).status_code == 422
    assert client.get(f"{API}/admin/analytics/sales-insights", params={"from": "2026-01-02"}, headers=admin).status_code == 422
    assert client.get(f"{API}/admin/analytics/sales-insights", params={"period": "decade"}, headers=admin).status_code == 422
    assert client.get(f"{API}/admin/analytics/sales-insights", params={"limit": 0, **day(D)}, headers=admin).status_code == 422


def test_replacement_rate_is_units_over_sales_and_not_applicable_without_sales(client, admin, db):
    sold_day = date(2026, 4, 7)
    email, h, number, (p,) = delivered_order(client, admin, qty=2)
    put_on(db, number, sold_day)
    from test_replacements import ask

    r = ask(client, h, number, quantity=1)
    assert r.status_code == 201, r.text
    ref = r.json()["data"]["reference"]
    assert review(client, admin, ref, "approve").json()["data"]["status"] == "approved"
    db.execute(text("UPDATE replacement_requests SET created_at = :w WHERE reference = :r"), {"w": ist(sold_day), "r": ref})
    db.commit()
    rows = {x["productId"]: x for x in get(client, admin, "analytics/sales-insights", **day(sold_day)).json()["data"]["replacementRate"]}
    assert (rows[p["id"]]["unitsSold"], rows[p["id"]]["replacementUnits"], rows[p["id"]]["ratePercent"]) == (2, 1, 50.0)
    # the replacement order itself is never counted as a sale
    top = {x["productId"]: x["units"] for x in get(client, admin, "analytics/sales-insights", **day(sold_day)).json()["data"]["topProducts"]}
    assert top[p["id"]] == 2
    # a window with the replacement but no sales of that product is N/A, never 0%
    db.execute(text("UPDATE orders SET paid_at = :w WHERE order_number = :n"), {"w": ist(sold_day - timedelta(days=30)), "n": number})
    db.commit()
    rows = {x["productId"]: x for x in get(client, admin, "analytics/sales-insights", **day(sold_day)).json()["data"]["replacementRate"]}
    assert rows[p["id"]]["unitsSold"] == 0 and rows[p["id"]]["replacementUnits"] == 1 and rows[p["id"]]["ratePercent"] is None
    sold_only = paid(client, admin, db, sold_day, qty=1)
    rows = {x["productId"]: x for x in get(client, admin, "analytics/sales-insights", **day(sold_day)).json()["data"]["replacementRate"]}
    assert rows[sold_only["products"][0]["id"]]["ratePercent"] == 0.0  # sold and never replaced: 0%


# ───────────────────────── exports (FR-066) ─────────────────────────
def test_csv_and_pdf_exports_match_the_screen_and_are_audited(client, admin, db):
    Y = date(2026, 5, 20)
    build_insight_data(client, admin, db, Y)
    D = Y  # this test reads its own day
    data = get(client, admin, "analytics/sales-insights", **day(D)).json()["data"]
    for chart, key in (("top_products", "topProducts"), ("revenue_by_category", "revenueByCategory"), ("units_by_brand", "unitsByBrand"), ("order_status", "orderStatus"), ("revenue_over_time", "revenueOverTime"),
                       ("orders_over_time", "ordersOverTime"), ("stock_vs_sold", "stockVsSold"), ("units_by_category", "unitsByCategory"), ("replacement_rate", "replacementRate")):
        r = get(client, admin, "analytics/sales-insights/export", chart=chart, **day(D))
        assert r.headers["content-type"].startswith("text/csv") and "attachment" in r.headers["content-disposition"] and chart in r.headers["content-disposition"]
        rows = list(csv.reader(io.StringIO(r.text)))
        assert len(rows) - 1 == len(data[key]), chart
    top = list(csv.DictReader(io.StringIO(get(client, admin, "analytics/sales-insights/export", chart="top_products", **day(D)).text)))
    assert [int(x["Units sold"]) for x in top] == [x["units"] for x in data["topProducts"]] and top[0]["Product"] == data["topProducts"][0]["name"]
    pdf = get(client, admin, "analytics/sales-insights/export", format="pdf", **day(D))
    assert pdf.content.startswith(b"%PDF-1.4") and b"SALES INSIGHTS" in pdf.content and b"Top products by units" in pdf.content and b"Revenue by category" in pdf.content and b"####" in pdf.content
    filtered = get(client, admin, "analytics/sales-insights/export", chart="top_products", limit=1, **day(D))
    assert len(list(csv.reader(io.StringIO(filtered.text)))) == 2  # the same filters apply to the file
    for bad in ({"chart": "all"}, {"chart": "nope"}):
        assert client.get(f"{API}/admin/analytics/sales-insights/export", params={**bad, **day(D)}, headers=admin).status_code == 422
    assert client.get(f"{API}/admin/analytics/sales-insights/export", params={"chart": "top_products", "from": "2026-01-02", "to": "2026-01-01"}, headers=admin).status_code == 422
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'report.exported' AND entity_ref LIKE 'sales_insights.%'")).scalar_one() >= 12


def test_csv_cells_cannot_run_as_formulas():
    from modules.analytics.analytics_export_service import safe, to_csv

    assert safe("=1+1") == "'=1+1" and safe("+x") == "'+x" and safe("@cmd") == "'@cmd" and safe("-5") == "'-5" and safe("plain") == "plain" and safe(None) == ""
    assert "'=HYPERLINK" in to_csv([("n", "Name")], [{"n": "=HYPERLINK(\"x\")"}])


def test_replacement_rate_csv_says_na(client, admin, db):
    email, h, number, (p,) = delivered_order(client, admin)
    from test_replacements import ask

    put_on(db, number, date(2026, 5, 5))
    ref = ask(client, h, number).json()["data"]["reference"]
    review(client, admin, ref, "approve")
    db.execute(text("UPDATE replacement_requests SET created_at = :w WHERE reference = :r"), {"w": ist(date(2026, 5, 6)), "r": ref})
    db.execute(text("UPDATE orders SET paid_at = :w WHERE order_number = :n"), {"w": ist(date(2026, 4, 1)), "n": number})
    db.commit()
    csv_text = get(client, admin, "analytics/sales-insights/export", chart="replacement_rate", **day(date(2026, 5, 6))).text
    assert "N/A" in csv_text
    pdf = get(client, admin, "analytics/sales-insights/export", format="pdf", **day(date(2026, 5, 6)))
    assert b"N/A" in pdf.content


# ───────────────────────── GST reports (FR-091) ─────────────────────────
def gst_data(client, admin, db, day_):
    """Intra-state B2C (18% HSN 8507), inter-state B2B with GSTIN (12% HSN 8806), one cancelled after invoicing."""
    batt = make_product(client, admin, price=118000, gst=18, hsn="8507")
    drone = make_product(client, admin, price=224000, gst=12, hsn="8806")
    b2c = paid(client, admin, db, day_, products=[batt], invoice=True)
    b2b = paid(client, admin, db, day_, products=[drone], qty=2, address=MAHARASHTRA, gstin=GSTIN, invoice=True)
    both = paid(client, admin, db, day_, products=[batt, drone], invoice=True)
    return batt, drone, b2c, b2b, both


def report(client, admin, **params):
    return get(client, admin, "gst-reports", periodType="custom", **params).json()["data"]


def test_gst_report_reconciles_with_issued_invoices(client, admin, db):
    G = date(2026, 9, 1)
    batt, drone, b2c, b2b, both = gst_data(client, admin, db, G)
    cancelled = paid(client, admin, db, G, products=[batt], invoice=True)
    client.post(f"{API}/admin/orders/{cancelled['number']}/cancel", json={"reason": "customer asked"}, headers=admin)
    r = report(client, admin, **day(G))
    assert r["period"] == {"type": "custom", "from": "2026-09-01", "to": "2026-09-01"} and r["filters"] == {"customerType": "all", "hsn": None, "ratePercent": None}
    t = r["totals"]
    assert t["invoiceCount"] == 4 and t["taxablePaise"] + t["taxPaise"] == t["totalPaise"] and t["taxPaise"] == t["cgstPaise"] + t["sgstPaise"] + t["igstPaise"]
    assert t["totalPaise"] == b2c["total"] + b2b["total"] + both["total"] + cancelled["total"]
    assert r["reconciliation"] == {"matchesInvoiceLines": True, "differencePaise": 0, "invoicesChecked": 4}
    by = {i["orderNumber"]: i for i in r["byInvoice"]}
    assert by[b2c["number"]]["supply"] == "intra_state" and abs(by[b2c["number"]]["cgstPaise"] - by[b2c["number"]]["sgstPaise"]) <= 1 and by[b2c["number"]]["cgstPaise"] > 0 and by[b2c["number"]]["igstPaise"] == 0
    assert by[b2b["number"]]["supply"] == "inter_state" and by[b2b["number"]]["igstPaise"] > 0 and by[b2b["number"]]["cgstPaise"] == 0 and by[b2b["number"]]["gstin"] == GSTIN
    assert by[cancelled["number"]]["orderStatus"] == "cancelled" and by[b2c["number"]]["invoiceNumber"].startswith("ZP/") and by[b2c["number"]]["date"] == "2026-09-01"
    split = r["customerSplit"]
    assert split["b2b"]["invoiceCount"] == 1 and split["b2b"]["totalPaise"] == b2b["total"] and split["b2c"]["invoiceCount"] == 3 and split["b2b"]["totalPaise"] + split["b2c"]["totalPaise"] == t["totalPaise"]
    hsn = {(g["hsn"], g["ratePercent"]): g for g in r["byHsn"]}
    assert ("8507", 18.0) in hsn and ("8806", 12.0) in hsn and ("Shipping (no HSN)", 18.0) in hsn and hsn[("8507", 18.0)]["quantity"] == 3 and hsn[("8806", 12.0)]["quantity"] == 3
    assert sum(g["taxablePaise"] for g in r["byHsn"]) == t["taxablePaise"] and sum(g["totalPaise"] for g in r["byHsn"]) == t["totalPaise"]
    # tax on the 18% goods: taxable x 18%
    g = hsn[("8507", 18.0)]
    assert abs((g["cgstPaise"] + g["sgstPaise"] + g["igstPaise"]) - g["taxablePaise"] * 18 / 100) <= 3


def test_gst_filters_apply_to_lines_and_totals(client, admin, db):
    batt, drone, b2c, b2b, both = gst_data(client, admin, db, date(2026, 9, 9))
    b2b_only = report(client, admin, customerType="b2b", **day(date(2026, 9, 9)))
    assert [i["orderNumber"] for i in b2b_only["byInvoice"]] == [b2b["number"]] and b2b_only["totals"]["invoiceCount"] == 1 and b2b_only["customerSplit"]["b2c"]["invoiceCount"] == 0
    only12 = report(client, admin, ratePercent=12, **day(date(2026, 9, 9)))
    assert {i["orderNumber"] for i in only12["byInvoice"]} == {b2b["number"], both["number"]} and {(g["hsn"], g["ratePercent"]) for g in only12["byHsn"]} == {("8806", 12.0)}
    assert only12["totals"]["taxablePaise"] == only12["byHsn"][0]["taxablePaise"] and only12["reconciliation"]["matchesInvoiceLines"] is True
    one = report(client, admin, hsn="8507", customerType="b2c", **day(date(2026, 9, 9)))
    assert {i["orderNumber"] for i in one["byInvoice"]} == {b2c["number"], both["number"]}
    shipping = report(client, admin, hsn="Shipping (no HSN)", **day(date(2026, 9, 9)))
    assert shipping["byHsn"][0]["hsn"] == "Shipping (no HSN)"
    assert report(client, admin, hsn="0000", **day(date(2026, 9, 9)))["totals"]["invoiceCount"] == 0


def test_gst_periods_follow_the_indian_financial_year(client, admin, db):
    gst_data(client, admin, db, date(2026, 1, 20))
    for kind, a, b in (("month", "2026-01-01", "2026-01-31"), ("quarter", "2026-01-01", "2026-03-31"), ("fy", "2025-04-01", "2026-03-31")):
        r = get(client, admin, "gst-reports", periodType=kind, on="2026-01-20").json()["data"]
        assert (r["period"]["type"], r["period"]["from"], r["period"]["to"]) == (kind, a, b) and r["totals"]["invoiceCount"] >= 3
    assert get(client, admin, "gst-reports", periodType="month", on="2026-02-20").json()["data"]["totals"]["invoiceCount"] == 0
    assert get(client, admin, "gst-reports").json()["data"]["period"]["type"] == "month"
    for bad in ({"periodType": "custom"}, {"periodType": "custom", "from": "2026-02-01", "to": "2026-01-01"}, {"periodType": "custom", "from": "2024-01-01", "to": "2026-01-01"}, {"periodType": "decade"},
                {"customerType": "x"}, {"ratePercent": 200}):
        assert client.get(f"{API}/admin/gst-reports", params=bad, headers=admin).status_code == 422


def test_gst_ignores_replacement_orders_and_unpaid_orders(client, admin, db):
    email, h, number, (p,) = delivered_order(client, admin)
    put_on(db, number, date(2026, 6, 10))
    from test_replacements import ask

    ref = ask(client, h, number).json()["data"]["reference"]
    review(client, admin, ref, "approve")
    _, _, unpaid, _ = new_order(client, admin)
    put_on(db, unpaid["orderNumber"], date(2026, 6, 10))
    r = report(client, admin, **day(date(2026, 6, 10)))
    assert [i["orderNumber"] for i in r["byInvoice"]] == [number]  # one invoice: the sale. The free replacement and the unpaid order have none


def test_gst_exports(client, admin, db):
    batt, drone, b2c, b2b, both = gst_data(client, admin, db, date(2026, 7, 8))
    q = {"periodType": "custom", **day(date(2026, 7, 8))}
    inv = get(client, admin, "gst-reports/export", **q)
    rows = list(csv.DictReader(io.StringIO(inv.text)))
    assert inv.headers["content-type"].startswith("text/csv") and len(rows) == 3 and {r["Order"] for r in rows} == {b2c["number"], b2b["number"], both["number"]}
    live = report(client, admin, **day(date(2026, 7, 8)))
    assert sum(int(r["Total (paise)"]) for r in rows) == live["totals"]["totalPaise"] and sum(int(r["IGST (paise)"]) for r in rows) == live["totals"]["igstPaise"]
    hsn = list(csv.DictReader(io.StringIO(get(client, admin, "gst-reports/export", view="hsn", **q).text)))
    assert sum(int(r["Taxable (paise)"]) for r in hsn) == live["totals"]["taxablePaise"] and {r["HSN"] for r in hsn} == {"8507", "8806", "Shipping (no HSN)"}
    only_b2b = list(csv.DictReader(io.StringIO(get(client, admin, "gst-reports/export", customerType="b2b", **q).text)))
    assert [r["Order"] for r in only_b2b] == [b2b["number"]]  # the filters carry into the file
    pdf = get(client, admin, "gst-reports/export", format="pdf", **q)
    assert pdf.content.startswith(b"%PDF") and b"GST SUMMARY REPORT" in pdf.content and b"By HSN" in pdf.content and b"8507" in pdf.content and b"B2B" in pdf.content and b"match" in pdf.content
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'report.exported' AND entity_ref LIKE 'gst.%'")).scalar_one() >= 4


def test_an_invoice_outside_the_period_is_left_out(client, admin, db):
    batt, drone, b2c, b2b, both = gst_data(client, admin, db, date(2026, 8, 12))
    put_on(db, b2c["number"], date(2026, 8, 13))
    r = report(client, admin, **day(date(2026, 8, 12)))
    assert b2c["number"] not in {i["orderNumber"] for i in r["byInvoice"]} and r["totals"]["invoiceCount"] == 2


# ───────────────────────── permissions ─────────────────────────
def test_reports_are_for_the_owner_only(client, admin):
    _, shopper, _ = customer(client)
    paths = ("analytics/overview", "analytics/sales-insights", "analytics/sales-insights/export?chart=top_products", "gst-reports", "gst-reports/export")
    for path in paths:
        assert client.get(f"{API}/admin/{path}").status_code == 401
        assert client.get(f"{API}/admin/{path}", headers=shopper).status_code == 403
        for who in ("support@aeroparthub.co", "inventory@aeroparthub.co", "orders@aeroparthub.co"):
            assert client.get(f"{API}/admin/{path}", headers=staff_login(client, who)[1]).status_code == 403, (path, who)
        assert client.get(f"{API}/admin/{path}", headers=admin).status_code == 200
