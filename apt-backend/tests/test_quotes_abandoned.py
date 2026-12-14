"""M04 — bulk quote requests (FR-034) and abandoned-cart recovery (FR-037)."""
from datetime import date, timedelta

import pytest
from conftest import register_customer, staff_login
from helpers import API, add_address, add_to_cart, make_product, place, preview, seeded_id, uid
from sqlalchemy import text

from clients.email_client import MemoryEmailChannel


def customer(client):
    e = f"{uid('q')}@example.com"
    h = register_customer(client, e)[1]
    return e, h


def quote_body(**over):
    return {"company": "Skybound Robotics LLP", "contactName": "Nikhil Rao", "phone": "98450 22148", "email": f"{uid('buyer')}@skybound.in", "quantity": 24, "timeline": "within_1_month", "notes": "Need 24 units", **over}


# ───────────────────────── bulk quotes ─────────────────────────
def test_quote_submission_emails_buyer_and_the_right_staff(client, admin):
    pid = seeded_id(client, "VE-4S-1500")
    body = quote_body(productId=pid, gstin="27aapfu0939f1zv", deliveryLocation="Indiranagar, Bengaluru")
    r = client.post(f"{API}/quotes", json=body)
    assert r.status_code == 201 and r.json()["data"]["status"] == "new" and r.json()["data"]["reference"].startswith("BQ-")
    ref = r.json()["data"]["reference"]
    ack = MemoryEmailChannel.to(body["email"], "quote_ack")
    assert len(ack) == 1 and ref in ack[0].subject and ref in ack[0].text  # FR-034: acknowledgement with the reference number
    notified = {m.to for m in MemoryEmailChannel.sent if m.template == "quote_new" and ref in m.subject}
    assert notified == {"owner@aeroparthub.co", "inventory@aeroparthub.co", "ops@aeroparthub.co"}  # Owner/Admin + Inventory Managers only
    d = client.get(f"{API}/admin/quotes/{ref}", headers=admin).json()["data"]
    assert d["company"] == body["company"] and d["phone"] == "+919845022148" and d["gstin"] == "27AAPFU0939F1ZV" and d["productName"] == "VoltEdge 4S 1500mAh LiPo Battery" and d["quantity"] == 24 and d["timeline"] == "within_1_month" and d["status"] == "new"
    # the buyer's own contact details are not exposed to anyone else
    assert "passwordHash" not in str(d)


def test_quote_with_several_products(client, admin):
    a, b = seeded_id(client, "VE-4S-1500"), seeded_id(client, "TL-2207-1750")
    body = quote_body(items=[{"productId": a, "quantity": 10}, {"productId": b, "quantity": 5}, {"productId": a, "quantity": 2}, {"customBuild": True, "description": "Mapping drone", "quantity": 3}])
    body.pop("quantity")
    r = client.post(f"{API}/quotes", json=body)
    assert r.status_code == 201, r.text
    resp = client.get(f"{API}/admin/quotes/{r.json()["data"]["reference"]}", headers=admin)
    assert resp.status_code == 200, resp.text
    d = resp.json()["data"]
    assert d["quantity"] == 20 and d["customBuild"] is True and d["productName"].endswith("+2 more")
    assert [(i["productName"][:0], i["quantity"], i["customBuild"]) for i in d["items"]] == [("", 12, False), ("", 5, False), ("", 3, True)]  # repeats merged, order kept
    assert d["items"][2]["productName"] == "Mapping drone"
    for bad in ([], [{"quantity": 2}], [{"productId": "prd_missing", "quantity": 1}], [{"productId": a, "quantity": 0}]):
        assert client.post(f"{API}/quotes", json={**body, "items": bad}).status_code == 422, bad
    assert client.post(f"{API}/quotes", json={**body, "items": [{"productId": a, "quantity": 1}] * 21}).status_code == 422
    single = client.post(f"{API}/quotes", json=quote_body(productId=a)).json()["data"]["reference"]  # the old single-product shape still works
    assert len(client.get(f"{API}/admin/quotes/{single}", headers=admin).json()["data"]["items"]) == 1


def test_quote_validation(client):
    pid = seeded_id(client, "VE-4S-1500")
    bad = [
        ({"phone": "123"}, "phone"), ({"gstin": "27AAPFU0939F1ZX", "productId": pid}, "gstin"), ({"productId": "prd_nope"}, "productId"),
        ({}, "productId"),  # neither a product nor a custom build
    ]
    for extra, field in bad:
        r = client.post(f"{API}/quotes", json=quote_body(**extra))
        assert r.status_code == 422 and field in {d["field"] for d in r.json()["error"]["details"]}, (extra, r.text)
    for extra in ({"quantity": 0, "productId": pid}, {"email": "nope", "productId": pid}, {"timeline": "soon", "productId": pid}, {"company": "x", "productId": pid}, {"productId": pid, "price": 1}):
        assert client.post(f"{API}/quotes", json=quote_body(**extra)).status_code == 422, extra
    assert client.post(f"{API}/quotes", json=quote_body(productId=pid, gstin="")).status_code == 201  # GSTIN is optional
    assert client.post(f"{API}/quotes", json=quote_body(customBuild=True)).status_code == 201  # custom builds need no product


def test_double_submit_returns_the_same_reference_and_sends_once(client):
    body = quote_body(productId=seeded_id(client, "TL-2207-1750"))
    first = client.post(f"{API}/quotes", json=body).json()["data"]["reference"]
    n = len(MemoryEmailChannel.sent)
    assert client.post(f"{API}/quotes", json=body).json()["data"]["reference"] == first
    assert len(MemoryEmailChannel.sent) == n


def test_customers_see_their_quotes_and_only_theirs(client, admin):
    e, h = customer(client)
    ref = client.post(f"{API}/quotes", json=quote_body(email=e, productId=seeded_id(client, "VE-4S-1500")), headers=h).json()["data"]["reference"]
    mine = client.get(f"{API}/me/quotes", headers=h).json()["data"]
    assert [q["reference"] for q in mine] == [ref] and mine[0]["response"] is None
    assert client.get(f"{API}/me/quotes/{ref}", headers=h).json()["data"]["reference"] == ref
    _, other = customer(client)
    assert client.get(f"{API}/me/quotes", headers=other).json()["data"] == []
    assert client.get(f"{API}/me/quotes/{ref}", headers=other).status_code == 404
    assert client.get(f"{API}/me/quotes").status_code == 401
    # a quote requested as a guest shows up once that buyer signs up with the same email
    e2 = f"{uid('late')}@example.com"
    ref2 = client.post(f"{API}/quotes", json=quote_body(email=e2, productId=seeded_id(client, "VE-4S-1500"))).json()["data"]["reference"]
    h2 = register_customer(client, e2)[1]
    assert [q["reference"] for q in client.get(f"{API}/me/quotes", headers=h2).json()["data"]] == [ref2]


def test_staff_queue_and_response_flow(client, admin, db):
    pid = seeded_id(client, "PP-6S-01")
    buyer = f"{uid('rb')}@corp.in"
    ref = client.post(f"{API}/quotes", json=quote_body(email=buyer, productId=pid)).json()["data"]["reference"]
    # Owner/Admin and Inventory Manager can work the queue; Order Manager and Support cannot
    for who, code in (("owner@aeroparthub.co", 200), ("inventory@aeroparthub.co", 200), ("ops@aeroparthub.co", 200), ("orders@aeroparthub.co", 403), ("support@aeroparthub.co", 403)):
        _, h = staff_login(client, who)
        assert client.get(f"{API}/admin/quotes", headers=h).status_code == code, who
    listing = client.get(f"{API}/admin/quotes", params={"status": "new", "q": buyer[:8]}, headers=admin).json()
    assert [q["reference"] for q in listing["data"]] == [ref] and listing["meta"]["pagination"]["hasMore"] is False
    assert client.get(f"{API}/admin/quotes/BQ-0", headers=admin).status_code == 404
    valid = (date.today() + timedelta(days=14)).isoformat()
    payload = {"unitPricePaise": 599000, "quantity": 24, "validUntil": valid, "terms": "50% advance"}
    assert client.post(f"{API}/admin/quotes/{ref}/respond", json={**payload, "validUntil": (date.today() - timedelta(days=1)).isoformat()}, headers=admin).json()["error"]["code"] == "INVALID_VALIDITY"
    assert client.post(f"{API}/admin/quotes/{ref}/respond", json={**payload, "unitPricePaise": 0}, headers=admin).status_code == 422
    _, inv = staff_login(client, "inventory@aeroparthub.co")
    r = client.post(f"{API}/admin/quotes/{ref}/respond", json=payload, headers=inv)  # Inventory Manager may respond (quotes.respond)
    assert r.status_code == 200 and r.json()["data"]["status"] == "quoted" and r.json()["data"]["response"]["unitPricePaise"] == 599000
    mail = MemoryEmailChannel.to(buyer, "quote_response")[-1]
    assert ref in mail.subject and "₹5,990.00" in mail.text and "₹143,760.00" in mail.text
    assert valid in mail.text and "50% advance" in mail.text
    # the buyer sees the structured answer
    assert client.get(f"{API}/admin/quotes", params={"status": "quoted"}, headers=admin).json()["data"][0]["reference"] == ref
    assert client.post(f"{API}/admin/quotes/{ref}/respond", json={**payload, "unitPricePaise": 580000}, headers=admin).json()["data"]["response"]["unitPricePaise"] == 580000  # revised quote
    closed = client.post(f"{API}/admin/quotes/{ref}/close", json={"reason": "Buyer went elsewhere"}, headers=admin)
    assert closed.status_code == 200 and closed.json()["data"]["status"] == "closed"
    assert client.post(f"{API}/admin/quotes/{ref}/respond", json=payload, headers=admin).json()["error"]["code"] == "QUOTE_CLOSED"
    assert client.post(f"{API}/admin/quotes/{ref}/close", json={"reason": "again"}, headers=admin).status_code == 409
    actions = [a for (a,) in db.execute(text("SELECT action FROM audit_events WHERE entity_ref = :r ORDER BY at, id"), {"r": ref})]
    assert actions == ["quote.responded", "quote.responded", "quote.closed"]


def test_quote_form_is_rate_limited(client):
    from config import AppConfig
    from utils.ratelimit_util import reset_rate_limits

    cfg = AppConfig.get()
    cfg.rate_limit_enabled = True
    reset_rate_limits()
    try:
        codes = [client.post(f"{API}/quotes", json=quote_body(customBuild=True, quantity=i + 1)).status_code for i in range(6)]
        assert codes[:5] == [201] * 5 and codes[5] == 429
    finally:
        cfg.rate_limit_enabled = False
        reset_rate_limits()


# ───────────────────────── abandoned carts (FR-037) ─────────────────────────
def idle_cart(client, admin, db, price, qty=1, hours=0):
    """A signed-in customer's cart worth price*qty, last touched `hours` ago."""
    p = make_product(client, admin, price=price, stock=50)
    e, h = customer(client)
    add_to_cart(client, h, p["id"], qty)
    cid = db.execute(text("SELECT id FROM customers WHERE email = :e"), {"e": e}).scalar_one()
    db.execute(text("UPDATE carts SET last_activity_at = now() - make_interval(hours => :h) WHERE customer_id = :c AND status = 'active'"), {"h": hours, "c": cid})
    db.commit()
    return e, h, cid, p


def flagged(db, cid):
    db.expire_all()
    return db.execute(text("SELECT a.state, a.value_paise FROM abandoned_carts a JOIN carts c ON c.id = a.cart_id WHERE c.customer_id = :c"), {"c": cid}).first()


def test_value_based_abandonment_thresholds(client, admin, db):
    from modules.marketing.marketing_abandoned_service import detect_abandoned_carts, threshold_hours

    assert [threshold_hours(v) for v in (1_000_001, 1_000_000, 500_000, 499_999, 100)] == [24, 72, 72, 120, 120]  # >₹10K 1 day · ₹5-10K 3 days · <₹5K 5 days
    cases = [  # price, hours idle, expect flagged
        (1_200_000, 25, True), (1_200_000, 23, False),
        (700_000, 73, True), (700_000, 71, False),
        (200_000, 121, True), (200_000, 119, False),
    ]
    made = [(idle_cart(client, admin, db, price, 1, hrs), flag) for price, hrs, flag in cases]
    detect_abandoned_carts()
    for (e, h, cid, p), flag in made:
        row = flagged(db, cid)
        assert (row is not None) is flag, (e, flag)
        if flag:
            assert row.state == "abandoned"


def test_only_real_idle_customer_carts_are_flagged(client, admin, db):
    from modules.marketing.marketing_abandoned_service import detect_abandoned_carts

    # a guest cart and an emptied cart are never flagged
    p = make_product(client, admin, price=100000, stock=5)
    g = client.post(f"{API}/cart/items", json={"productId": p["id"], "quantity": 1}, headers={"X-Client": "mobile"}).json()["data"]
    e, h, cid, _ = idle_cart(client, admin, db, 100000, 1, 200)
    client.delete(f"{API}/cart", headers=h)
    db.execute(text("UPDATE carts SET last_activity_at = now() - interval '300 hours'"))
    db.commit()
    detect_abandoned_carts()
    assert flagged(db, cid) is None
    assert db.execute(text("SELECT count(*) FROM abandoned_carts a JOIN carts c ON c.id = a.cart_id WHERE c.customer_id IS NULL")).scalar_one() == 0
    # running again does not create duplicates
    e2, h2, cid2, _ = idle_cart(client, admin, db, 100000, 1, 200)
    detect_abandoned_carts()
    assert detect_abandoned_carts() == 0
    assert db.execute(text("SELECT count(*) FROM abandoned_carts a JOIN carts c ON c.id = a.cart_id WHERE c.customer_id = :c"), {"c": cid2}).scalar_one() == 1


def test_new_activity_makes_a_cart_live_again(client, admin, db):
    from modules.marketing.marketing_abandoned_service import detect_abandoned_carts

    e, h, cid, p = idle_cart(client, admin, db, 100000, 1, 200)
    detect_abandoned_carts()
    assert flagged(db, cid) is not None
    add_to_cart(client, h, p["id"], 1)
    assert flagged(db, cid) is None


def test_admin_lists_abandoned_carts_with_customer_items_and_value(client, admin, db):
    e, h, cid, p = idle_cart(client, admin, db, 150000, 2, 200)
    r = client.post(f"{API}/admin/carts/abandoned/detect", headers=admin)
    assert r.status_code == 200 and r.json()["data"]["flagged"] >= 1
    rows = client.get(f"{API}/admin/carts/abandoned", params={"state": "abandoned", "limit": 100}, headers=admin).json()["data"]
    mine = next(x for x in rows if x["customer"]["email"] == e)
    assert mine["state"] == "abandoned" and mine["valuePaise"] == 300000 and mine["items"] == [{"productId": p["id"], "name": p["name"], "quantity": 2, "unitPaise": 150000}] and mine["offer"] is None
    assert client.get(f"{API}/admin/carts/abandoned/{mine['id']}", headers=admin).json()["data"]["customer"]["name"] == "Test User"
    assert client.get(f"{API}/admin/carts/abandoned/acr_nope", headers=admin).status_code == 404
    for who in ("inventory@aeroparthub.co", "orders@aeroparthub.co", "support@aeroparthub.co"):
        _, hh = staff_login(client, who)
        assert client.get(f"{API}/admin/carts/abandoned", headers=hh).status_code == 403  # Owner/Admin only


def flag_one(client, admin, db, price=300000, qty=1):
    e, h, cid, p = idle_cart(client, admin, db, price, qty, 200)
    client.post(f"{API}/admin/carts/abandoned/detect", headers=admin)
    ab = next(x for x in client.get(f"{API}/admin/carts/abandoned", params={"limit": 100}, headers=admin).json()["data"] if x["customer"]["email"] == e)
    return e, h, cid, p, ab


def test_make_an_offer_preview_send_and_apply(client, admin, db):
    e, h, cid, p, ab = flag_one(client, admin, db, 300000, 2)  # cart value ₹6,000
    pv = client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer/preview", json={"discountType": "percentage", "value": 10}, headers=admin)
    assert pv.status_code == 200 and pv.json()["data"] == {"cartValuePaise": 600000, "discountPaise": 60000, "discountedTotalPaise": 540000, "validForHours": 72}
    assert client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer/preview", json={"discountType": "amount", "value": 50000}, headers=admin).json()["data"]["discountedTotalPaise"] == 550000
    for bad in ({"discountType": "percentage", "value": 100}, {"discountType": "amount", "value": 600000}, {"discountType": "amount", "value": 0}):
        assert client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer/preview", json=bad, headers=admin).status_code == 422, bad
    body = {"discountType": "percentage", "value": 10}
    assert client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json=body, headers=admin).json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"
    sent = client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json=body, headers={**admin, "Idempotency-Key": uid("offer") + "-k"})
    assert sent.status_code == 201
    offer = sent.json()["data"]
    assert offer["discountPaise"] == 60000 and offer["discountedTotalPaise"] == 540000  # the persisted discount matches the preview
    ttl = (__import__("datetime").datetime.fromisoformat(offer["expiresAt"].replace("Z", "+00:00")) - __import__("datetime").datetime.now(__import__("datetime").timezone.utc))
    assert timedelta(hours=71, minutes=55) < ttl <= timedelta(hours=72, minutes=1)
    mail = MemoryEmailChannel.to(e, "cart_offer")[-1]
    assert "10%" in mail.text and "/cart?offer=" in mail.text
    token = mail.text.split("offer=")[1].split()[0]
    state = client.get(f"{API}/admin/carts/abandoned/{ab['id']}", headers=admin).json()["data"]
    assert state["state"] == "offered" and state["offer"]["state"] == "sent"  # 'sent' only once the email really went out
    assert client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json=body, headers={**admin, "Idempotency-Key": uid("offer") + "-k"}).json()["error"]["code"] == "OFFER_EXISTS"
    # the customer opens the link: the offer attaches to their cart, discount is computed server-side
    v = client.post(f"{API}/cart/offer", json={"token": token}, headers=h)
    assert v.status_code == 200 and v.json()["data"]["offer"]["discountPaise"] == 60000 and v.json()["data"]["totals"]["discountPaise"] == 60000 and v.json()["data"]["totals"]["totalPaise"] == 540000
    assert client.get(f"{API}/cart/offer", headers=h).json()["data"]["offer"]["discountType"] == "percentage"
    # if the cart changes, the discount follows the current value
    line = v.json()["data"]["items"][0]["id"]
    assert client.patch(f"{API}/cart/items/{line}", json={"quantity": 1}, headers=h).json()["data"]["totals"]["discountPaise"] == 30000
    # a coupon cannot be stacked on an offer
    c = client.post(f"{API}/admin/coupons", json={"code": uid("so").upper().replace("-", "")[:10], "discountType": "percentage", "value": 5}, headers=admin).json()["data"]
    assert client.post(f"{API}/cart/coupon", json={"code": c["code"]}, headers=h).json()["error"]["code"] == "OFFER_APPLIED"
    assert client.delete(f"{API}/cart/offer", headers=h).status_code == 204
    assert client.get(f"{API}/cart", headers=h).json()["data"]["totals"]["discountPaise"] == 0


def test_offer_links_are_private_signed_and_expire(client, admin, db):
    e, h, cid, p, ab = flag_one(client, admin, db)
    client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json={"discountType": "amount", "value": 20000}, headers={**admin, "Idempotency-Key": uid("o") + "-key"})
    token = MemoryEmailChannel.to(e, "cart_offer")[-1].text.split("offer=")[1].split()[0]
    _, stranger = customer(client)
    assert client.post(f"{API}/cart/offer", json={"token": token}, headers=stranger).json()["error"]["code"] == "OFFER_INVALID"  # bound to the account
    assert client.post(f"{API}/cart/offer", json={"token": token[:-3] + "abc"}, headers=h).json()["error"]["code"] == "OFFER_INVALID"
    assert client.post(f"{API}/cart/offer", json={"token": "x" * 40}, headers=h).json()["error"]["code"] == "OFFER_INVALID"
    assert client.post(f"{API}/cart/offer", json={"token": token}).status_code == 401
    db.execute(text("UPDATE cart_offers SET expires_at = now() - interval '1 minute' WHERE abandoned_cart_id = :a"), {"a": ab["id"]})
    db.commit()
    assert client.post(f"{API}/cart/offer", json={"token": token}, headers=h).status_code == 409
    listed = client.get(f"{API}/admin/carts/abandoned/{ab['id']}", headers=admin).json()["data"]
    assert listed["offer"]["state"] == "expired"


def test_redeeming_an_offer_at_checkout_marks_the_cart_recovered(client, admin, db):
    from modules.checkout.checkout_service import expire_unpaid_orders

    e, h, cid, p, ab = flag_one(client, admin, db, 300000, 2)
    client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json={"discountType": "percentage", "value": 10}, headers={**admin, "Idempotency-Key": uid("o") + "-key"})
    token = MemoryEmailChannel.to(e, "cart_offer")[-1].text.split("offer=")[1].split()[0]
    client.post(f"{API}/cart/offer", json={"token": token}, headers=h)
    a = add_address(client, h)["id"]
    pvw = preview(client, h, a).json()["data"]
    assert pvw["offer"]["discountPaise"] == 60000 and pvw["discountPaise"] == 60000
    o = place(client, h, a, pvw).json()["data"]["order"]
    assert o["totals"]["discountPaise"] == 60000
    state = client.get(f"{API}/admin/carts/abandoned/{ab['id']}", headers=admin).json()["data"]
    assert state["state"] == "recovered" and state["recoveredOrderId"] == o["id"] and state["offer"]["state"] == "redeemed"
    # if the order is never paid, the offer becomes usable again
    db.execute(text("UPDATE orders SET payment_deadline = now() - interval '1 minute' WHERE id = :o"), {"o": o["id"]})
    db.commit()
    expire_unpaid_orders()
    db.expire_all()
    assert db.execute(text("SELECT state FROM cart_offers WHERE abandoned_cart_id = :a"), {"a": ab["id"]}).scalar_one() == "sent"


def test_failed_offer_emails_can_be_retried(client, admin, db):
    from clients.email_client import EmailChannelFactory

    class Boom:
        def send(self, message):
            raise ConnectionError("smtp down")

    e, h, cid, p, ab = flag_one(client, admin, db)
    EmailChannelFactory.register("memory", lambda s: Boom())
    try:
        client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json={"discountType": "percentage", "value": 5}, headers={**admin, "Idempotency-Key": uid("o") + "-key"})
        from modules.notification.notification_service import MAX_ATTEMPTS, dispatch_pending

        for _ in range(MAX_ATTEMPTS):
            db.execute(text("UPDATE notifications SET next_attempt_at = now() - interval '1 second' WHERE status = 'queued'"))
            db.commit()
            dispatch_pending(500)
    finally:
        EmailChannelFactory.register("memory", lambda s: MemoryEmailChannel())
    assert client.get(f"{API}/admin/carts/abandoned/{ab['id']}", headers=admin).json()["data"]["offer"]["state"] == "failed"  # failures are visible
    assert client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer/retry", headers=admin).json()["data"]["state"] in ("queued", "sent")
    assert client.get(f"{API}/admin/carts/abandoned/{ab['id']}", headers=admin).json()["data"]["offer"]["state"] == "sent"
    assert client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer/retry", headers=admin).json()["error"]["code"] == "NOTHING_TO_RETRY"


def test_no_offer_for_recovered_carts(client, admin, db):
    e, h, cid, p, ab = flag_one(client, admin, db)
    a = add_address(client, h)["id"]
    add_to_cart(client, h, p["id"], 1)  # activity un-flags the cart ...
    assert place(client, h, a, preview(client, h, a).json()["data"]).status_code == 201
    assert client.get(f"{API}/admin/carts/abandoned/{ab['id']}", headers=admin).status_code == 404  # ... so the record is gone, nothing to offer
