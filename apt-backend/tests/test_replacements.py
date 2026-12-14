"""M05 — replacement-only after-sales (FR-043, FR-048): eligibility, evidence, review, linked order, stock and pickup."""
from concurrent.futures import ThreadPoolExecutor

from conftest import staff_login
from helpers import API, download, make_product, stock_of, uid
from sqlalchemy import text
from test_orders import customer, delivered_order, detail, mails, move, new_order, scan, ship

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def upload(client, h, data=PNG):
    return client.post(f"{API}/me/replacements/evidence", content=data, headers={**h, "Content-Type": "image/png"})


def ask(client, h, number, *, reason="product_fault", evidence=True, quantity=1, line_id=None):
    line_id = line_id or detail(client, h, number)["lines"][0]["id"]
    ids = [upload(client, h).json()["data"]["id"]] if evidence else []
    return client.post(f"{API}/me/replacements", json={"orderNumber": number, "orderLineId": line_id, "quantity": quantity, "reason": reason, "description": "The unit does not power on.", "evidenceIds": ids}, headers=h)


def review(client, admin, ref, action, **body):
    return client.post(f"{API}/admin/replacements/{ref}/{action}", json=body, headers=admin)


def requested(client, admin, **kw):
    email, h, number, products = delivered_order(client, admin, **kw)
    r = ask(client, h, number)
    assert r.status_code == 201, r.text
    return email, h, number, products, r.json()["data"]["reference"]


def test_replacement_needs_a_delivered_order_in_window_with_evidence(client, admin, db):
    _, h, order, _ = new_order(client, admin)
    assert ask(client, h, order["orderNumber"]).json()["error"]["code"] == "NOT_DELIVERED"
    _, h, number, _ = delivered_order(client, admin)
    line = detail(client, h, number)["lines"][0]
    assert line["canRequestReplacement"] is True and line["replacementDeadline"]
    assert ask(client, h, number, evidence=False).json()["error"]["code"] == "EVIDENCE_REQUIRED"
    assert ask(client, h, number, quantity=2).json()["error"]["code"] == "QUANTITY_EXCEEDED"
    db.execute(text("UPDATE orders SET delivered_at = now() - interval '8 days' WHERE order_number = :n"), {"n": number})
    db.commit()
    assert ask(client, h, number).json()["error"]["code"] == "OUTSIDE_REPLACEMENT_WINDOW"
    assert detail(client, h, number)["lines"][0]["canRequestReplacement"] is False


def test_one_open_request_per_line_and_other_customers_are_kept_out(client, admin):
    _, h, number, _, ref = requested(client, admin, qty=2)
    assert ask(client, h, number).json()["error"]["code"] == "REPLACEMENT_EXISTS"
    _, other, _ = customer(client)
    assert client.get(f"{API}/me/replacements/{ref}", headers=other).status_code == 404
    assert client.get(f"{API}/me/replacements", headers=other).json()["data"] == []
    mine = client.get(f"{API}/me/replacements/{ref}", headers=h).json()["data"]
    assert "internalNote" not in mine and "history" not in mine
    evidence_url = mine["evidence"][0]["url"]
    got = download(client, client.get(evidence_url, headers=h))
    assert got.content == PNG and got.headers["content-type"] == "image/png"
    assert client.get(evidence_url, headers=other).status_code == 404
    eid = mine["evidence"][0]["id"]
    assert download(client, client.get(f"{API}/admin/replacements/evidence/{eid}", headers=admin)).content == PNG
    _, support = staff_login(client, "support@aeroparthub.co")
    assert client.get(f"{API}/admin/replacements/evidence/{eid}", headers=support).status_code == 403


def test_uploads_are_checked_by_content_and_size_and_cannot_be_borrowed(client, admin, monkeypatch):
    from config import AppConfig

    _, h, number, _ = delivered_order(client, admin)
    assert upload(client, h, b"<svg onload=alert(1)>").json()["error"]["code"] == "UNSUPPORTED_FILE"
    monkeypatch.setattr(AppConfig.get(), "evidence_max_bytes", 32)
    assert upload(client, h).status_code == 413
    monkeypatch.undo()
    _, thief, _ = customer(client)
    stolen = upload(client, thief).json()["data"]["id"]
    line = detail(client, h, number)["lines"][0]["id"]
    r = client.post(f"{API}/me/replacements", json={"orderNumber": number, "orderLineId": line, "reason": "product_fault", "description": "The unit does not power on.", "evidenceIds": [stolen]}, headers=h)
    assert r.json()["error"]["code"] == "EVIDENCE_NOT_FOUND"
    assert client.get(f"{API}/me/replacements", headers=h).json()["data"] == []  # nothing half-created


def test_information_round_trip_and_rejection(client, admin):
    email, h, number, _, ref = requested(client, admin)
    assert review(client, admin, ref, "request-information", message="Please send a photo of the label", internalNote="INTERNAL check serial").json()["data"]["status"] == "information_needed"
    assert client.get(f"{API}/me/replacements/{ref}", headers=h).json()["data"]["message"] == "Please send a photo of the label"
    assert "INTERNAL" not in client.get(f"{API}/me/replacements/{ref}", headers=h).text
    assert "INTERNAL" not in client.get(f"{API}/me/orders/{number}", headers=h).text
    r = client.post(f"{API}/me/replacements/{ref}/information", json={"message": "Attached", "evidenceIds": [upload(client, h).json()["data"]["id"]]}, headers=h)
    assert r.json()["data"]["status"] == "requested" and len(r.json()["data"]["evidence"]) == 2
    assert review(client, admin, ref, "reject").status_code == 422  # a reason is required
    assert review(client, admin, ref, "reject", message="Physical damage is not covered").json()["data"]["status"] == "rejected"
    assert review(client, admin, ref, "approve").json()["error"]["code"] == "INVALID_TRANSITION"
    assert len(mails(email, "replacement_update")) == 3  # received, information needed, rejected
    assert ask(client, h, number).status_code == 201  # a rejected request does not block a new one


def test_approval_creates_one_free_linked_order_that_ships_like_any_other(client, admin, db):
    email, h, number, (p,), ref = requested(client, admin)
    assert stock_of(db, p["id"]) == (19, 0)
    invoices_before = db.execute(text("SELECT count(*) FROM invoices")).scalar_one()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: review(client, admin, ref, "approve"), range(4)))
    assert {r.status_code for r in results} == {200}
    assert len({r.json()["data"]["replacementOrderNumber"] for r in results}) == 1
    new_number = results[0].json()["data"]["replacementOrderNumber"]
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM orders WHERE kind = 'replacement' AND replaces_order_id = (SELECT id FROM orders WHERE order_number = :n)"), {"n": number}).scalar_one() == 1
    assert stock_of(db, p["id"]) == (19, 1)

    d = detail(client, h, new_number)
    assert (d["kind"], d["status"], d["paymentStatus"], d["totalPaise"], d["replacesOrderNumber"]) == ("replacement", "processing", "not_required", 0, number)
    assert client.get(f"{API}/me/orders/{new_number}/reorder", headers=h).json()["error"]["code"] == "NOT_REORDERABLE"
    assert move(client, admin, new_number, "packed").status_code == 200
    r = ship(client, admin, new_number)
    assert r.status_code == 201
    assert client.get(f"{API}/me/replacements/{ref}", headers=h).json()["data"]["status"] == "fulfilled"
    assert stock_of(db, p["id"]) == (18, 0)
    assert db.execute(text("SELECT delta FROM stock_ledger WHERE product_id = :p AND type = 'replacement_dispatch'"), {"p": p["id"]}).scalar_one() == -1
    assert scan(client, admin, new_number, r.json()["data"]["shipments"][0]["id"], "delivered").json()["data"]["status"] == "delivered"
    assert db.execute(text("SELECT count(*) FROM invoices")).scalar_one() == invoices_before  # no second invoice
    original = detail(client, h, number)
    assert original["replacementRequests"][0]["replacementOrderNumber"] == new_number and original["replacementRequests"][0]["invoiceNumber"] == original["invoice"]["number"]
    assert original["lines"][0]["canRequestReplacement"] is False  # the one unit has been replaced


def test_out_of_stock_waits_then_resumes(client, admin, db):
    product = make_product(client, admin, stock=1)
    email, h, number, _, ref = requested(client, admin, products=[product])
    r = review(client, admin, ref, "approve")
    assert r.status_code == 200 and r.json()["data"]["status"] == "stock_waiting" and r.json()["data"]["replacementOrderNumber"] is None
    assert "back in stock" in mails(email, "replacement_update")[-1].text
    assert review(client, admin, ref, "approve").json()["data"]["status"] == "stock_waiting"
    assert detail(client, h, number)["status"] == "delivered"  # never an on-hold order
    db.execute(text("UPDATE inventory_levels SET on_hand = 2 WHERE product_id = :p"), {"p": product["id"]})
    db.commit()
    r = review(client, admin, ref, "approve")
    assert r.json()["data"]["status"] == "approved" and r.json()["data"]["replacementOrderNumber"]
    assert stock_of(db, product["id"]) == (2, 1)


def test_cancelled_replacement_order_returns_the_request_to_review(client, admin, db):
    _, h, number, (p,), ref = requested(client, admin)
    first = review(client, admin, ref, "approve").json()["data"]["replacementOrderNumber"]
    assert client.post(f"{API}/me/orders/{first}/cancel", json={"reason": "not allowed"}, headers=h).status_code == 409
    assert client.post(f"{API}/admin/orders/{first}/cancel", json={"reason": "wrong variant picked"}, headers=admin).status_code == 200
    assert client.get(f"{API}/me/replacements/{ref}", headers=h).json()["data"]["status"] == "requested"
    assert stock_of(db, p["id"]) == (19, 0)
    second = review(client, admin, ref, "approve").json()["data"]["replacementOrderNumber"]
    assert second and second != first


def test_reverse_pickup_and_admin_queue(client, admin):
    email, h, number, _, ref = requested(client, admin)
    pickup = {"awb": uid("RVP")}
    assert review(client, admin, ref, "reverse-pickup", **pickup).status_code == 409  # not approved yet
    review(client, admin, ref, "approve")
    r = review(client, admin, ref, "reverse-pickup", **pickup)
    assert r.status_code == 201 and r.json()["data"]["reversePickup"]["awb"] == pickup["awb"] and r.json()["data"]["reversePickup"]["kind"] == "reverse_pickup"
    assert review(client, admin, ref, "reverse-pickup", awb=uid("RVP")).json()["error"]["code"] == "PICKUP_EXISTS"
    sid = r.json()["data"]["reversePickup"]["id"]
    assert scan(client, admin, number, sid, "delivered").json()["data"]["status"] == "delivered"  # the original order is unaffected
    queue = client.get(f"{API}/admin/replacements", params={"q": ref, "status": "approved"}, headers=admin).json()["data"]
    assert [x["reference"] for x in queue] == [ref] and queue[0]["customer"]["email"] == email and queue[0]["history"]


def test_no_refund_route_exists(app):
    assert not [path for path in app.openapi()["paths"] if "refund" in path.lower()]
