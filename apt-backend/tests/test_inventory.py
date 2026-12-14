"""M09 — inventory management: levels, ledger, adjustments, thresholds, incoming stock, alerts, notify-me, demand (FR-060, FR-082)."""
from datetime import date, timedelta

from conftest import staff_login
from helpers import API, make_product, place, preview, add_to_cart, add_address, uid
from sqlalchemy import text
from test_orders import customer, mails, new_order, pay

OWNER_INBOX = ("owner@aeroparthub.co", "inventory@aeroparthub.co", "ops@aeroparthub.co")  # Owner/Admin and the two Inventory Managers


def deliver():
    from modules.notification.notification_service import dispatch_pending

    return dispatch_pending(500)


def level(client, admin, pid):
    r = client.get(f"{API}/admin/inventory/{pid}", headers=admin)
    assert r.status_code == 200, r.text
    return r.json()["data"]


def adjust(client, h, pid, delta, reason="stock_count_correction", note=None, expect=200):
    r = client.post(f"{API}/admin/inventory/{pid}/adjustments", json={"delta": delta, "reason": reason, **({"note": note} if note else {})}, headers=h)
    assert r.status_code == expect, r.text
    return r.json()["data"] if r.status_code < 400 else r.json()


def alerts(client, admin, pid=None, **params):
    rows = client.get(f"{API}/admin/inventory/alerts", params={"limit": 100, **params}, headers=admin).json()["data"]
    return [a for a in rows if pid is None or a["productId"] == pid]


def inventory_manager(client):
    return staff_login(client, "inventory@aeroparthub.co")[1]


def incoming(client, h, pid, qty=10, days=5, expect=201, **extra):
    r = client.post(f"{API}/admin/inventory/incoming", json={"productId": pid, "quantity": qty, "expectedOn": (date.today() + timedelta(days=days)).isoformat(), **extra}, headers=h)
    assert r.status_code == expect, r.text
    return r.json()["data"]


# ───────────────────────── levels, ledger, adjustments ─────────────────────────
def test_levels_states_filters_and_summary(client, admin):
    low = make_product(client, admin, stock=5, stockThreshold=5)
    ok = make_product(client, admin, stock=50, stockThreshold=5)
    out = make_product(client, admin, stock=0, stockThreshold=5)
    make_product(client, admin, stock=0, stockThreshold=5)  # a second sold-out product, so the list has a second page
    for p, state in ((low, "low_stock"), (ok, "in_stock"), (out, "out_of_stock")):
        item = level(client, admin, p["id"])
        assert item["state"] == state and (item["onHand"], item["reserved"]) == ({low["id"]: 5, ok["id"]: 50, out["id"]: 0}[p["id"]], 0) and item["available"] == item["onHand"] and item["incoming"] == 0
    r = client.get(f"{API}/admin/inventory", params={"q": low["sku"], "state": "low_stock"}, headers=admin).json()
    assert [i["sku"] for i in r["data"]] == [low["sku"]] and r["meta"]["pagination"]["total"] == 1
    assert client.get(f"{API}/admin/inventory", params={"q": low["sku"], "state": "in_stock"}, headers=admin).json()["data"] == []
    both = client.get(f"{API}/admin/inventory", params={"state": "out_of_stock", "limit": 1}, headers=admin).json()
    assert len(both["data"]) == 1 and both["meta"]["pagination"]["hasMore"] is True
    assert client.get(f"{API}/admin/inventory", params={"q": "100%_"}, headers=admin).json()["data"] == []
    s = client.get(f"{API}/admin/inventory/summary", headers=admin).json()["data"]
    assert s["lowStock"] >= 1 and s["outOfStock"] >= 1 and s["skusOnSale"] >= 3 and s["unitsOnHand"] >= 55 and s["openAlerts"] >= 2
    assert client.get(f"{API}/admin/inventory/prd_nope", headers=admin).status_code == 404


def test_adjustments_write_the_ledger_and_respect_reservations(client, admin, db):
    p = make_product(client, admin, stock=10, stockThreshold=0)
    item = adjust(client, admin, p["id"], 5, "found", "Found a box")
    assert item["onHand"] == 15
    item = adjust(client, admin, p["id"], -3, "damaged")
    assert item["onHand"] == 12
    ledger = client.get(f"{API}/admin/inventory/{p['id']}/ledger", headers=admin).json()["data"]
    assert [(e["type"], e["delta"], e["balanceAfter"], e["reason"]) for e in ledger] == [("adjustment", -3, 12, "damaged"), ("adjustment", 5, 15, "found"), ("receipt", 10, 10, "opening_stock")]
    assert ledger[0]["actorType"] == "staff" and ledger[1]["note"] == "Found a box"
    only = client.get(f"{API}/admin/inventory/{p['id']}/ledger", params={"type": "receipt"}, headers=admin).json()["data"]
    assert [e["delta"] for e in only] == [10]
    assert client.get(f"{API}/admin/inventory/{p['id']}/ledger", params={"start": (date.today() + timedelta(days=1)).isoformat()}, headers=admin).json()["data"] == []
    # an order reserves 4, so on-hand can never drop below it
    _, h, order, _ = new_order(client, admin, qty=4, products=[p])
    assert level(client, admin, p["id"])["reserved"] == 4
    r = adjust(client, admin, p["id"], -9, expect=422)
    assert r["error"]["code"] == "WOULD_GO_NEGATIVE"
    assert adjust(client, admin, p["id"], -8)["onHand"] == 4
    for bad in ({"delta": 0, "reason": "damaged"}, {"delta": 500000, "reason": "found"}, {"delta": 1, "reason": "bogus"}, {"delta": 1, "reason": "other"}, {"delta": 1}):
        assert client.post(f"{API}/admin/inventory/{p['id']}/adjustments", json=bad, headers=admin).status_code == 422
    assert adjust(client, admin, p["id"], 1, "other", "Supplier credit note")["onHand"] == 5
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'stock.adjusted' AND entity_ref = :s"), {"s": p["sku"]}).scalar_one() == 4


def test_inventory_permissions(client, admin):
    p = make_product(client, admin, stock=10)
    _, shopper, _ = customer(client)
    assert client.get(f"{API}/admin/inventory", headers=shopper).status_code == 403
    assert client.get(f"{API}/admin/inventory").status_code == 401
    for who in ("orders@aeroparthub.co", "support@aeroparthub.co"):
        staff = staff_login(client, who)[1]
        assert client.get(f"{API}/admin/inventory", headers=staff).status_code == 403
        assert client.post(f"{API}/admin/inventory/{p['id']}/adjustments", json={"delta": 1, "reason": "found"}, headers=staff).status_code == 403
        assert client.post(f"{API}/admin/inventory/incoming", json={"productId": p["id"], "quantity": 1, "expectedOn": date.today().isoformat()}, headers=staff).status_code == 403
    manager = inventory_manager(client)
    assert adjust(client, manager, p["id"], 2)["onHand"] == 12
    assert client.put(f"{API}/admin/inventory/{p['id']}/threshold", json={"threshold": 3}, headers=manager).status_code == 200
    assert client.get(f"{API}/admin/inventory/demand", headers=manager).status_code == 200


# ───────────────────────── thresholds and alerts (FR-060) ─────────────────────────
def test_low_stock_opens_one_alert_and_emails_owner_and_inventory_managers(client, admin):
    p = make_product(client, admin, stock=6, stockThreshold=3)
    assert alerts(client, admin, p["id"]) == []
    before = {e: len(mails(e, "low_stock_alert")) for e in OWNER_INBOX}
    adjust(client, admin, p["id"], -3)  # 3 available: at the threshold
    adjust(client, admin, p["id"], -1)  # still low: no second alert
    deliver()
    [a] = alerts(client, admin, p["id"])
    assert (a["state"], a["availableAtOpen"], a["thresholdAtOpen"], a["available"]) == ("action_needed", 3, 3, 2)
    for e in OWNER_INBOX:
        sent = mails(e, "low_stock_alert")
        assert len(sent) == before[e] + 1 and p["name"] in sent[-1].subject and "3 available" in sent[-1].text and "threshold is 3" in sent[-1].text
    assert not mails("support@aeroparthub.co", "low_stock_alert") and not mails("orders@aeroparthub.co", "low_stock_alert")
    assert client.get(f"{API}/admin/inventory/summary", headers=admin).json()["data"]["openAlerts"] >= 1


def test_threshold_changes_open_and_close_alerts(client, admin):
    p = make_product(client, admin, stock=10, stockThreshold=2)
    manager = inventory_manager(client)
    assert level(client, admin, p["id"])["state"] == "in_stock" and alerts(client, admin, p["id"]) == []
    r = client.put(f"{API}/admin/inventory/{p['id']}/threshold", json={"threshold": 10}, headers=manager)
    assert r.status_code == 200 and r.json()["data"]["threshold"] == 10 and r.json()["data"]["state"] == "low_stock"
    assert [a["state"] for a in alerts(client, admin, p["id"])] == ["action_needed"]
    client.put(f"{API}/admin/inventory/{p['id']}/threshold", json={"threshold": 4}, headers=manager)
    assert [a["state"] for a in alerts(client, admin, p["id"])] == ["fulfilled"]
    assert client.put(f"{API}/admin/inventory/{p['id']}/threshold", json={"threshold": -1}, headers=manager).status_code == 422


def test_alert_lifecycle_through_an_incoming_purchase(client, admin, db):
    p = make_product(client, admin, stock=6, stockThreshold=3)
    adjust(client, admin, p["id"], -4)  # 2 left
    [alert] = alerts(client, admin, p["id"])
    inc = incoming(client, admin, p["id"], qty=1, reference="PO-1", supplier="Acme")
    assert inc["status"] == "ordered" and inc["alertId"] == alert["id"] and level(client, admin, p["id"])["onHand"] == 2 and level(client, admin, p["id"])["incoming"] == 1  # nothing added yet
    assert [a["state"] for a in alerts(client, admin, p["id"])] == ["ordered"]
    r = client.post(f"{API}/admin/inventory/incoming/{inc['id']}/receive", json={}, headers=admin)
    assert r.status_code == 200 and r.json()["data"]["status"] == "received" and r.json()["data"]["receivedQuantity"] == 1
    assert level(client, admin, p["id"])["onHand"] == 3
    states = {a["id"]: a["state"] for a in alerts(client, admin, p["id"])}
    assert states[alert["id"]] == "fulfilled" and sorted(states.values()) == ["action_needed", "fulfilled"]  # 3 is still at the threshold: a fresh alert opens
    again = client.post(f"{API}/admin/inventory/incoming/{inc['id']}/receive", json={}, headers=admin)
    assert again.status_code == 200 and level(client, admin, p["id"])["onHand"] == 3  # never adds twice
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM stock_ledger WHERE product_id = :p AND reason = 'incoming_purchase'"), {"p": p["id"]}).scalar_one() == 1
    second = incoming(client, admin, p["id"], qty=20)
    assert client.post(f"{API}/admin/inventory/incoming/{second['id']}/receive", json={"quantityReceived": 15}, headers=admin).json()["data"]["receivedQuantity"] == 15
    assert level(client, admin, p["id"])["onHand"] == 18 and {a["state"] for a in alerts(client, admin, p["id"]) if a["resolvedAt"] is None} == set()


def test_cancelling_an_incoming_purchase_reopens_the_alert_and_stock_above_threshold_closes_it(client, admin):
    p = make_product(client, admin, stock=5, stockThreshold=3)
    adjust(client, admin, p["id"], -4)
    inc = incoming(client, admin, p["id"], qty=10)
    assert [a["state"] for a in alerts(client, admin, p["id"])] == ["ordered"]
    assert client.post(f"{API}/admin/inventory/incoming/{inc['id']}/cancel", headers=admin).json()["data"]["status"] == "cancelled"
    assert [a["state"] for a in alerts(client, admin, p["id"])] == ["action_needed"]
    assert client.post(f"{API}/admin/inventory/incoming/{inc['id']}/cancel", headers=admin).status_code == 200
    assert client.post(f"{API}/admin/inventory/incoming/{inc['id']}/receive", json={}, headers=admin).json()["error"]["code"] == "INCOMING_CLOSED"
    adjust(client, admin, p["id"], 10, "found")
    assert [a["state"] for a in alerts(client, admin, p["id"])] == ["fulfilled"]
    assert alerts(client, admin, p["id"], state="action_needed") == []


def test_orders_trigger_alerts_and_cancelling_clears_them(client, admin):
    p = make_product(client, admin, stock=10, stockThreshold=4)
    _, h, order, _ = new_order(client, admin, qty=7, products=[p])  # 3 left after the reservation
    assert [a["state"] for a in alerts(client, admin, p["id"])] == ["action_needed"]
    r = client.post(f"{API}/admin/orders/{order['orderNumber']}/cancel", json={"reason": "customer asked"}, headers=admin)
    assert r.status_code == 200 and [a["state"] for a in alerts(client, admin, p["id"])] == ["fulfilled"]


def test_incoming_rules(client, admin):
    p = make_product(client, admin, stock=5)
    manager = inventory_manager(client)
    for bad in ({"quantity": 0}, {"quantity": 1, "expectedOn": "2020-01-01"}, {"productId": "prd_nope", "quantity": 1}):
        body = {"productId": p["id"], "quantity": 1, "expectedOn": date.today().isoformat(), **bad}
        assert client.post(f"{API}/admin/inventory/incoming", json=body, headers=manager).status_code in (404, 422)
    inc = incoming(client, manager, p["id"], qty=4)
    patched = client.patch(f"{API}/admin/inventory/incoming/{inc['id']}", json={"quantity": 6, "reference": "PO-9"}, headers=manager)
    assert patched.status_code == 200 and patched.json()["data"]["quantity"] == 6 and patched.json()["data"]["reference"] == "PO-9"
    listed = client.get(f"{API}/admin/inventory/incoming", params={"status": "ordered"}, headers=manager).json()["data"]
    assert inc["id"] in [i["id"] for i in listed]
    assert client.post(f"{API}/admin/inventory/incoming/{inc['id']}/receive", json={"quantityReceived": 0}, headers=manager).status_code == 422
    client.post(f"{API}/admin/inventory/incoming/{inc['id']}/receive", json={}, headers=manager)
    assert client.patch(f"{API}/admin/inventory/incoming/{inc['id']}", json={"quantity": 1}, headers=manager).json()["error"]["code"] == "INCOMING_CLOSED"
    assert client.post(f"{API}/admin/inventory/incoming/{inc['id']}/cancel", headers=manager).json()["error"]["code"] == "INCOMING_CLOSED"
    assert client.post(f"{API}/admin/inventory/incoming/inc_nope/receive", json={}, headers=manager).status_code == 404


# ───────────────────────── "Notify me when available" (FR-060) ─────────────────────────
def test_notify_me_needs_no_account_and_sends_one_email_when_stock_returns(client, admin):
    p = make_product(client, admin, stock=0)
    email = f"{uid('nm')}@example.com"
    ep = f"{API}/products/{p['id']}/back-in-stock"
    assert client.post(ep, json={"email": email}).status_code == 201
    assert client.post(ep, json={"email": email.upper()}).status_code == 201  # same address: still one subscription
    assert client.post(ep, json={"email": "not-an-email"}).status_code == 422
    assert client.post(f"{API}/products/prd_nope/back-in-stock", json={"email": email}).status_code == 404
    assert client.post(f"{API}/products/{p['slug']}/back-in-stock", json={"email": "second@example.com"}).status_code == 201
    demand = next(d for d in client.get(f"{API}/admin/inventory/demand", params={"limit": 100}, headers=admin).json()["data"] if d["productId"] == p["id"])
    assert demand["notifyMeCount"] == 2
    assert mails(email, "back_in_stock") == []
    adjust(client, admin, p["id"], 5, "found")
    deliver()
    assert len(mails(email, "back_in_stock")) == 1 and len(mails("second@example.com", "back_in_stock")) >= 1 and p["slug"] in mails(email, "back_in_stock")[0].text
    adjust(client, admin, p["id"], 5, "found")
    deliver()
    assert len(mails(email, "back_in_stock")) == 1  # once per availability cycle
    assert client.post(ep, json={"email": email}).json()["error"]["code"] == "PRODUCT_AVAILABLE"
    adjust(client, admin, p["id"], -10, "damaged")  # sold out again: the same person can ask again
    assert client.post(ep, json={"email": email}).status_code == 201
    client.post(f"{API}/admin/inventory/incoming", json={"productId": p["id"], "quantity": 3, "expectedOn": date.today().isoformat()}, headers=admin)
    inc = client.get(f"{API}/admin/inventory/incoming", params={"status": "ordered"}, headers=admin).json()["data"]
    mine = next(i for i in inc if i["productId"] == p["id"])
    client.post(f"{API}/admin/inventory/incoming/{mine['id']}/receive", json={}, headers=admin)
    deliver()
    assert len(mails(email, "back_in_stock")) == 2


def test_a_cancelled_order_that_frees_the_last_units_notifies_waiting_customers(client, admin):
    p = make_product(client, admin, stock=2, stockThreshold=0)
    _, h, order, _ = new_order(client, admin, qty=2, products=[p])
    email = f"{uid('nm')}@example.com"
    assert client.post(f"{API}/products/{p['id']}/back-in-stock", json={"email": email}).status_code == 201
    client.post(f"{API}/admin/orders/{order['orderNumber']}/cancel", json={"reason": "duplicate order"}, headers=admin)
    deliver()
    assert len(mails(email, "back_in_stock")) == 1


# ───────────────────────── demand ─────────────────────────
def test_demand_view(client, admin):
    p = make_product(client, admin, stock=20, stockThreshold=5)
    _, h, order, _ = new_order(client, admin, qty=3, products=[p])
    pay(order["orderNumber"])
    client.put(f"{API}/me/wishlist/{p['id']}", headers=h)
    row = lambda: next(d for d in client.get(f"{API}/admin/inventory/demand", params={"limit": 100}, headers=admin).json()["data"] if d["productId"] == p["id"])
    d = row()
    assert d["unitsSold30d"] == 3 and d["available"] == 17 and d["threshold"] == 5 and d["incomingUnits"] == 0 and d["preOrderUnits"] == 0
    assert d["suggestedReorder"] == max(0, 3 + 5 - 17 - 0) == 0
    adjust(client, admin, p["id"], -14, "lost")
    assert row()["suggestedReorder"] == 3 + 5 - 3  # sold + threshold - available (3) - on order (0)
    incoming(client, admin, p["id"], qty=4)
    assert row()["suggestedReorder"] == 1 and row()["incomingUnits"] == 4
