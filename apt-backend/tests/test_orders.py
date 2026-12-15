"""M05 — order workflow, tracking, history, invoices, admin order management and reorder (FR-039..FR-042, FR-044, FR-045)."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from conftest import register_customer, staff_login
from helpers import API, MAHARASHTRA, add_address, add_to_cart, make_product, place, preview, stock_of, uid, download
from sqlalchemy import text

GSTIN = "27AAPFU0939F1ZV"


def customer(client, address=None):
    email = f"{uid('om')}@example.com"
    headers = register_customer(client, email)[1]
    return email, headers, add_address(client, headers, address)["id"]


def new_order(client, admin, *, qty=1, address=None, products=None, **body):
    email, h, a = customer(client, address)
    products = products or [make_product(client, admin)]
    for p in products:
        add_to_cart(client, h, p["id"], qty)
    pv = preview(client, h, a, **body).json()["data"]
    r = place(client, h, a, pv, **body)
    assert r.status_code == 201, r.text
    return email, h, r.json()["data"]["order"], products


def pay(number):
    from clients.db_client import UnitOfWork
    from modules.order.order_service import OrderWorkflowService

    with UnitOfWork() as uow:
        OrderWorkflowService(uow).confirm_payment(number)


def move(client, admin, number, to, **body):
    return client.post(f"{API}/admin/orders/{number}/transitions", json={"to": to, **body}, headers=admin)


def ship(client, admin, number, awb=None, **body):
    return client.post(f"{API}/admin/orders/{number}/shipments", json={"awb": awb or uid("AWB"), **body}, headers=admin)


def scan(client, admin, number, shipment_id, status, **body):
    return client.post(f"{API}/admin/orders/{number}/shipments/{shipment_id}/events", json={"status": status, **body}, headers=admin)


def packed_order(client, admin, **kw):
    email, h, order, products = new_order(client, admin, **kw)
    number = order["orderNumber"]
    pay(number)
    assert move(client, admin, number, "processing").status_code == 200
    assert move(client, admin, number, "packed").status_code == 200
    return email, h, number, products


def delivered_order(client, admin, **kw):
    email, h, number, products = packed_order(client, admin, **kw)
    sid = ship(client, admin, number).json()["data"]["shipments"][0]["id"]
    assert scan(client, admin, number, sid, "delivered").status_code == 200
    return email, h, number, products


def mails(email, template):
    from clients.email_client import MemoryEmailChannel

    return MemoryEmailChannel.to(email, template)


def detail(client, h, number):
    r = client.get(f"{API}/me/orders/{number}", headers=h)
    assert r.status_code == 200, r.text
    return r.json()["data"]


# ───────────────────────── workflow & stock ─────────────────────────
def test_unpaid_order_cannot_start_processing(client, admin):
    _, _, order, _ = new_order(client, admin)
    r = move(client, admin, order["orderNumber"], "processing")
    assert r.status_code == 409 and r.json()["error"]["code"] == "PAYMENT_REQUIRED"
    assert client.get(f"{API}/admin/orders/{order['orderNumber']}", headers=admin).json()["data"]["allowedTransitions"] == ["cancelled"]


def test_payment_confirmation_commits_stock_once_and_emails_once(client, admin, db):
    email, _, order, (p,) = new_order(client, admin, qty=2)
    pay(order["orderNumber"])
    pay(order["orderNumber"])
    assert stock_of(db, p["id"]) == (20, 2)
    assert db.execute(text("SELECT state FROM stock_reservations WHERE order_id = :o"), {"o": order["id"]}).scalar_one() == "committed"
    assert len(mails(email, "order_confirmed")) == 1
    from modules.checkout.checkout_service import expire_unpaid_orders

    db.execute(text("UPDATE orders SET payment_deadline = now() - interval '1 minute' WHERE id = :o"), {"o": order["id"]})
    db.commit()
    expire_unpaid_orders()
    assert client.get(f"{API}/admin/orders/{order['orderNumber']}", headers=admin).json()["data"]["status"] == "placed"


def test_full_lifecycle_tracking_emails_and_stock_deduction(client, admin, db):
    email, h, order, (p,) = new_order(client, admin, qty=2)
    number = order["orderNumber"]
    pay(number)
    assert ship(client, admin, number).json()["error"]["code"] == "INVALID_TRANSITION"  # cannot skip states
    assert move(client, admin, number, "packed").status_code == 409
    assert move(client, admin, number, "processing").status_code == 200
    assert move(client, admin, number, "processing").status_code == 200  # replay is harmless
    assert move(client, admin, number, "packed").status_code == 200
    r = ship(client, admin, number, awb="D12374820", trackingUrl="https://tracking.example.com/D12374820")
    assert r.status_code == 201, r.text
    sid = r.json()["data"]["shipments"][0]["id"]
    assert stock_of(db, p["id"]) == (18, 0)
    assert db.execute(text("SELECT delta, balance_after FROM stock_ledger WHERE product_id = :p AND type = 'dispatch'"), {"p": p["id"]}).all() == [(-2, 18)]

    for status in ("in_transit", "out_for_delivery", "in_transit", "out_for_delivery"):  # late and repeated scans
        assert scan(client, admin, number, sid, status, location="Hub").status_code == 200
    t = client.get(f"{API}/me/orders/{number}/tracking", headers=h).json()["data"]
    assert t["status"] == "shipped" and t["shipment"]["status"] == "out_for_delivery" and t["shipment"]["awb"] == "D12374820" and t["shipment"]["carrier"] == "courier"
    assert t["shipment"]["trackingUrl"].startswith("https://") and len(t["shipment"]["events"]) == 5

    assert scan(client, admin, number, sid, "delivered").status_code == 200
    assert scan(client, admin, number, sid, "in_transit").status_code == 200
    d = detail(client, h, number)
    assert d["status"] == "delivered" and d["deliveredAt"] and d["shipments"][0]["status"] == "delivered"
    assert [e["status"] for e in d["timeline"]] == ["placed", "processing", "packed", "shipped", "delivered"]
    for template in ("order_confirmed", "order_shipped", "order_out_for_delivery", "order_delivered"):
        assert len(mails(email, template)) == 1, template
        assert number in mails(email, template)[0].subject
    assert "D12374820" in mails(email, "order_shipped")[0].text


def test_carrier_events_are_deduplicated_and_future_times_rejected(client, admin):
    _, _, number, _ = packed_order(client, admin)
    sid = ship(client, admin, number).json()["data"]["shipments"][0]["id"]
    from clients.db_client import UnitOfWork
    from modules.order.order_service import OrderWorkflowService

    with UnitOfWork() as uow:
        assert OrderWorkflowService(uow).record_shipment_event(sid, "in_transit", source="carrier", source_event_id="scan-1") is True
    with UnitOfWork() as uow:
        assert OrderWorkflowService(uow).record_shipment_event(sid, "in_transit", source="carrier", source_event_id="scan-1") is False
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    for bad in (future, "2020-01-01T00:00:00+05:30"):
        assert scan(client, admin, number, sid, "delivered", occurredAt=bad).json()["error"]["code"] == "INVALID_EVENT_TIME"


def test_manual_delivery_needs_a_note_that_the_customer_never_sees(client, admin):
    _, h, number, _ = packed_order(client, admin)
    ship(client, admin, number)
    assert move(client, admin, number, "delivered").json()["error"]["code"] == "NOTE_REQUIRED"
    r = move(client, admin, number, "delivered", note="Confirmed with the customer by phone")
    assert r.status_code == 200 and r.json()["data"]["status"] == "delivered"
    assert "by phone" in r.text
    for path in ("", "/tracking"):
        assert "by phone" not in client.get(f"{API}/me/orders/{number}{path}", headers=h).text


def test_awb_cannot_be_reused(client, admin):
    _, _, first, _ = packed_order(client, admin)
    _, _, second, _ = packed_order(client, admin)
    assert ship(client, admin, first, awb="DUP-1").status_code == 201
    assert ship(client, admin, second, awb="DUP-1").json()["error"]["code"] == "AWB_IN_USE"
    assert ship(client, admin, second, awb="DUP-2", trackingUrl="javascript:alert(1)").status_code == 422


def test_preorder_cannot_be_packed_until_stock_exists(client, admin, db):
    p = make_product(client, admin, stock=0, pre_order=True, expected=(datetime.now().date() + timedelta(days=30)).isoformat())
    _, _, order, _ = new_order(client, admin, products=[p])
    number = order["orderNumber"]
    pay(number)
    assert move(client, admin, number, "processing").status_code == 200
    r = move(client, admin, number, "packed")
    assert r.status_code == 409 and r.json()["error"]["code"] == "STOCK_UNAVAILABLE"
    db.execute(text("UPDATE inventory_levels SET on_hand = 3 WHERE product_id = :p"), {"p": p["id"]})
    db.commit()
    assert move(client, admin, number, "packed").status_code == 200
    assert stock_of(db, p["id"]) == (3, 1)
    assert ship(client, admin, number).status_code == 201
    assert stock_of(db, p["id"]) == (2, 0)


# ───────────────────────── cancellation ─────────────────────────
def test_customer_cancels_unpaid_order_only(client, admin, db):
    email, h, order, (p,) = new_order(client, admin, qty=3)
    number = order["orderNumber"]
    _, other, _ = customer(client)
    assert client.post(f"{API}/me/orders/{number}/cancel", json={"reason": "not mine"}, headers=other).status_code == 404
    r = client.post(f"{API}/me/orders/{number}/cancel", json={"reason": "Ordered by mistake"}, headers=h)
    assert r.status_code == 200 and r.json()["data"]["status"] == "cancelled" and r.json()["data"]["canCancel"] is False
    assert client.post(f"{API}/me/orders/{number}/cancel", json={"reason": "again"}, headers=h).status_code == 200
    assert stock_of(db, p["id"]) == (20, 0) and len(mails(email, "order_cancelled")) == 1

    _, h2, paid, _ = new_order(client, admin)
    pay(paid["orderNumber"])
    r = client.post(f"{API}/me/orders/{paid['orderNumber']}/cancel", json={"reason": "changed mind"}, headers=h2)
    assert r.status_code == 409 and r.json()["error"]["code"] == "ORDER_NOT_CANCELLABLE"


def test_staff_cancels_paid_order_releasing_stock_without_a_refund(client, admin, db):
    _, _, order, (p,) = new_order(client, admin, qty=2)
    number = order["orderNumber"]
    pay(number)
    r = client.post(f"{API}/admin/orders/{number}/cancel", json={"reason": "Customer asked by email"}, headers=admin)
    assert r.status_code == 200
    assert r.json()["data"]["status"] == "cancelled" and r.json()["data"]["paymentStatus"] == "paid" and r.json()["data"]["paymentReversalPending"] is True
    assert stock_of(db, p["id"]) == (20, 0)


def test_shipped_order_cannot_be_cancelled(client, admin):
    _, _, number, _ = packed_order(client, admin)
    ship(client, admin, number)
    r = client.post(f"{API}/admin/orders/{number}/cancel", json={"reason": "too late"}, headers=admin)
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_TRANSITION"


def test_cancelling_gives_the_coupon_use_back(client, admin, db):
    code = uid("C").upper().replace("-", "")
    assert client.post(f"{API}/admin/coupons", json={"code": code, "discountType": "amount", "value": 10000, "usageLimit": 1}, headers=admin).status_code == 201
    p = make_product(client, admin)
    email, h, a = customer(client)
    add_to_cart(client, h, p["id"])
    pv = preview(client, h, a, couponCode=code).json()["data"]
    number = place(client, h, a, pv, couponCode=code).json()["data"]["order"]["orderNumber"]
    used = lambda: db.execute(text("SELECT used_count FROM coupons WHERE code = :c"), {"c": code}).scalar_one()
    assert used() == 1
    client.post(f"{API}/me/orders/{number}/cancel", json={"reason": "no longer needed"}, headers=h)
    db.rollback()
    assert used() == 0


# ───────────────────────── history (FR-040) ─────────────────────────
def test_order_history_newest_first_with_filters_and_isolation(client, admin):
    p = make_product(client, admin)
    email, h, a = customer(client)
    numbers = []
    for _ in range(3):
        add_to_cart(client, h, p["id"])
        numbers.append(place(client, h, a, preview(client, h, a).json()["data"]).json()["data"]["order"]["orderNumber"])
    client.post(f"{API}/me/orders/{numbers[0]}/cancel", json={"reason": "duplicate"}, headers=h)
    r = client.get(f"{API}/me/orders", params={"limit": 2}, headers=h).json()
    assert [o["orderNumber"] for o in r["data"]] == numbers[::-1][:2] and r["meta"]["pagination"]["hasMore"] is True
    assert r["data"][0]["lines"][0]["name"] == p["name"] and r["data"][0]["headline"] == p["name"]
    rest = client.get(f"{API}/me/orders", params={"limit": 2, "cursor": r["meta"]["pagination"]["nextCursor"]}, headers=h).json()
    assert [o["orderNumber"] for o in rest["data"]] == [numbers[0]]
    assert [o["orderNumber"] for o in client.get(f"{API}/me/orders", params={"status": "cancelled"}, headers=h).json()["data"]] == [numbers[0]]
    assert len(client.get(f"{API}/me/orders", params={"q": numbers[1]}, headers=h).json()["data"]) == 1
    assert len(client.get(f"{API}/me/orders", params={"q": "%"}, headers=h).json()["data"]) == 0
    assert client.get(f"{API}/me/orders", params={"end": "2020-01-01"}, headers=h).json()["data"] == []
    _, other, _ = customer(client)
    assert client.get(f"{API}/me/orders", headers=other).json()["data"] == []
    for path in ("", "/tracking", "/invoice", "/reorder"):
        assert client.get(f"{API}/me/orders/{numbers[1]}{path}", headers=other).status_code == 404


# ───────────────────────── invoices (FR-041) ─────────────────────────
def test_invoice_is_issued_at_packing_reconciles_and_downloads_as_pdf(client, admin, db):
    _, h, order, (p,) = new_order(client, admin, qty=2, address=MAHARASHTRA, gstin=GSTIN)
    number = order["orderNumber"]
    pay(number)
    move(client, admin, number, "processing")
    r = download(client, client.get(f"{API}/me/orders/{number}/invoice", headers=h))
    assert r.status_code == 404 and r.json()["error"]["code"] == "INVOICE_NOT_ISSUED"
    move(client, admin, number, "packed")
    inv = client.get(f"{API}/admin/orders/{number}/invoice", params={"format": "json"}, headers=admin).json()["data"]
    assert len(inv["number"]) <= 16 and inv["number"].startswith("ZP/") and inv["buyer"]["gstin"] == GSTIN and inv["supply"] == "inter_state"
    assert inv["lines"][0]["hsn"] == "8507" and inv["lines"][-1]["description"] == "Shipping and handling"
    totals = inv["totals"]
    assert totals["totalPaise"] == order["totalPaise"] == sum(l["totalPaise"] for l in inv["lines"])
    for key in ("taxablePaise", "cgstPaise", "sgstPaise", "igstPaise"):
        assert totals[key] == sum(l[key] for l in inv["lines"])
    pdf = download(client, client.get(f"{API}/me/orders/{number}/invoice", headers=h))
    assert pdf.headers["content-type"] == "application/pdf" and pdf.content.startswith(b"%PDF-1.4") and pdf.content.rstrip().endswith(b"%%EOF")
    assert inv["number"].encode() in pdf.content and GSTIN.encode() in pdf.content
    # immutable: renaming the product or re-requesting the invoice changes nothing
    db.execute(text("UPDATE products SET name = 'Renamed later' WHERE id = :p"), {"p": p["id"]})
    db.commit()
    again = client.post(f"{API}/admin/orders/{number}/invoice", headers=admin)
    assert again.status_code == 200 and again.json()["data"] == inv
    assert detail(client, h, number)["invoice"]["number"] == inv["number"]
    slip = download(client, client.get(f"{API}/admin/orders/{number}/packing-slip", headers=admin))
    assert slip.status_code == 200 and slip.content.startswith(b"%PDF") and p["sku"].encode() in slip.content


def test_invoice_numbers_are_unique_and_consecutive_under_concurrency(client, admin, db):
    numbers = []
    for _ in range(5):
        _, _, order, _ = new_order(client, admin)
        pay(order["orderNumber"])
        move(client, admin, order["orderNumber"], "processing")
        numbers.append(order["orderNumber"])
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(lambda n: move(client, admin, n, "packed").status_code, numbers))
    assert results == [200] * 5
    db.rollback()
    issued = sorted(int(n.rsplit("/", 1)[1]) for n in db.execute(text("SELECT number FROM invoices")).scalars())
    assert issued == list(range(1, len(issued) + 1))


def test_financial_year_follows_indian_calendar():
    from modules.order.order_invoice_service import financial_year

    assert financial_year(datetime(2027, 3, 31, 18, 0, tzinfo=timezone.utc)) == "26-27"
    assert financial_year(datetime(2027, 3, 31, 19, 0, tzinfo=timezone.utc)) == "27-28"  # already 1 April in India


# ───────────────────────── admin (FR-042) ─────────────────────────
def test_admin_search_and_filters(client, admin):
    email, _, number, _ = packed_order(client, admin)
    ship(client, admin, number, awb="SRCH-9001")
    find = lambda **params: [o["orderNumber"] for o in client.get(f"{API}/admin/orders", params=params, headers=admin).json()["data"]]
    for q in (number, email, "SRCH-9001"):
        assert find(q=q) == [number]
    assert number in find(q="Test User") and number in find(status="shipped,delivered", carrier="Courier", paymentStatus="paid")
    assert number not in find(status="placed") and number not in find(b2b=True)
    mine = client.get(f"{API}/admin/orders", params={"q": email}, headers=admin).json()
    assert find(customerId=mine["data"][0]["customer"]["id"]) == [number] and mine["meta"]["pagination"]["total"] == 1
    assert find(start="2020-01-01", end="2020-01-02") == []


def test_bulk_transition_reports_each_order(client, admin):
    _, _, ready, _ = new_order(client, admin)
    pay(ready["orderNumber"])
    _, _, unpaid, _ = new_order(client, admin)
    r = client.post(f"{API}/admin/orders/bulk-transitions", json={"orderNumbers": [ready["orderNumber"], unpaid["orderNumber"], "ZP-0"], "to": "processing"}, headers=admin).json()["data"]
    assert (r["succeeded"], r["failed"]) == (1, 2)
    assert [x["ok"] for x in r["results"]] == [True, False, False]
    assert [x["error"]["code"] for x in r["results"][1:]] == ["PAYMENT_REQUIRED", "ORDER_NOT_FOUND"]


def test_internal_notes_stay_internal_and_actions_are_audited(client, admin, db):
    _, h, number, _ = packed_order(client, admin)
    r = client.post(f"{API}/admin/orders/{number}/notes", json={"body": "SECRET-NOTE: fragile"}, headers=admin)
    assert r.status_code == 201 and r.json()["data"]["notes"][0]["body"] == "SECRET-NOTE: fragile"
    assert "SECRET-NOTE" not in client.get(f"{API}/me/orders/{number}", headers=h).text
    db.rollback()
    actions = set(db.execute(text("SELECT action FROM audit_events WHERE entity_ref = :n"), {"n": number}).scalars())
    assert {"order.processing", "order.packed", "order.note_added"} <= actions


def test_order_permissions(client, admin):
    _, h, order, _ = new_order(client, admin)
    number = order["orderNumber"]
    assert client.get(f"{API}/admin/orders", headers=h).status_code == 403  # customers
    for who in ("inventory@aeroparthub.co", "support@aeroparthub.co"):
        _, staff = staff_login(client, who)
        assert client.get(f"{API}/admin/orders", headers=staff).status_code == 403
        assert client.post(f"{API}/admin/orders/{number}/cancel", json={"reason": "nope"}, headers=staff).status_code == 403
        assert client.get(f"{API}/admin/replacements", headers=staff).status_code == 403
    _, manager = staff_login(client, "orders@aeroparthub.co")
    assert client.get(f"{API}/admin/orders/{number}", headers=manager).status_code == 200
    assert client.post(f"{API}/admin/orders/{number}/cancel", json={"reason": "duplicate order"}, headers=manager).status_code == 200


# ───────────────────────── reorder (FR-045) ─────────────────────────
def test_reorder_shows_price_changes_and_flags_unavailable_items(client, admin, db):
    kept, gone, empty = (make_product(client, admin, price=100000) for _ in range(3))
    _, h, order, _ = new_order(client, admin, qty=2, products=[kept, gone, empty])
    number = order["orderNumber"]
    db.execute(text("UPDATE products SET selling_paise = 120000, mrp_paise = 120000 WHERE id = :p"), {"p": kept["id"]})
    db.execute(text("UPDATE products SET publication = 'stopped' WHERE id = :p"), {"p": gone["id"]})
    db.execute(text("UPDATE inventory_levels SET on_hand = reserved WHERE product_id = :p"), {"p": empty["id"]})
    db.commit()
    pv = client.get(f"{API}/me/orders/{number}/reorder", headers=h).json()["data"]
    items = {i["productId"]: i for i in pv["items"]}
    assert pv["hasChanges"] is True
    assert items[kept["id"]]["priceChanged"] and (items[kept["id"]]["previousUnitPaise"], items[kept["id"]]["currentUnitPaise"]) == (100000, 120000)
    assert items[gone["id"]]["state"] == "unavailable" and items[empty["id"]]["state"] == "out_of_stock"
    assert client.get(f"{API}/cart", headers=h).json()["data"]["items"] == []  # the preview adds nothing
    r = client.post(f"{API}/me/orders/{number}/reorder", headers=h).json()["data"]
    assert [a["productId"] for a in r["added"]] == [kept["id"]] and len(r["skipped"]) == 2
    assert [(i["quantity"], i["unitPaise"]) for i in r["cart"]["items"]] == [(2, 120000)]


# ───────────────────────── popular products & jobs ─────────────────────────
def test_sales_stats_count_paid_uncancelled_sales(client, admin, db):
    sold = make_product(client, admin)
    _, _, paid, _ = new_order(client, admin, qty=3, products=[sold])
    pay(paid["orderNumber"])
    new_order(client, admin, qty=5, products=[sold])  # never paid
    from clients.db_client import UnitOfWork
    from modules.order.order_service import refresh_sales_stats

    with UnitOfWork() as uow:
        refresh_sales_stats(uow.session)
    db.rollback()
    assert db.execute(text("SELECT units_30d FROM product_sales_stats WHERE product_id = :p"), {"p": sold["id"]}).scalar_one() == 3


def test_expired_order_emails_the_customer_and_cli_mark_paid_is_dev_only(client, admin, db, monkeypatch):
    import pytest
    from cli import mark_paid
    from config import AppConfig
    from modules.checkout.checkout_service import expire_unpaid_orders

    email, h, order, _ = new_order(client, admin)
    db.execute(text("UPDATE orders SET payment_deadline = now() - interval '1 minute' WHERE id = :o"), {"o": order["id"]})
    db.commit()
    assert expire_unpaid_orders() >= 1
    assert detail(client, h, order["orderNumber"])["cancelReason"] == "payment_timeout"
    assert "not completed in time" in mails(email, "order_cancelled")[0].text
    _, _, second, _ = new_order(client, admin)
    assert mark_paid(second["orderNumber"]).endswith("payment paid")
    monkeypatch.setattr(AppConfig.get(), "app_env", "production")
    with pytest.raises(SystemExit, match="disabled in production"):
        mark_paid(second["orderNumber"])


def test_manual_courier_booking_auto_ships_sends_template_resends_and_supports_replaced(client, admin):
    email, h, order, _ = new_order(client, admin)
    number = order["orderNumber"]
    pay(number)
    assert move(client, admin, number, "processing").status_code == 200

    # Book manual courier directly from processing, without optional trackingUrl
    r = ship(
        client,
        admin,
        number,
        awb="BD-998877",
        carrier="Blue Dart",
        dispatchDate="2026-12-15",
        expectedDeliveryDate="2026-12-18",
        remarks="Fragile batteries inside",
    )
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    assert data["status"] == "shipped"
    sh = data["shipments"][0]
    assert sh["carrierName"] == "Blue Dart"
    assert sh["dispatchDate"] == "2026-12-15"
    assert sh["expectedDeliveryDate"] == "2026-12-18"
    assert sh["remarks"] == "Fragile batteries inside"
    assert sh["trackingUrl"] is None
    assert sh["lastNotifiedAt"]

    sent = mails(email, "order_shipped")
    assert len(sent) == 1
    body = sent[0].text
    assert f"Your AeroPartHub order #{number} has been shipped through Blue Dart." in body
    assert "Tracking Number: BD-998877" in body
    assert "Track Your Order:" not in body
    assert "Expected Delivery: 18 Dec 2026" in body
    assert "Powering Every Flight Forward" in body

    # Resend notification from admin dashboard
    resend = client.post(f"{API}/admin/orders/{number}/shipments/{sh['id']}/resend-notification", headers=admin)
    assert resend.status_code == 200, resend.text
    assert len(mails(email, "order_shipped")) == 2

    # Customer can see carrierName & dates, not internal remarks
    cust_view = detail(client, h, number)
    assert cust_view["shipments"][0]["carrierName"] == "Blue Dart"
    assert cust_view["shipments"][0]["expectedDeliveryDate"] == "2026-12-18"
    assert "remarks" not in cust_view["shipments"][0]

    # Mark delivered then replaced
    assert scan(client, admin, number, sh["id"], "delivered").status_code == 200
    rep = move(client, admin, number, "replaced", note="Replaced after verified defect")
    assert rep.status_code == 200 and rep.json()["data"]["status"] == "replaced"
