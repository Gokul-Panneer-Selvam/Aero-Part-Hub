"""M12 — compliance and legal: policy pages, DGCA notes, privacy rights (FR-056, FR-077..FR-080, NFR-005)."""
from datetime import date, timedelta

from conftest import customer_login, register_customer, staff_login
from helpers import API, add_address, add_to_cart, make_product, uid, download
from sqlalchemy import text
from test_orders import customer, mails, new_order, pay

BODY = "# Test policy\n\nThis is the policy text written by the owner and reviewed by a lawyer, long enough to publish."


def public(client, slug):
    return client.get(f"{API}/policies/{slug}")


def draft(client, admin, slug, body=BODY, **over):
    r = client.put(f"{API}/admin/policies/{slug}/draft", json={"title": f"{slug.title()} Policy", "body": body, "changeNote": "Test", **over}, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()["data"]


def publish(client, admin, slug, by="A. Lawyer, Lex & Co", on=None, expect=200):
    r = client.post(f"{API}/admin/policies/{slug}/publish", json={"legalReviewedBy": by, "legalReviewedOn": (on or date.today()).isoformat()}, headers=admin)
    assert r.status_code == expect, r.text
    return r.json()["data"] if r.status_code < 400 else r.json()


def set_notes(client, admin, pid, notes):
    etag = client.get(f"{API}/admin/products/{pid}", headers=admin).headers["etag"]
    r = client.patch(f"{API}/admin/products/{pid}", json={"complianceNotes": notes}, headers={**admin, "If-Match": etag})
    assert r.status_code == 200, r.text


def drone_id(db):
    return db.execute(text("SELECT p.id FROM products p JOIN categories c ON c.id = p.category_id WHERE c.slug = 'drones' AND p.publication = 'on_sale' ORDER BY p.sku LIMIT 1")).scalar_one()


# ───────────────────────── policy pages (FR-078, FR-079, FR-080) ─────────────────────────
def test_policy_pages_are_listed_with_links_and_dates(client):
    r = client.get(f"{API}/policies")
    assert r.status_code == 200
    pages = {p["slug"]: p for p in r.json()["data"]}
    assert set(pages) == {"privacy", "returns", "shipping"}
    assert "checkout" in pages["returns"]["linkedFrom"] and "product" in pages["returns"]["linkedFrom"] and "footer" in pages["privacy"]["linkedFrom"] and "checkout" in pages["shipping"]["linkedFrom"]
    assert pages["privacy"]["lastUpdated"] == date.today().isoformat() and pages["privacy"]["url"].endswith("/policies/privacy")
    assert client.get(f"{API}/policies/terms").status_code == 404


def test_pages_state_what_the_shop_really_does(client, admin):
    ret = public(client, "returns").json()["data"]
    assert ret["title"] == "Return Policy" and ret["lastUpdated"] and ret["version"] == 1
    facts = {f["label"]: f["value"] for f in ret["facts"]}
    assert "does not refund" in facts["Remedy"] and "7 days" in facts["Window"]
    ship = {f["label"]: f["value"] for f in public(client, "shipping").json()["data"]["facts"]}
    assert "3 to 7 days" in ship["Delivery time"] and "Free above Rs. 5,000" in ship["Charges"] and ship["Cash on delivery"].startswith("Not available") and "Checkout checks your PIN code" in ship["Restricted areas"]
    current = client.get(f"{API}/admin/settings/shipping", headers=admin).json()["data"]
    changed = {**current, "freeShippingThresholdPaise": 300000, "etaDays": {"min": 2, "max": 4}, "unserviceablePincodePrefixes": ["79", "78"]}
    assert client.put(f"{API}/admin/settings/shipping", json=changed, headers=admin).status_code == 200
    try:
        ship = {f["label"]: f["value"] for f in public(client, "shipping").json()["data"]["facts"]}
        assert "2 to 4 days" in ship["Delivery time"] and "Free above Rs. 3,000" in ship["Charges"] and "2 PIN code area(s)" in ship["Restricted areas"]  # the page follows the settings
    finally:
        assert client.put(f"{API}/admin/settings/shipping", json=current, headers=admin).status_code == 200
    assert "erase" in {f["label"]: f["value"] for f in public(client, "privacy").json()["data"]["facts"]}["Your rights"]


def test_policy_workflow_draft_review_publish_and_history(client, admin, db):
    overview = {p["slug"]: p for p in client.get(f"{API}/admin/policies", headers=admin).json()["data"]}
    assert overview["returns"]["published"]["version"] == 1 and overview["returns"]["needsAttention"] is True and overview["returns"]["legalReviewed"] is False  # starter text is flagged
    starter = client.get(f"{API}/admin/policies/returns/starter", headers=admin).json()["data"]
    assert starter["title"] == "Return Policy" and "Replacement, not refund" in starter["body"]
    before = public(client, "returns").json()["data"]
    d = draft(client, admin, "returns", body=BODY.replace("Test policy", "Returns v2"), effectiveOn=(date.today() + timedelta(days=3)).isoformat())
    assert d["status"] == "draft" and d["version"] == 2
    assert public(client, "returns").json()["data"]["body"] == before["body"]  # a draft is invisible
    assert draft(client, admin, "returns", body=BODY.replace("Test policy", "Returns v2 edited"))["version"] == 2  # editing keeps the same draft
    assert publish(client, admin, "returns", on=date.today() + timedelta(days=1), expect=422)["error"]["code"] == "INVALID_REVIEW_DATE"
    assert client.post(f"{API}/admin/policies/returns/publish", json={"legalReviewedBy": "", "legalReviewedOn": date.today().isoformat()}, headers=admin).status_code == 422
    assert client.post(f"{API}/admin/policies/returns/publish", json={}, headers=admin).status_code == 422  # the reviewer is required
    done = publish(client, admin, "returns")
    assert done["status"] == "published" and done["legalReviewedBy"] == "A. Lawyer, Lex & Co" and done["publishedAt"]
    page = public(client, "returns").json()["data"]
    assert page["version"] == 2 and "Returns v2 edited" in page["body"] and page["facts"]
    ov = {p["slug"]: p for p in client.get(f"{API}/admin/policies", headers=admin).json()["data"]}["returns"]
    assert ov["legalReviewed"] is True and ov["needsAttention"] is False and ov["draft"] is None
    versions = client.get(f"{API}/admin/policies/returns/versions", headers=admin).json()["data"]
    assert [(v["version"], v["status"]) for v in versions] == [(2, "published"), (1, "archived")] and "body" not in versions[0]
    assert "Replacement, not refund" in client.get(f"{API}/admin/policies/returns/versions/1", headers=admin).json()["data"]["body"]  # the old text is kept
    assert client.get(f"{API}/admin/policies/returns/versions/9", headers=admin).status_code == 404
    assert publish(client, admin, "returns", expect=409)["error"]["code"] == "NO_DRAFT"
    draft(client, admin, "returns")
    assert client.delete(f"{API}/admin/policies/returns/draft", headers=admin).status_code == 204
    assert client.delete(f"{API}/admin/policies/returns/draft", headers=admin).status_code == 404
    assert public(client, "returns").json()["data"]["version"] == 2
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'policy.published' AND entity_ref = 'returns v2'")).scalar_one() == 1


def test_policy_validation_and_permissions(client, admin):
    assert client.put(f"{API}/admin/policies/privacy/draft", json={"title": "Privacy Policy", "body": "too short"}, headers=admin).status_code == 422
    assert client.put(f"{API}/admin/policies/terms/draft", json={"title": "Terms", "body": BODY}, headers=admin).status_code == 404
    assert client.put(f"{API}/admin/policies/privacy/draft", json={"title": "Privacy Policy", "body": BODY, "versionless": 1}, headers=admin).status_code == 422
    for who in ("inventory@aeroparthub.co", "orders@aeroparthub.co", "support@aeroparthub.co"):
        h = staff_login(client, who)[1]
        assert client.get(f"{API}/admin/policies", headers=h).status_code == 403
        assert client.put(f"{API}/admin/policies/privacy/draft", json={"title": "Privacy Policy", "body": BODY}, headers=h).status_code == 403
        assert client.post(f"{API}/admin/policies/privacy/publish", json={"legalReviewedBy": "x y", "legalReviewedOn": date.today().isoformat()}, headers=h).status_code == 403
    assert client.get(f"{API}/admin/policies").status_code == 401
    assert client.get(f"{API}/admin/policies", headers=customer(client)[1]).status_code in (401, 403)


# ───────────────────────── DGCA notes (FR-077) ─────────────────────────
def test_drone_pages_always_carry_a_prominent_dgca_notice(client, admin, db):
    pid = drone_id(db)
    own = db.execute(text("SELECT compliance_notes FROM products WHERE id = :p"), {"p": pid}).scalar_one()
    d = client.get(f"{API}/products/{pid}").json()["data"]
    assert d["dgca"]["applies"] is True and d["dgca"]["prominent"] is True and d["dgca"]["notes"] == own and d["dgca"]["source"] == "product"
    set_notes(client, admin, pid, "")
    try:
        d = client.get(f"{API}/products/{pid}").json()["data"]["dgca"]
        assert d["source"] == "default" and "Drone Rules, 2021" in d["notes"] and d["applies"] is True  # never a drone page without a notice
        gaps = client.get(f"{API}/admin/compliance/dgca/gaps", headers=admin).json()["data"]
        assert pid in [g["productId"] for g in gaps]
        set_notes(client, admin, pid, "Needs registration on Digital Sky if over 250 g.")
        d = client.get(f"{API}/products/{pid}").json()["data"]["dgca"]
        assert d["source"] == "product" and d["notes"].startswith("Needs registration")
        assert pid not in [g["productId"] for g in client.get(f"{API}/admin/compliance/dgca/gaps", headers=admin).json()["data"]]
    finally:
        set_notes(client, admin, pid, own)


def test_other_products_show_notes_only_when_they_have_them(client, admin):
    plain = make_product(client, admin)
    d = client.get(f"{API}/products/{plain['id']}").json()["data"]["dgca"]
    assert d == {"applies": False, "prominent": False, "notes": "", "source": None}
    noted = make_product(client, admin, complianceNotes="Lithium batteries: carry in a fire-safe bag.")
    d = client.get(f"{API}/products/{noted['id']}").json()["data"]["dgca"]
    assert d["applies"] is False and d["prominent"] is False and d["source"] == "product" and "fire-safe" in d["notes"]


def test_dgca_settings(client, admin):
    cur = client.get(f"{API}/admin/compliance/dgca", headers=admin).json()["data"]
    assert cur["dgcaCategorySlugs"] == ["drones"] and "DGCA" in cur["dgcaDefaultNote"]
    note = "Check the Digital Sky portal for the latest DGCA rules before flying this product."
    r = client.put(f"{API}/admin/compliance/dgca", json={"dgcaCategorySlugs": ["drones"], "dgcaDefaultNote": note}, headers=admin)
    assert r.status_code == 200 and r.json()["data"]["dgcaDefaultNote"] == note
    assert client.put(f"{API}/admin/compliance/dgca", json={"dgcaCategorySlugs": ["no-such-category"], "dgcaDefaultNote": note}, headers=admin).json()["error"]["code"] == "UNKNOWN_CATEGORY"
    assert client.put(f"{API}/admin/compliance/dgca", json={"dgcaCategorySlugs": ["drones"], "dgcaDefaultNote": "short"}, headers=admin).status_code == 422
    assert client.put(f"{API}/admin/compliance/dgca", json=cur, headers=admin).status_code == 200
    h = staff_login(client, "inventory@aeroparthub.co")[1]
    assert client.get(f"{API}/admin/compliance/dgca", headers=h).status_code == 403 and client.get(f"{API}/admin/compliance/dgca/gaps", headers=h).status_code == 403


# ───────────────────────── privacy rights (FR-078, FR-056) ─────────────────────────
def test_a_customer_can_download_their_data(client, admin, db):
    email, h, order, products = new_order(client, admin)
    pid = products[0]["id"]
    assert client.put(f"{API}/me/wishlist/{pid}", headers=h).status_code in (200, 204)
    assert client.post(f"{API}/quotes", json={"company": "Acme Drones", "contactName": "Asha Rao", "phone": "9845022148", "email": email, "productId": pid, "quantity": 5, "timeline": "flexible"}).status_code == 201
    r = download(client, client.get(f"{API}/me/data-export", headers=h))
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    d = r.json()
    assert d["profile"]["email"] == email and d["orders"][0]["orderNumber"] == order["orderNumber"] and d["addresses"] and d["wishlistProductIds"] == [pid]
    assert d["quotes"][0]["company"] == "Acme Drones" and d["notificationPreferences"] is None or "marketingEmail" in d["notificationPreferences"]
    assert "password" not in r.text.lower() and "passwordHash" not in r.text
    assert client.get(f"{API}/me/data-export").status_code == 401
    other = customer(client)[1]
    assert order["orderNumber"] not in client.get(f"{API}/me/data-export", headers=other).text  # only their own


def test_erasure_request_workflow(client, admin, db):
    email, h = f"{uid('er')}@example.com", None
    h = register_customer(client, email, "Erin Rao")[1]
    add_address(client, h)
    assert client.post(f"{API}/me/privacy-requests", json={"reason": "leaving"}, headers=h).status_code == 422  # must be confirmed
    assert client.post(f"{API}/me/privacy-requests", json={"confirm": False}, headers=h).status_code == 422
    r = client.post(f"{API}/me/privacy-requests", json={"confirm": True, "reason": "No longer needed"}, headers=h)
    assert r.status_code == 201, r.text
    req = r.json()["data"]
    assert req["status"] == "requested" and req["dueOn"] == (date.today() + timedelta(days=30)).isoformat() and req["overdue"] is False
    assert client.post(f"{API}/me/privacy-requests", json={"confirm": True}, headers=h).json()["error"]["code"] == "REQUEST_OPEN"
    assert [x["id"] for x in client.get(f"{API}/me/privacy-requests", headers=h).json()["data"]] == [req["id"]]
    assert "complete it by" in mails(email, "privacy_request_received")[-1].text
    assert any(m.template == "privacy_request_staff" and email in m.text for m in __import__("clients.email_client", fromlist=["MemoryEmailChannel"]).MemoryEmailChannel.sent)
    listed = client.get(f"{API}/admin/privacy-requests", params={"status": "requested"}, headers=admin).json()["data"]
    assert req["id"] in [x["id"] for x in listed]
    inv = staff_login(client, "inventory@aeroparthub.co")[1]
    assert client.get(f"{API}/admin/privacy-requests", headers=inv).status_code == 403 and client.post(f"{API}/admin/privacy-requests/{req['id']}/fulfil", headers=inv).status_code == 403
    assert client.get(f"{API}/admin/privacy-requests/{req['id']}/blockers", headers=admin).json()["data"] == []
    done = client.post(f"{API}/admin/privacy-requests/{req['id']}/fulfil", headers=admin)
    assert done.status_code == 200, done.text
    assert done.json()["data"]["status"] == "completed" and done.json()["data"]["customerEmail"] == "(erased)" and done.json()["data"]["handledBy"]
    assert client.post(f"{API}/admin/privacy-requests/{req['id']}/fulfil", headers=admin).json()["error"]["code"] == "REQUEST_CLOSED"
    assert customer_login(client, email)[0].status_code == 401  # the account is gone
    assert client.get(f"{API}/me", headers=h).status_code == 401  # and so are its sessions
    row = db.execute(text("SELECT full_name, email, phone, status, password_hash FROM customers WHERE email LIKE 'deleted-%' AND full_name = 'Deleted customer' ORDER BY updated_at DESC LIMIT 1")).one()
    assert row.status == "erased" and row.password_hash is None and row.email.endswith("@deleted.invalid")
    assert register_customer(client, email, "Erin Again")[0].status_code == 201  # the address can sign up afresh
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'privacy.erased'")).scalar_one() >= 1


def test_erasure_keeps_orders_and_removes_everything_else(client, admin, db):
    email, h, order, products = new_order(client, admin)
    pay(order["orderNumber"])
    pid = products[0]["id"]
    client.put(f"{API}/me/wishlist/{pid}", headers=h)
    client.post(f"{API}/me/devices", json={"token": f"ExponentPushToken[{uid('t').replace('-', '')}]", "platform": "ios"}, headers=h)
    client.put(f"{API}/me/notification-preferences", json={"marketingEmail": False}, headers=h)
    client.post(f"{API}/quotes", json={"company": "Erase Co", "contactName": "Erin Rao", "phone": "9845022148", "email": email, "productId": pid, "quantity": 2, "timeline": "flexible"})
    cid = db.execute(text("SELECT id FROM customers WHERE email = :e"), {"e": email}).scalar_one()
    req = client.post(f"{API}/me/privacy-requests", json={"confirm": True}, headers=h).json()["data"]
    blockers = client.get(f"{API}/admin/privacy-requests/{req['id']}/blockers", headers=admin).json()["data"]
    assert [(b["kind"], b["reference"]) for b in blockers] == [("order", order["orderNumber"])]  # a paid order still on its way
    refused = client.post(f"{API}/admin/privacy-requests/{req['id']}/fulfil", headers=admin)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "OPEN_OBLIGATIONS" and refused.json()["error"]["details"][0]["message"] == order["orderNumber"]
    db.execute(text("UPDATE orders SET status = 'delivered' WHERE order_number = :n"), {"n": order["orderNumber"]})
    db.commit()
    assert client.post(f"{API}/admin/privacy-requests/{req['id']}/fulfil", headers=admin).status_code == 200
    db.rollback()
    q = lambda sql: db.execute(text(sql), {"c": cid, "e": email}).scalar_one()
    assert q("SELECT count(*) FROM orders WHERE customer_id = :c") == 1  # records the law requires stay
    assert q("SELECT shipping_address->>'recipient' IS NOT NULL FROM orders WHERE customer_id = :c") is True
    assert q("SELECT count(*) FROM wishlist_items WHERE customer_id = :c") == 0 and q("SELECT count(*) FROM push_devices WHERE owner_id = :c") == 0
    assert q("SELECT count(*) FROM notification_preferences WHERE customer_id = :c") == 0 and q("SELECT count(*) FROM consent_events WHERE customer_id = :c") == 0
    assert q("SELECT count(*) FROM notifications WHERE lower(recipient) = :e") == 0 and q("SELECT count(*) FROM sessions WHERE subject_id = :c") == 0
    assert q("SELECT count(*) FROM addresses WHERE customer_id = :c AND line1 <> 'Removed'") == 0
    assert q("SELECT count(*) FROM quote_requests WHERE company = 'Erase Co' AND email = 'deleted-' || :c || '@deleted.invalid' AND contact_name = 'Removed'") == 1
    assert q("SELECT count(*) FROM privacy_requests WHERE customer_email = :e") == 0  # the request no longer holds the address


def test_a_request_can_be_rejected_and_overdue_ones_are_flagged(client, admin, db):
    email, h, _ = customer(client)
    req = client.post(f"{API}/me/privacy-requests", json={"confirm": True}, headers=h).json()["data"]
    db.execute(text("UPDATE privacy_requests SET due_on = current_date - 1 WHERE id = :i"), {"i": req["id"]})
    db.commit()
    got = [x for x in client.get(f"{API}/admin/privacy-requests", headers=admin).json()["data"] if x["id"] == req["id"]][0]
    assert got["overdue"] is True
    assert client.post(f"{API}/admin/privacy-requests/{req['id']}/reject", json={"note": "x"}, headers=admin).status_code == 422
    rej = client.post(f"{API}/admin/privacy-requests/{req['id']}/reject", json={"note": "Could not verify the account owner"}, headers=admin).json()["data"]
    assert rej["status"] == "rejected" and rej["outcomeNote"].startswith("Could not verify")
    assert client.get(f"{API}/me", headers=h).status_code == 200  # nothing was erased
    assert client.post(f"{API}/me/privacy-requests", json={"confirm": True}, headers=h).status_code == 201  # they may ask again
    assert client.post(f"{API}/admin/privacy-requests/prq_nope/fulfil", headers=admin).status_code == 404


# ───────────────────────── payments data (NFR-005) ─────────────────────────
def test_no_card_data_columns_exist_anywhere(db):
    cols = db.execute(text("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'public'")).all()
    risky = [(t, c) for t, c in cols if any(k in c.lower() for k in ("card", "cvv", "cvc", "pan_number", "expiry", "pin_block")) and not (t == "policy_versions")]
    assert risky == []
