"""M11 — B2B: volume price tiers, GSTIN details, the B2B overview and quote service levels (FR-028, FR-034, FR-073..FR-076)."""
from datetime import datetime, timedelta, timezone

import pytest
from conftest import register_customer, staff_login
from helpers import API, add_address, add_to_cart, make_product, place, preview, uid
from sqlalchemy import text
from test_orders import customer, mails, new_order, pay
from test_quotes_abandoned import quote_body

from config import AppConfig

GSTIN = "27AAPFU0939F1ZV"


def tiers(client, admin, pid, *rows, expect=200):
    r = client.put(f"{API}/admin/products/{pid}/price-tiers", json={"tiers": [{"minQuantity": q, "discountPercent": p} for q, p in rows]}, headers=admin)
    assert r.status_code == expect, r.text
    return r.json()["data"] if r.status_code < 400 else r.json()


def tag_business(db, email):
    db.execute(text("UPDATE customers SET account_type = 'b2b' WHERE email = :e"), {"e": email})
    db.commit()


def cart_lines(client, h):
    return {l["product"]["id"]: l for l in client.get(f"{API}/cart", headers=h).json()["data"]["items"]}


# ───────────────────────── price tiers (FR-076) ─────────────────────────
def test_admin_sets_tiers_with_rules_permissions_and_an_audit_trail(client, admin, db):
    p = make_product(client, admin, price=100000)
    out = tiers(client, admin, p["id"], (50, 10), (10, 5))  # given out of order
    assert out["sellingPaise"] == 100000 and out["tiers"] == [{"minQuantity": 10, "discountPercent": 5.0, "unitPaise": 95000}, {"minQuantity": 50, "discountPercent": 10.0, "unitPaise": 90000}]
    assert client.get(f"{API}/admin/products/{p['id']}/price-tiers", headers=admin).json()["data"] == out
    assert tiers(client, admin, p["id"], (10, 5), (10, 7), expect=422)["error"]["code"] == "INVALID_TIERS"  # the same quantity twice
    assert tiers(client, admin, p["id"], (10, 8), (50, 8), expect=422)["error"]["code"] == "INVALID_TIERS"  # a bigger order must get a bigger discount
    for bad in ({"minQuantity": 1, "discountPercent": 5}, {"minQuantity": 10, "discountPercent": 0}, {"minQuantity": 10, "discountPercent": 91}, {"minQuantity": 10}):
        assert client.put(f"{API}/admin/products/{p['id']}/price-tiers", json={"tiers": [bad]}, headers=admin).status_code == 422, bad
    assert client.put(f"{API}/admin/products/{p['id']}/price-tiers", json={"tiers": [{"minQuantity": q + 2, "discountPercent": q + 1} for q in range(11)]}, headers=admin).status_code == 422
    assert client.get(f"{API}/admin/products/{p['id']}/price-tiers", headers=admin).json()["data"] == out  # failed attempts changed nothing
    assert client.get(f"{API}/admin/products/prd_nope/price-tiers", headers=admin).status_code == 404
    inv = staff_login(client, "inventory@aeroparthub.co")[1]
    assert client.get(f"{API}/admin/products/{p['id']}/price-tiers", headers=inv).status_code == 200  # can look
    assert client.put(f"{API}/admin/products/{p['id']}/price-tiers", json={"tiers": []}, headers=inv).status_code == 403  # cannot change prices
    assert client.get(f"{API}/admin/products/{p['id']}/price-tiers").status_code == 401
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'price_tiers.replaced' AND entity_id = :i"), {"i": p["id"]}).scalar_one() == 1
    assert tiers(client, admin, p["id"])["tiers"] == []  # an empty list removes them


def test_tiers_are_shown_to_business_buyers_only(client, admin, db, monkeypatch):
    p = make_product(client, admin, price=100000)
    tiers(client, admin, p["id"], (10, 5))
    url = f"{API}/products/{p['id']}/price-tiers"
    anon = client.get(url).json()["data"]
    assert anon["eligible"] is False and anon["tiers"] == [] and anon["requestQuote"] is True and "Business Buyers" in anon["note"]
    email, h, _ = customer(client)
    assert client.get(url, headers=h).json()["data"]["tiers"] == []  # a normal customer
    tag_business(db, email)
    seen = client.get(url, headers=h).json()["data"]
    assert seen["eligible"] is True and seen["tiers"] == [{"minQuantity": 10, "discountPercent": 5.0, "unitPaise": 95000}]
    assert client.get(f"{API}/products/{p['slug']}/price-tiers", headers=h).status_code == 200  # by slug too
    monkeypatch.setattr(AppConfig.get(), "bulk_pricing_audience", "everyone")
    assert client.get(url).json()["data"]["tiers"][0]["minQuantity"] == 10
    assert client.get(f"{API}/products/prd_nope/price-tiers").status_code == 404
    draft = make_product(client, admin, start=False)
    assert client.get(f"{API}/products/{draft['id']}/price-tiers").status_code == 404


def test_the_cart_applies_the_best_tier_automatically(client, admin, db):
    p = make_product(client, admin, price=100000, stock=100)
    tiers(client, admin, p["id"], (10, 5), (50, 10))
    email, h, _ = customer(client)
    tag_business(db, email)
    for qty, unit, tier in ((9, 100000, None), (10, 95000, 10), (49, 95000, 10), (50, 90000, 50)):
        add_to_cart(client, h, p["id"], 1)
        r = client.patch(f"{API}/cart/items/{list(cart_lines(client, h).values())[0]['id']}", json={"quantity": qty}, headers=h)
        assert r.status_code == 200, r.text
        line = cart_lines(client, h)[p["id"]]
        assert (line["quantity"], line["unitPaise"], line["linePaise"]) == (qty, unit, unit * qty)
        assert (line["bulkTier"] or {}).get("minQuantity") == tier
    assert line["bulkTier"] == {"minQuantity": 50, "discountPercent": 10.0, "unitPaise": 90000, "savedPerUnitPaise": 10000}


def test_a_normal_customer_pays_the_full_price_until_a_gstin_is_given(client, admin):
    p = make_product(client, admin, price=100000, stock=100)
    tiers(client, admin, p["id"], (10, 10))
    email, h, a = customer(client)
    add_to_cart(client, h, p["id"], 10)
    plain = preview(client, h, a).json()["data"]
    assert plain["subtotalPaise"] == 1000000 and plain["lines"][0]["bulkTier"] is None and plain["b2b"] is False
    with_gst = preview(client, h, a, gstin=GSTIN).json()["data"]
    assert with_gst["b2b"] is True and with_gst["subtotalPaise"] == 900000 and with_gst["lines"][0]["unitPaise"] == 90000 and with_gst["lines"][0]["bulkTier"]["minQuantity"] == 10
    r = place(client, h, a, with_gst, gstin=GSTIN)
    assert r.status_code == 201, r.text
    order = r.json()["data"]["order"]
    assert order["totals"]["subtotalPaise"] == 900000 and order["b2b"] is True and order["gstin"] == GSTIN  # the order keeps the tier price


def test_a_deal_that_is_cheaper_than_the_tier_wins_and_prices_never_stack(client, admin, db):
    p = make_product(client, admin, price=100000, stock=100)
    tiers(client, admin, p["id"], (10, 5))
    now = datetime.now(timezone.utc)
    deal = client.post(f"{API}/admin/deals", json={"name": "Big deal", "placement": "other", "productId": p["id"], "discountType": "percentage", "value": 20,
                                                   "startsAt": (now - timedelta(hours=1)).isoformat(), "endsAt": (now + timedelta(days=1)).isoformat()}, headers=admin)
    assert deal.status_code == 201, deal.text
    email, h, _ = customer(client)
    tag_business(db, email)
    add_to_cart(client, h, p["id"], 10)
    line = cart_lines(client, h)[p["id"]]
    assert line["unitPaise"] == 80000 and line["bulkTier"] is None  # 20% deal beats the 5% tier
    tiers(client, admin, p["id"], (10, 30))
    line = cart_lines(client, h)[p["id"]]
    assert line["unitPaise"] == 70000 and line["bulkTier"]["discountPercent"] == 30.0  # a better tier beats the deal, not deal + tier


def test_owner_can_open_volume_pricing_to_everyone(client, admin, monkeypatch):
    p = make_product(client, admin, price=100000, stock=100)
    tiers(client, admin, p["id"], (10, 10))
    email, h, _ = customer(client)
    add_to_cart(client, h, p["id"], 10)
    assert cart_lines(client, h)[p["id"]]["unitPaise"] == 100000
    monkeypatch.setattr(AppConfig.get(), "bulk_pricing_audience", "everyone")
    assert cart_lines(client, h)[p["id"]]["unitPaise"] == 90000
    anon_cart = client.post(f"{API}/cart/items", json={"productId": p["id"], "quantity": 10})
    assert anon_cart.status_code == 200 and anon_cart.json()["data"]["items"][0]["unitPaise"] == 90000


def test_coupons_work_on_top_of_a_tier_price(client, admin, db):
    p = make_product(client, admin, price=100000, stock=100)
    tiers(client, admin, p["id"], (10, 10))
    code = uid("TIER").upper().replace("-", "")
    assert client.post(f"{API}/admin/coupons", json={"code": code, "discountType": "percentage", "value": 10}, headers=admin).status_code == 201
    email, h, a = customer(client)
    tag_business(db, email)
    add_to_cart(client, h, p["id"], 10)
    assert client.post(f"{API}/cart/coupon", json={"code": code}, headers=h).status_code == 200
    pv = preview(client, h, a).json()["data"]
    assert pv["subtotalPaise"] == 900000 and pv["discountPaise"] == 90000  # 10% coupon on the 900000 tier subtotal


# ───────────────────────── GSTIN (FR-074) ─────────────────────────
def test_gstin_details(client, monkeypatch):
    from clients.gstin_client import GstinLookupFactory, MemoryGstinLookup, NoGstinLookup

    r = client.get(f"{API}/gstin/{GSTIN.lower()}").json()["data"]
    assert r == {"gstin": GSTIN, "valid": True, "stateCode": "27", "stateName": "Maharashtra", "pan": "AAPFU0939F", "lookupAvailable": False, "details": None}
    bad = client.get(f"{API}/gstin/27AAPFU0939F1ZX").json()["data"]
    assert bad["valid"] is False and bad["stateCode"] is None and bad["pan"] is None
    assert client.get(f"{API}/gstin/abc").json()["data"]["valid"] is False
    monkeypatch.setattr(AppConfig.get(), "gstin_provider", "memory")
    MemoryGstinLookup.reset()
    MemoryGstinLookup.registry[GSTIN] = {"legalName": "Skybound Robotics LLP", "address": {"line1": "12 MG Road", "city": "Pune", "state": "Maharashtra", "pincode": "411001"}}
    found = client.get(f"{API}/gstin/{GSTIN}").json()["data"]
    assert found["lookupAvailable"] is True and found["details"]["legalName"] == "Skybound Robotics LLP" and found["details"]["address"]["city"] == "Pune"
    MemoryGstinLookup.down = True  # the portal being down must not break anything
    down = client.get(f"{API}/gstin/{GSTIN}").json()["data"]
    assert down["valid"] is True and down["details"] is None and down["lookupError"] == "unavailable"
    MemoryGstinLookup.reset()
    monkeypatch.setattr(AppConfig.get(), "gstin_provider", "carrier-pigeon")
    with pytest.raises(RuntimeError, match="Unknown GSTIN_PROVIDER"):
        GstinLookupFactory.create()
    monkeypatch.setattr(AppConfig.get(), "gstin_provider", "memory")
    monkeypatch.setattr(AppConfig.get(), "app_env", "production")
    with pytest.raises(RuntimeError, match="not allowed in production"):
        GstinLookupFactory.create()
    monkeypatch.setattr(AppConfig.get(), "gstin_provider", "none")
    assert isinstance(GstinLookupFactory.create(), NoGstinLookup)


def test_a_gst_purchase_tags_the_buyer_and_the_invoice_carries_the_gstin(client, admin, db):
    email, h, order, _ = new_order(client, admin, gstin=GSTIN)
    assert order["b2b"] is True
    assert client.get(f"{API}/admin/customers", params={"q": email, "type": "b2b"}, headers=admin).json()["data"][0]["email"] == email
    assert client.get(f"{API}/admin/orders", params={"q": order["orderNumber"], "b2b": "true"}, headers=admin).json()["data"][0]["b2b"] is True
    assert client.get(f"{API}/admin/orders", params={"q": order["orderNumber"], "b2b": "false"}, headers=admin).json()["data"] == []


# ───────────────────────── quote service level (FR-073) ─────────────────────────
def test_quote_form_info_and_acknowledgement_state_the_reply_time(client, admin, monkeypatch):
    info = client.get(f"{API}/quotes/info").json()["data"]
    assert info["slaHours"] == 48 and info["slaText"] == "2 working days" and "within 2 working days" in info["message"] and "within_1_month" in info["timelines"]
    required = {f["name"] for f in info["fields"] if f["required"]}
    assert {"company", "contactName", "phone", "email", "productId", "quantity", "timeline"} <= required and "gstin" not in required
    body = quote_body(customBuild=True)
    assert client.post(f"{API}/quotes", json=body).status_code == 201
    ack = mails(body["email"], "quote_ack")[-1]
    assert "within 2 working days" in ack.text
    monkeypatch.setattr(AppConfig.get(), "quote_sla_hours", 36)
    assert client.get(f"{API}/quotes/info").json()["data"]["slaText"] == "36 hours"
    monkeypatch.setattr(AppConfig.get(), "quote_sla_hours", 24)
    assert client.get(f"{API}/quotes/info").json()["data"]["slaText"] == "1 working day"


def test_late_quotes_are_flagged_filtered_and_counted(client, admin, db):
    fresh, late, done = quote_body(company="Fresh Co"), quote_body(company="Late Co"), quote_body(company="Done Co")
    refs = {}
    for b in (fresh, late, done):
        refs[b["company"]] = client.post(f"{API}/quotes", json={**b, "customBuild": True}, headers={}).json()["data"]["reference"]
    db.execute(text("UPDATE quote_requests SET created_at = now() - interval '3 days' WHERE reference IN (:a, :b)"), {"a": refs["Late Co"], "b": refs["Done Co"]})
    db.commit()
    resp = client.post(f"{API}/admin/quotes/{refs['Done Co']}/respond", json={"unitPricePaise": 90000, "quantity": 24, "validUntil": (datetime.now() + timedelta(days=7)).date().isoformat(), "terms": "Ex-works"}, headers=admin)
    assert resp.status_code == 200
    got = {r["company"]: r for r in client.get(f"{API}/admin/quotes", params={"limit": 100}, headers=admin).json()["data"] if r["reference"] in refs.values()}
    assert got["Late Co"]["overdue"] is True and got["Fresh Co"]["overdue"] is False and got["Done Co"]["overdue"] is False  # answered quotes are never late
    assert got["Fresh Co"]["respondBy"] > got["Late Co"]["respondBy"]
    overdue = client.get(f"{API}/admin/quotes", params={"overdue": "true", "limit": 100}, headers=admin).json()["data"]
    assert refs["Late Co"] in [r["reference"] for r in overdue] and refs["Fresh Co"] not in [r["reference"] for r in overdue] and all(r["status"] == "new" for r in overdue)
    stats = client.get(f"{API}/admin/quotes/stats", headers=admin).json()["data"]
    assert stats["slaHours"] == 48 and stats["overdue"] >= 1 and stats["new"] >= 2 and stats["quoted"] >= 1 and stats["averageResponseHours"] is not None and stats["averageResponseHours"] > 24
    inv = staff_login(client, "inventory@aeroparthub.co")[1]
    assert client.get(f"{API}/admin/quotes/stats", headers=inv).status_code == 200  # Inventory Managers see the quote queue
    assert client.get(f"{API}/admin/quotes/stats", headers=staff_login(client, "support@aeroparthub.co")[1]).status_code == 403
    assert client.get(f"{API}/admin/quotes/stats").status_code == 401


# ───────────────────────── B2B section (FR-075) ─────────────────────────
def test_b2b_overview(client, admin, db):
    p = make_product(client, admin, price=100000, stock=50)
    before = client.get(f"{API}/admin/b2b/overview", params={"period": "today"}, headers=admin).json()["data"]
    biz, hb, order, _ = new_order(client, admin, qty=3, products=[p], gstin=GSTIN)
    pay(order["orderNumber"])
    plain, hp, order2, _ = new_order(client, admin, qty=1, products=[p])
    pay(order2["orderNumber"])
    assert client.post(f"{API}/quotes", json=quote_body(company="Overview Co", customBuild=True)).status_code == 201
    after = client.get(f"{API}/admin/b2b/overview", params={"period": "today"}, headers=admin).json()["data"]
    assert after["b2bOrders"]["value"] == before["b2bOrders"]["value"] + 1
    assert after["b2bRevenue"]["valuePaise"] == before["b2bRevenue"]["valuePaise"] + order["totalPaise"]
    assert after["businessBuyers"]["total"] == before["businessBuyers"]["total"] + 1 and after["businessBuyers"]["buyingInPeriod"] >= 1
    assert 0 < after["b2bRevenue"]["sharePercent"] < 100 and after["b2bOrders"]["sharePercent"] > 0
    assert any(t["email"] == biz and t["gstin"] == GSTIN and t["orders"] == 1 and t["spendPaise"] == order["totalPaise"] for t in after["topBuyers"])
    assert after["quotes"]["requestedInPeriod"] == before["quotes"]["requestedInPeriod"] + 1 and after["quotes"]["new"] == before["quotes"]["new"] + 1
    assert any(q["company"] == "Overview Co" for q in client.get(f"{API}/admin/quotes", params={"q": "Overview Co"}, headers=admin).json()["data"])
    assert after["quotes"]["link"] == "/admin/quotes" and after["b2bRevenue"]["link"].startswith("/admin/orders?b2b=true")
    assert client.get(f"{API}/admin/b2b/overview", params={"period": "year"}, headers=admin).status_code == 422
    assert client.get(f"{API}/admin/b2b/overview", params={"from": "2026-01-01"}, headers=admin).status_code == 422
    for who in ("inventory@aeroparthub.co", "orders@aeroparthub.co", "support@aeroparthub.co"):
        assert client.get(f"{API}/admin/b2b/overview", headers=staff_login(client, who)[1]).status_code == 403
    assert client.get(f"{API}/admin/b2b/overview").status_code == 401
