"""M10 — notifications and messaging: order and shipping emails, cart offers, low-stock alerts, preferences and unsubscribe, push devices,
offer broadcasts, delivery receipts, retries and the outbox (FR-068..FR-072)."""
import hashlib
import hmac
import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from conftest import register_customer, staff_login
from helpers import API, make_product, uid
from sqlalchemy import text
from test_inventory import adjust, deliver
from test_orders import mails, new_order, packed_order, pay, scan, ship
from test_quotes_abandoned import flag_one

from config import AppConfig
from clients.email_client import MemoryEmailChannel
from clients.push_client import MemoryPushChannel, MemoryWhatsAppChannel, PushChannelFactory

SECRET = "receipt-secret"


@pytest.fixture(autouse=True)
def channels(monkeypatch):
    cfg = AppConfig.get()
    monkeypatch.setattr(cfg, "push_provider", "memory")
    monkeypatch.setattr(cfg, "whatsapp_provider", "none")
    monkeypatch.setattr(cfg, "notification_webhook_secret", SECRET)
    PushChannelFactory.reset()
    MemoryPushChannel.reset()
    MemoryWhatsAppChannel.reset()
    yield
    MemoryPushChannel.reset()
    MemoryWhatsAppChannel.reset()


def shopper(client, name="Test User"):
    email = f"{uid('nt')}@example.com"
    return email, register_customer(client, email, name)[1]


def token(n=None):
    return f"ExponentPushToken[{uid('tok').replace('-', '')}]"


def device(client, h, tok=None, platform="android"):
    tok = tok or token()
    r = client.post(f"{API}/me/devices", json={"token": tok, "platform": platform}, headers=h)
    assert r.status_code == 201, r.text
    return tok


def prefs(client, h, **changes):
    r = client.put(f"{API}/me/notification-preferences", json=changes, headers=h)
    assert r.status_code == 200, r.text
    return r.json()["data"]


def wishlist(client, h, pid):
    assert client.put(f"{API}/me/wishlist/{pid}", headers=h).status_code in (200, 201, 204)


def cid(db, email):
    return db.execute(text("SELECT id FROM customers WHERE email = :e"), {"e": email}).scalar_one()


def body(pid, channels=("email",), **over):
    return {"channels": list(channels), "audience": {"type": "wishlist_of", "productId": pid}, "title": "Weekend sale", "message": "Big savings on batteries this weekend.", **over}


def broadcast(client, admin, pid, channels=("email",), expect=201, key=None, **over):
    headers = {**admin, **({"Idempotency-Key": key} if key else {})}
    r = client.post(f"{API}/admin/broadcasts", json=body(pid, channels, **over), headers=headers)
    assert r.status_code == expect, r.text
    return r.json()["data"]


def audience(client, h_list, pid):
    for h in h_list:
        wishlist(client, h, pid)


# ───────────────────────── order and shipping emails (FR-068, FR-069) ─────────────────────────
def test_order_confirmation_has_items_total_delivery_estimate_and_a_tracking_link(client, admin):
    p = make_product(client, admin, price=100000)
    email, h, order, _ = new_order(client, admin, qty=2, products=[p])
    pay(order["orderNumber"])
    mail = mails(email, "order_confirmed")[-1]
    assert order["orderNumber"] in mail.subject and f"2 x {p['name']}" in mail.text and "Total: Rs." in mail.text and "Estimated delivery:" in mail.text
    assert f"/account/orders/{order['orderNumber']}" in mail.text and len(mails(email, "order_confirmed")) == 1


def test_shipping_emails_cover_every_milestone_once(client, admin):
    email, h, number, _ = packed_order(client, admin)
    sid = ship(client, admin, number, awb="MS-1001", trackingUrl="https://track.example.com/MS-1001").json()["data"]["shipments"][0]["id"]
    for status in ("in_transit", "in_transit", "exception", "in_transit", "out_for_delivery", "delivered"):
        assert scan(client, admin, number, sid, status).status_code == 200
    deliver()
    for template, phrase in (("order_shipped", "has been shipped"), ("order_in_transit", "is in transit"), ("order_out_for_delivery", "is out for delivery"), ("order_delivered", "has been delivered")):
        sent = mails(email, template)
        assert len(sent) == 1, template
        assert phrase in sent[0].text and "MS-1001" in sent[0].text and "https://track.example.com/MS-1001" in sent[0].text and number in sent[0].subject


def test_order_and_account_messages_ignore_promotional_opt_outs(client, admin):
    email, h, order, _ = new_order(client, admin)
    prefs(client, h, marketingEmail=False, marketingPush=False, marketingWhatsapp=False)
    pay(order["orderNumber"])
    assert len(mails(email, "order_confirmed")) == 1


# ───────────────────────── cart offers and low stock (FR-070, FR-071) ─────────────────────────
def test_cart_offer_email_lists_the_cart_links_to_it_and_can_be_unsubscribed_from(client, admin, db):
    e, h, c, p, ab = flag_one(client, admin, db, 300000, 2)
    r = client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json={"discountType": "percentage", "value": 10}, headers={**admin, "Idempotency-Key": uid("o") + "-key"})
    assert r.status_code == 201
    deliver()
    sent = [m for m in MemoryEmailChannel.sent if m.to == e and m.template == "cart_offer"][-1]
    assert f"2 x {p['name']}" in sent.text and "/cart" in sent.text and "10% off" in sent.text and "offer=" in sent.text and "Unsubscribe:" in sent.text
    assert sent.headers["List-Unsubscribe"].startswith("<http") and sent.headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"


def test_no_offer_goes_to_a_customer_who_opted_out(client, admin, db):
    e, h, c, p, ab = flag_one(client, admin, db, 300000, 1)
    prefs(client, h, marketingEmail=False)
    r = client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json={"discountType": "percentage", "value": 10}, headers={**admin, "Idempotency-Key": uid("o") + "-key"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "CUSTOMER_OPTED_OUT"
    assert client.get(f"{API}/admin/carts/abandoned/{ab['id']}", headers=admin).json()["data"]["state"] == "abandoned"
    prefs(client, h, marketingEmail=True)
    assert client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json={"discountType": "percentage", "value": 10}, headers={**admin, "Idempotency-Key": uid("o") + "-key"}).status_code == 201


def test_low_stock_alert_reaches_staff_phones_as_well_as_email(client, admin, db):
    from conftest import staff_login as login

    tok = token()
    assert client.post(f"{API}/admin/devices", json={"token": tok, "platform": "ios"}, headers=admin).status_code == 201
    p = make_product(client, admin, stock=6, stockThreshold=3)
    adjust(client, admin, p["id"], -4)
    deliver()
    pushes = [(t, m) for t, m in MemoryPushChannel.sent if tok in t]
    assert pushes and p["name"] in pushes[-1][1].title and "2 available" in pushes[-1][1].body
    assert client.request("DELETE", f"{API}/admin/devices", json={"token": tok}, headers=admin).status_code == 204
    before = len(MemoryPushChannel.sent)
    q = make_product(client, admin, stock=6, stockThreshold=3)
    adjust(client, admin, q["id"], -4)
    deliver()
    assert not any(tok in t for t, _ in MemoryPushChannel.sent[before:])  # the phone was unregistered
    assert client.post(f"{API}/admin/devices", json={"token": tok, "platform": "ios"}).status_code == 401
    assert login


# ───────────────────────── preferences, devices, unsubscribe (FR-072) ─────────────────────────
def test_preferences_follow_the_default_and_every_change_is_recorded(client, admin, monkeypatch):
    email, h = shopper(client)
    p = client.get(f"{API}/me/notification-preferences", headers=h).json()["data"]
    assert p["marketing"] == {"email": True, "push": True, "whatsapp": True} and p["availableChannels"] == {"email": True, "push": True, "whatsapp": False} and p["history"] == []
    after = prefs(client, h, marketingEmail=False, marketingPush=False)
    assert after["marketing"] == {"email": False, "push": False, "whatsapp": True}
    assert {(e["channel"], e["granted"], e["source"]) for e in after["history"]} == {("email", False, "profile"), ("push", False, "profile")}
    again = prefs(client, h, marketingEmail=False)
    assert len(again["history"]) == 2  # saving the same choice records nothing
    assert prefs(client, h, marketingEmail=True)["history"][0] == {**prefs(client, h, marketingEmail=True)["history"][0], "channel": "email", "granted": True}
    assert client.put(f"{API}/me/notification-preferences", json={}, headers=h).status_code == 422
    assert client.put(f"{API}/me/notification-preferences", json={"marketingSms": True}, headers=h).status_code == 422
    assert client.get(f"{API}/me/notification-preferences").status_code == 401
    monkeypatch.setattr(AppConfig.get(), "marketing_default_opt_in", False)
    _, fresh = shopper(client)
    assert client.get(f"{API}/me/notification-preferences", headers=fresh).json()["data"]["marketing"] == {"email": False, "push": False, "whatsapp": False}  # opt-in-first setting


def test_push_devices(client, admin):
    e1, h1 = shopper(client)
    e2, h2 = shopper(client)
    tok = device(client, h1)
    assert client.post(f"{API}/me/devices", json={"token": "not-a-token-at-all", "platform": "ios"}, headers=h1).json()["error"]["code"] == "INVALID_PUSH_TOKEN"
    assert client.post(f"{API}/me/devices", json={"token": tok, "platform": "windows"}, headers=h1).status_code == 422
    assert client.post(f"{API}/me/devices", json={"token": tok, "platform": "ios"}).status_code == 401
    assert device(client, h1, tok) == tok  # registering again is harmless
    device(client, h2, tok, "ios")  # the same phone, now signed in as someone else
    from sqlalchemy import select

    from clients.db_client import Database
    from schemas.notification_schema import PushDevice

    with Database.get_instance().session() as s:
        rows = s.execute(select(PushDevice).where(PushDevice.token == tok)).scalars().all()
        assert len(rows) == 1 and rows[0].owner_id != "" and rows[0].active
    assert client.request("DELETE", f"{API}/me/devices", json={"token": tok}, headers=h1).status_code == 204  # not theirs any more: nothing changes
    with Database.get_instance().session() as s:
        assert s.execute(select(PushDevice.active).where(PushDevice.token == tok)).scalar_one() is True
    assert client.request("DELETE", f"{API}/me/devices", json={"token": tok}, headers=h2).status_code == 204
    with Database.get_instance().session() as s:
        assert s.execute(select(PushDevice.active).where(PushDevice.token == tok)).scalar_one() is False


def test_unsubscribe_links_need_a_post_and_are_signed(client, admin, db):
    from modules.notification.notification_consent_service import unsubscribe_token

    email, h = shopper(client)
    customer_id = cid(db, email)
    tok = unsubscribe_token(customer_id, "email")
    info = client.get(f"{API}/notifications/unsubscribe", params={"token": tok})
    assert info.status_code == 200 and info.json()["data"] == {"channel": "email", "confirmRequired": True}
    assert client.get(f"{API}/me/notification-preferences", headers=h).json()["data"]["marketing"]["email"] is True  # opening the link did nothing
    r = client.post(f"{API}/notifications/unsubscribe", json={"token": tok})
    assert r.status_code == 200 and r.json()["data"] == {"channel": "email", "optedOut": True}
    p = client.get(f"{API}/me/notification-preferences", headers=h).json()["data"]
    assert p["marketing"] == {"email": False, "push": True, "whatsapp": True} and p["history"][0]["source"] == "unsubscribe_link"
    assert client.post(f"{API}/notifications/unsubscribe", json={"token": tok}).status_code == 200  # repeating it is fine
    email2, h2 = shopper(client)
    one = client.post(f"{API}/notifications/unsubscribe/one-click", params={"token": unsubscribe_token(cid(db, email2), "push")}, content=b"List-Unsubscribe=One-Click", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert one.status_code == 200 and client.get(f"{API}/me/notification-preferences", headers=h2).json()["data"]["marketing"]["push"] is False
    for bad in (tok[:-3] + "abc", "x" * 30, "a" * 20 + "." + "b" * 20):
        assert client.post(f"{API}/notifications/unsubscribe", json={"token": bad}).status_code == 400
    from modules.checkout.checkout_service import sign_preview

    expired = sign_preview({"k": "unsub", "u": customer_id, "ch": "email", "exp": 1})
    assert client.post(f"{API}/notifications/unsubscribe", json={"token": expired}).json()["error"]["code"] == "LINK_EXPIRED"
    wrong_kind = sign_preview({"k": "offer", "u": customer_id, "ch": "email", "exp": 9999999999})
    assert client.post(f"{API}/notifications/unsubscribe", json={"token": wrong_kind}).status_code == 400


# ───────────────────────── broadcasts (FR-072) ─────────────────────────
def test_preview_shows_each_channel_and_who_is_left_out(client, admin, db):
    p = make_product(client, admin)
    e1, h1 = shopper(client)
    e2, h2 = shopper(client)
    e3, h3 = shopper(client)
    audience(client, [h1, h2, h3], p["id"])
    device(client, h1)
    prefs(client, h2, marketingEmail=False)
    r = client.post(f"{API}/admin/broadcasts/preview", json=body(p["id"], ("email", "push", "whatsapp"), details=["10% off all batteries"], validUntil="31 Dec 2026"), headers=admin)
    assert r.status_code == 200, r.text
    v = r.json()["data"]
    assert v["audienceCustomers"] == 3 and v["audienceSize"] == 2  # customers 1 and 3 get the email; only 1 has a phone for push
    assert v["channels"]["email"] == {"recipients": 2, "optedOut": 1, "suppressed": 0, "noDestination": 0} and v["channels"]["push"]["recipients"] == 1 and v["channels"]["push"]["noDestination"] == 2
    assert "whatsapp" not in v["channels"] and {"code": "CHANNEL_NOT_CONFIGURED", "channel": "whatsapp"} in v["warnings"] and v["availableChannels"]["whatsapp"] is False
    email = v["previews"]["email"]
    assert email["subject"] == "Weekend sale" and "Big savings" in email["text"] and "10% off all batteries" in email["text"] and "Valid until: 31 Dec 2026" in email["text"] and "<a href=" in email["html"] and "Unsubscribe" in email["html"]
    assert v["previews"]["push"]["title"] == "Weekend sale" and v["previews"]["push"]["url"].startswith("http") and v["previews"]["whatsapp"]["template"] == "offer_announcement"
    assert db.execute(text("SELECT count(*) FROM broadcasts")).scalar_one() == 0  # a preview sends and stores nothing


def test_send_reaches_only_customers_who_agreed_on_each_channel(client, admin, db):
    p = make_product(client, admin)
    a, ha = shopper(client, "Asha Rao")
    b, hb = shopper(client)
    c, hc = shopper(client)
    audience(client, [ha, hb, hc], p["id"])
    tok = device(client, ha)
    prefs(client, hb, marketingEmail=False)
    result = broadcast(client, admin, p["id"], ("email", "push"), details=["10% off all batteries"], validUntil="31 Dec 2026")
    assert result["status"] == "sent" and result["audienceSize"] == 2 + 0 or result["audienceSize"] == 2
    assert len(mails(a, "broadcast")) == 1 and len(mails(c, "broadcast")) == 1 and mails(b, "broadcast") == []
    mail = mails(a, "broadcast")[0]
    assert mail.subject == "Weekend sale" and "Hi Asha," in mail.text and "10% off all batteries" in mail.text and "Valid until: 31 Dec 2026" in mail.text and "Unsubscribe:" in mail.text
    assert mail.headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click" and "<a href=" in mail.html
    pushes = [(t, m) for t, m in MemoryPushChannel.sent if tok in t]
    assert len(pushes) == 1 and pushes[0][1].title == "Weekend sale" and pushes[0][1].data["url"].startswith("http")
    detail = client.get(f"{API}/admin/broadcasts/{result['id']}", headers=admin).json()["data"]
    totals = detail["metrics"]["totals"]
    assert totals["total"] == 3 and totals["sent"] == 3 and totals["queued"] == 0 and detail["metrics"]["deliveryComplete"] is True and detail["metrics"]["conversions"] is None
    assert detail["metrics"]["byChannel"]["email"]["sent"] == 2 and detail["metrics"]["byChannel"]["push"]["sent"] == 1
    listed = client.get(f"{API}/admin/broadcasts", headers=admin).json()["data"]
    assert result["id"] in [x["id"] for x in listed] and "metrics" not in listed[0]
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'broadcast.sent' AND entity_id = :i"), {"i": result["id"]}).scalar_one() == 1


def test_a_deal_or_coupon_fills_in_the_message(client, admin):
    p = make_product(client, admin, price=100000)
    e, h = shopper(client)
    wishlist(client, h, p["id"])
    now = datetime.now(timezone.utc)
    deal = client.post(f"{API}/admin/deals", json={"name": "Flash sale", "placement": "other", "productId": p["id"], "discountType": "percentage", "value": 15,
                                                   "startsAt": (now - timedelta(hours=1)).isoformat(), "endsAt": (now + timedelta(days=2)).isoformat()}, headers=admin)
    assert deal.status_code == 201, deal.text
    r = client.post(f"{API}/admin/broadcasts/preview", json={"channels": ["email"], "audience": {"type": "wishlist_of", "productId": p["id"]}, "message": "Do not miss it.", "dealId": deal.json()["data"]["id"]}, headers=admin).json()["data"]
    c = r["content"]
    assert c["title"] == "Flash sale" and any(p["name"] in d and "15% off" in d for d in c["details"]) and c["valid_until"] and c["cta_url"].endswith(f"/products/{p['slug']}")
    code = uid("SALE").upper().replace("-", "")
    coupon = client.post(f"{API}/admin/coupons", json={"code": code, "discountType": "amount", "value": 50000, "minOrderPaise": 200000, "expiresOn": (date.today() + timedelta(days=10)).isoformat()}, headers=admin).json()["data"]
    r = client.post(f"{API}/admin/broadcasts/preview", json={"channels": ["email"], "audience": {"type": "wishlist_of", "productId": p["id"]}, "message": "Use it at checkout.", "couponId": coupon["id"]}, headers=admin).json()["data"]
    assert r["content"]["title"] == f"Use code {code}" and any(f"Code {code}" in d and "₹500 off" in d for d in r["content"]["details"]) and any("₹2,000" in d for d in r["content"]["details"])
    assert client.post(f"{API}/admin/broadcasts/preview", json={"channels": ["email"], "audience": {"type": "wishlist_of", "productId": p["id"]}, "message": "Hello there friends", "dealId": "dl_nope"}, headers=admin).status_code == 404
    assert client.post(f"{API}/admin/broadcasts/preview", json=body(p["id"], title=None) | {"title": None}, headers=admin).json()["error"]["code"] == "TITLE_REQUIRED"


def test_links_must_stay_on_the_storefront(client, admin):
    p = make_product(client, admin)
    e, h = shopper(client)
    wishlist(client, h, p["id"])
    for bad in ("https://evil.example.com/pay", "//evil.example.com", "http://localhost:3000.evil.com/x"):
        r = client.post(f"{API}/admin/broadcasts/preview", json=body(p["id"], ctaUrl=bad), headers=admin)
        assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_LINK", bad
    ok = client.post(f"{API}/admin/broadcasts/preview", json=body(p["id"], ctaUrl="/offers/weekend"), headers=admin).json()["data"]
    assert ok["content"]["cta_url"] == AppConfig.get().store_base_url.rstrip("/") + "/offers/weekend"
    assert client.post(f"{API}/admin/broadcasts/preview", json=body(p["id"], ctaUrl=AppConfig.get().store_base_url + "/sale"), headers=admin).status_code == 200


def test_whatsapp_needs_a_configured_provider(client, admin, db, monkeypatch):
    p = make_product(client, admin)
    e, h = shopper(client)
    wishlist(client, h, p["id"])
    r = client.post(f"{API}/admin/broadcasts", json=body(p["id"], ("whatsapp",)), headers=admin)
    assert r.status_code == 422 and r.json()["error"]["code"] == "CHANNEL_NOT_CONFIGURED"
    monkeypatch.setattr(AppConfig.get(), "whatsapp_provider", "memory")
    nophone = broadcast(client, admin, p["id"], ("email",))
    assert nophone["audienceSize"] == 1
    r = client.post(f"{API}/admin/broadcasts", json=body(p["id"], ("whatsapp",)), headers=admin)
    assert r.status_code == 422 and r.json()["error"]["code"] == "EMPTY_AUDIENCE"  # no customer has a phone number yet
    db.execute(text("UPDATE customers SET phone = '+919876500001' WHERE email = :e"), {"e": e})
    db.commit()
    out = broadcast(client, admin, p["id"], ("whatsapp",), details=["Flat 10% off"])
    phone, message = MemoryWhatsAppChannel.sent[-1]
    assert phone == "+919876500001" and message.template == "offer_announcement" and message.params[0] == "Weekend sale" and "Flat 10% off" in message.params[1] and message.link.startswith("http")
    assert client.get(f"{API}/admin/broadcasts/{out['id']}", headers=admin).json()["data"]["metrics"]["byChannel"]["whatsapp"]["sent"] == 1
    prefs(client, h, marketingWhatsapp=False)
    assert client.post(f"{API}/admin/broadcasts", json=body(p["id"], ("whatsapp",)), headers=admin).json()["error"]["code"] == "EMPTY_AUDIENCE"


def test_idempotency_and_empty_or_oversized_audiences(client, admin, monkeypatch):
    p = make_product(client, admin)
    e, h = shopper(client)
    wishlist(client, h, p["id"])
    key = uid("bc") + "-key"
    first = broadcast(client, admin, p["id"], key=key)
    again = client.post(f"{API}/admin/broadcasts", json=body(p["id"]), headers={**admin, "Idempotency-Key": key})
    assert again.status_code == 200 and again.json()["data"]["id"] == first["id"] and len(mails(e, "broadcast")) == 1
    assert client.post(f"{API}/admin/broadcasts", json=body(p["id"]), headers={**admin, "Idempotency-Key": "short"}).status_code == 400
    lonely = make_product(client, admin)
    assert client.post(f"{API}/admin/broadcasts", json=body(lonely["id"]), headers=admin).json()["error"]["code"] == "EMPTY_AUDIENCE"
    assert client.post(f"{API}/admin/broadcasts", json=body("prd_nope"), headers=admin).status_code == 422
    monkeypatch.setattr(AppConfig.get(), "broadcast_max_audience", 0)
    assert client.post(f"{API}/admin/broadcasts/preview", json=body(p["id"]), headers=admin).json()["error"]["code"] == "AUDIENCE_TOO_LARGE"
    for bad in ({"channels": []}, {"channels": ["email", "email"]}, {"channels": ["sms"]}, {"message": "hi"}, {"audience": {"type": "everyone"}}, {"extra": 1}):
        assert client.post(f"{API}/admin/broadcasts/preview", json={**body(p["id"]), **bad}, headers=admin).status_code == 422, bad


def test_audience_types(client, admin, db):
    p = make_product(client, admin, price=100000, stock=20)
    buyer_email, hb, order, _ = new_order(client, admin, products=[p])
    pay(order["orderNumber"])
    other_email, ho = shopper(client)
    db.execute(text("UPDATE customers SET account_type = 'b2b' WHERE email = :e"), {"e": other_email})
    db.commit()
    size = lambda a: client.post(f"{API}/admin/broadcasts/preview", json={"channels": ["email"], "audience": a, "message": "Hello customers", "title": "Hello"}, headers=admin).json()["data"]["audienceCustomers"]
    assert size({"type": "recent_buyers", "days": 7}) >= 1
    assert size({"type": "b2b"}) >= 1 and size({"type": "b2c"}) >= 1 and size({"type": "all_customers"}) >= size({"type": "b2b"}) + 1
    db.execute(text("UPDATE orders SET paid_at = now() - interval '40 days' WHERE order_number = :n"), {"n": order["orderNumber"]})
    db.commit()
    before = size({"type": "recent_buyers", "days": 7})
    assert size({"type": "recent_buyers", "days": 365}) >= before + 1


def test_scheduled_broadcasts_wait_can_be_cancelled_and_check_consent_when_they_run(client, admin, db):
    from modules.notification.notification_broadcast_service import send_due_broadcasts

    p = make_product(client, admin)
    a, ha = shopper(client)
    b, hb = shopper(client)
    audience(client, [ha, hb], p["id"])
    soon = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    scheduled = broadcast(client, admin, p["id"], scheduledFor=soon)
    assert scheduled["status"] == "scheduled" and scheduled["audienceSize"] == 2 and mails(a, "broadcast") == []
    assert client.post(f"{API}/admin/broadcasts", json=body(p["id"], scheduledFor=(datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()), headers=admin).json()["error"]["code"] == "INVALID_SCHEDULE"
    assert client.post(f"{API}/admin/broadcasts", json=body(p["id"], scheduledFor=(datetime.now(timezone.utc) + timedelta(days=60)).isoformat()), headers=admin).status_code == 422
    cancelled = broadcast(client, admin, p["id"], scheduledFor=soon)
    assert client.post(f"{API}/admin/broadcasts/{cancelled['id']}/cancel", headers=admin).json()["data"]["status"] == "cancelled"
    assert client.post(f"{API}/admin/broadcasts/{cancelled['id']}/cancel", headers=admin).json()["error"]["code"] == "NOT_CANCELLABLE"
    prefs(client, hb, marketingEmail=False)  # opts out after it was scheduled
    db.execute(text("UPDATE broadcasts SET scheduled_for = now() - interval '1 minute' WHERE id IN (:a, :b)"), {"a": scheduled["id"], "b": cancelled["id"]})
    db.commit()
    assert send_due_broadcasts() == 1  # the cancelled one is left alone
    from modules.notification.notification_broadcast_service import dispatch_all

    dispatch_all()
    assert len(mails(a, "broadcast")) == 1 and mails(b, "broadcast") == []
    done = client.get(f"{API}/admin/broadcasts/{scheduled['id']}", headers=admin).json()["data"]
    assert done["status"] == "sent" and done["audienceSize"] == 1 and done["sentAt"]
    assert client.post(f"{API}/admin/broadcasts/{scheduled['id']}/cancel", headers=admin).json()["error"]["code"] == "NOT_CANCELLABLE"
    assert send_due_broadcasts() == 0
    assert client.post(f"{API}/admin/broadcasts/bro_nope/cancel", headers=admin).status_code == 404 and client.get(f"{API}/admin/broadcasts/bro_nope", headers=admin).status_code == 404


def test_opting_out_while_a_message_is_queued_stops_it(client, admin, db):
    from clients.db_client import UnitOfWork
    from modules.notification.notification_broadcast_service import BroadcastService
    from modules.notification.notification_service import dispatch_pending

    p = make_product(client, admin)
    a, ha = shopper(client)
    wishlist(client, ha, p["id"])
    staff_id = db.execute(text("SELECT id FROM staff_members WHERE email = 'owner@aeroparthub.co'")).scalar_one()
    with UnitOfWork() as uow:  # queued, but not delivered yet
        b, _ = BroadcastService(uow.session).create({**body(p["id"]), "audience": {"type": "wishlist_of", "product_id": p["id"]}, "details": [], "valid_until": None, "cta_url": None, "deal_id": None, "coupon_id": None, "scheduled_for": None, "subject": None}, staff_id, None)
    assert mails(a, "broadcast") == []
    prefs(client, ha, marketingEmail=False)
    dispatch_pending(500)
    assert mails(a, "broadcast") == []
    row = db.execute(text("SELECT status, last_error FROM notifications WHERE recipient = :e AND template = 'broadcast'"), {"e": a}).one()
    assert (row.status, row.last_error) == ("skipped", "opted_out_or_suppressed")


def test_broadcast_permissions_and_outbox_access(client, admin):
    p = make_product(client, admin)
    e, h = shopper(client)
    wishlist(client, h, p["id"])
    for path in ("admin/broadcasts", "admin/notifications"):
        assert client.get(f"{API}/{path}", headers=h).status_code == 403 and client.get(f"{API}/{path}").status_code == 401
        for who in ("support@aeroparthub.co", "inventory@aeroparthub.co", "orders@aeroparthub.co"):
            assert client.get(f"{API}/{path}", headers=staff_login(client, who)[1]).status_code == 403, (path, who)
    assert client.post(f"{API}/admin/broadcasts", json=body(p["id"]), headers=staff_login(client, "inventory@aeroparthub.co")[1]).status_code == 403
    assert client.post(f"{API}/admin/devices", json={"token": token(), "platform": "ios"}, headers=staff_login(client, "support@aeroparthub.co")[1]).status_code == 201  # any staff can register a phone


# ───────────────────────── delivery receipts ─────────────────────────
def receipts(client, events, provider="generic", sign=True, secret=SECRET):
    raw = json.dumps({"events": events}).encode()
    headers = {"X-Signature": hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest() if sign else "bad", "Content-Type": "application/json"}
    return client.post(f"{API}/webhooks/notifications/{provider}", content=raw, headers=headers)


def message_id(db, email):
    db.rollback()
    return db.execute(text("SELECT provider_message_id FROM notifications WHERE recipient = :e AND template = 'broadcast' ORDER BY created_at DESC"), {"e": email}).scalars().first()


def test_delivery_receipts_feed_the_metrics(client, admin, db):
    p = make_product(client, admin)
    a, ha = shopper(client)
    b, hb = shopper(client)
    audience(client, [ha, hb], p["id"])
    sent = broadcast(client, admin, p["id"])
    ma, mb = message_id(db, a), message_id(db, b)
    when = datetime.now(timezone.utc).isoformat()
    r = receipts(client, [{"messageId": ma, "event": "delivered", "at": when}, {"messageId": ma, "event": "opened", "at": when}, {"messageId": ma, "event": "clicked", "at": when},
                          {"messageId": mb, "event": "delivered", "at": when}, {"messageId": "no-such-id", "event": "opened"}])
    assert r.status_code == 200 and r.json()["data"] == {"received": 5, "matched": 4, "unknown": 1}
    receipts(client, [{"messageId": ma, "event": "opened", "at": "2030-01-01T00:00:00+00:00"}])  # a repeat does not move the first time
    metrics = client.get(f"{API}/admin/broadcasts/{sent['id']}", headers=admin).json()["data"]["metrics"]["totals"]
    assert (metrics["delivered"], metrics["opened"], metrics["clicked"], metrics["bounced"]) == (2, 1, 1, 0)
    db.rollback()
    assert db.execute(text("SELECT opened_at < '2029-01-01' FROM notifications WHERE provider_message_id = :m"), {"m": ma}).scalar_one() is True


def test_bounces_and_complaints_suppress_promotions(client, admin, db):
    p = make_product(client, admin)
    soft, hs = shopper(client)
    hard, hh = shopper(client)
    spam, hp = shopper(client)
    audience(client, [hs, hh, hp], p["id"])
    broadcast(client, admin, p["id"])
    ids = {n: message_id(db, n) for n in (soft, hard, spam)}
    receipts(client, [{"messageId": ids[soft], "event": "bounced", "bounceType": "soft"}, {"messageId": ids[hard], "event": "bounced", "bounceType": "hard"}, {"messageId": ids[spam], "event": "complained"}])
    db.rollback()
    suppressed = {r.email: r.reason for r in db.execute(text("SELECT email, reason FROM email_suppressions WHERE email IN (:a, :b, :c)"), {"a": soft, "b": hard, "c": spam}).all()}
    assert suppressed == {hard: "bounce", spam: "complaint"}  # a soft bounce is not enough
    assert client.get(f"{API}/me/notification-preferences", headers=hp).json()["data"]["marketing"]["email"] is False and client.get(f"{API}/me/notification-preferences", headers=hp).json()["data"]["history"][0]["source"] == "complaint"
    v = client.post(f"{API}/admin/broadcasts/preview", json=body(p["id"]), headers=admin).json()["data"]
    assert v["channels"]["email"] == {"recipients": 1, "optedOut": 1, "suppressed": 1, "noDestination": 0}  # soft-bounced customer still gets mail
    assert client.post(f"{API}/admin/broadcasts", json=body(p["id"], title="Second"), headers=admin).status_code == 201 and len(mails(soft, "broadcast")) == 2 and len(mails(hard, "broadcast")) == 1
    receipts(client, [{"messageId": ids[soft], "event": "failed", "reason": "mailbox full"}])
    db.rollback()
    assert db.execute(text("SELECT status, last_error FROM notifications WHERE provider_message_id = :m"), {"m": ids[soft]}).one() == ("failed", "mailbox full")


def test_receipts_are_authenticated_and_validated(client):
    ev = [{"messageId": "x", "event": "delivered"}]
    assert receipts(client, ev, sign=False).status_code == 401
    assert receipts(client, ev, secret="wrong").status_code == 401
    assert receipts(client, ev, provider="mailgun").status_code == 404
    assert client.post(f"{API}/webhooks/notifications/generic", content=b"{}", headers={"X-Signature": hmac.new(SECRET.encode(), b"{}", hashlib.sha256).hexdigest()}).status_code == 400
    assert client.post(f"{API}/webhooks/notifications/generic", content=b"{}").status_code == 401
    AppConfig.get().notification_webhook_secret = ""
    assert receipts(client, ev, secret="").status_code == 401  # no secret configured: the route is closed
    AppConfig.get().notification_webhook_secret = SECRET


# ───────────────────────── retries, push failures, outbox, retention ─────────────────────────
def test_failed_sends_back_off_then_wait_for_staff_who_can_retry_them(client, admin, db):
    from clients.db_client import UnitOfWork
    from clients.email_client import EmailChannelFactory
    from modules.notification.notification_service import BACKOFF_SECONDS, MAX_ATTEMPTS, NotificationService, dispatch_pending

    class Boom:
        def send(self, message):
            raise ConnectionError("smtp down")

    EmailChannelFactory.register("memory", lambda s: Boom())
    try:
        recipient = f"{uid('rt')}@example.com"
        with UnitOfWork() as uow:
            nid = NotificationService(uow.session).enqueue_email("security_notice", recipient, {"subject": "s", "message": "m"})
        dispatch_pending(500)
        db.expire_all()
        row = db.execute(text("SELECT status, attempts, next_attempt_at - now() AS wait FROM notifications WHERE id = :i"), {"i": nid}).one()
        assert (row.status, row.attempts) == ("queued", 1) and timedelta(seconds=BACKOFF_SECONDS[0] - 5) < row.wait <= timedelta(seconds=BACKOFF_SECONDS[0])
        dispatch_pending(500)
        db.expire_all()
        assert db.execute(text("SELECT attempts FROM notifications WHERE id = :i"), {"i": nid}).scalar_one() == 1  # not due yet: not tried again
        for _ in range(MAX_ATTEMPTS - 1):
            db.execute(text("UPDATE notifications SET next_attempt_at = now() - interval '1 second' WHERE id = :i"), {"i": nid})
            db.commit()
            dispatch_pending(500)
        db.expire_all()
        assert db.execute(text("SELECT status, attempts FROM notifications WHERE id = :i"), {"i": nid}).one() == ("failed", MAX_ATTEMPTS)
        failed = client.get(f"{API}/admin/notifications", params={"status": "failed", "q": recipient}, headers=admin).json()
        assert [n["id"] for n in failed["data"]] == [nid] and failed["data"][0]["lastError"] == "smtp down" and "params" not in failed["data"][0] and failed["meta"]["maxAttempts"] == MAX_ATTEMPTS
    finally:
        EmailChannelFactory.register("memory", lambda s: MemoryEmailChannel())
    r = client.post(f"{API}/admin/notifications/{nid}/retry", headers=admin)
    assert r.status_code == 200 and r.json()["data"]["status"] == "sent" or r.json()["data"]["status"] == "queued"
    deliver()
    assert len(mails(recipient, "security_notice")) == 1
    assert client.post(f"{API}/admin/notifications/{nid}/retry", headers=admin).json()["error"]["code"] == "NOT_FAILED"
    assert client.post(f"{API}/admin/notifications/ntf_nope/retry", headers=admin).status_code == 404


def test_outbox_filters_and_search(client, admin):
    email, h, order, _ = new_order(client, admin)
    pay(order["orderNumber"])
    rows = lambda **p: client.get(f"{API}/admin/notifications", params={"limit": 100, **p}, headers=admin).json()["data"]
    mine = rows(q=email.upper())
    assert mine and all(n["recipient"] == email and n["category"] == "transactional" and n["channel"] == "email" for n in mine)
    assert rows(q=email, template="order_confirmed")[0]["status"] == "sent" and rows(q=email, status="failed") == [] and rows(q="%") == []
    assert all(n["category"] == "marketing" for n in rows(category="marketing")) and all(n["channel"] == "push" for n in rows(channel="push"))
    assert client.get(f"{API}/admin/notifications", params={"status": "bogus"}, headers=admin).status_code == 422
    page = client.get(f"{API}/admin/notifications", params={"limit": 1}, headers=admin).json()
    assert len(page["data"]) == 1 and page["meta"]["pagination"]["hasMore"] is True


def test_push_goes_to_every_device_and_dead_devices_are_dropped(client, admin, db):
    p = make_product(client, admin)
    a, ha = shopper(client)
    b, hb = shopper(client)
    wishlist(client, ha, p["id"])
    wishlist(client, hb, p["id"])
    t1, t2, tb = device(client, ha), device(client, ha, platform="ios"), device(client, hb)
    broadcast(client, admin, p["id"], ("push",))
    sent = {tuple(sorted(t)) for t, _ in MemoryPushChannel.sent if t1 in t or tb in t}
    assert tuple(sorted([t1, t2])) in sent and (tb,) in sent  # one message per customer, to all of their phones
    MemoryPushChannel.gone = {t1}
    broadcast(client, admin, p["id"], ("push",), title="Second sale")
    db.rollback()
    assert db.execute(text("SELECT active FROM push_devices WHERE token = :t"), {"t": t1}).scalar_one() is False and db.execute(text("SELECT active FROM push_devices WHERE token = :t"), {"t": t2}).scalar_one() is True
    MemoryPushChannel.gone = {t2}
    out = broadcast(client, admin, p["id"], ("push",), title="Third sale")
    assert client.get(f"{API}/admin/broadcasts/{out['id']}", headers=admin).json()["data"]["metrics"]["byChannel"]["push"]["skipped"] == 1  # a customer whose phones are all gone is skipped, not retried forever
    MemoryPushChannel.down = True
    down = broadcast(client, admin, p["id"], ("push",), title="Fourth sale")
    m = client.get(f"{API}/admin/broadcasts/{down['id']}", headers=admin).json()["data"]["metrics"]["byChannel"]["push"]
    assert m["queued"] == 1 and m["sent"] == 0  # the provider is down: waiting for a retry, not lost


def test_expo_adapter_batches_and_reads_tickets():
    from clients.push_client import ExpoPushChannel, PushMessage

    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        requests.append((request, payload))
        tickets = []
        for m in payload:
            if m["to"].endswith("gone]"):
                tickets.append({"status": "error", "message": "not registered", "details": {"error": "DeviceNotRegistered"}})
            elif m["to"].endswith("bad]"):
                tickets.append({"status": "error", "message": "too big", "details": {"error": "MessageTooBig"}})
            else:
                tickets.append({"status": "ok", "id": "t"})
        return httpx.Response(200, json={"data": tickets})

    channel = ExpoPushChannel("https://push.test/send", "secret-token", transport=httpx.MockTransport(handler))
    tokens = [f"ExponentPushToken[ok{i}]" for i in range(148)] + ["ExponentPushToken[gone]", "ExponentPushToken[bad]"]
    results = channel.send(tokens, PushMessage("Hi", "There", {"url": "https://x"}))
    assert [len(p) for _, p in requests] == [100, 50] and requests[0][0].headers["authorization"] == "Bearer secret-token"
    assert requests[0][1][0] == {"to": tokens[0], "title": "Hi", "body": "There", "data": {"url": "https://x"}, "sound": "default"}
    by = {r.token: r for r in results}
    assert by[tokens[0]].ok and by["ExponentPushToken[gone]"].invalid and not by["ExponentPushToken[gone]"].ok and not by["ExponentPushToken[bad]"].invalid and by["ExponentPushToken[bad]"].error == "too big"
    down = ExpoPushChannel("https://push.test/send", "", transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    with pytest.raises(RuntimeError):
        down.send(["ExponentPushToken[a1]"], PushMessage("a", "b"))


def test_old_notifications_are_purged(client, db):
    from modules.notification.notification_service import purge_old_notifications

    marker = uid("pg")
    for status, age in (("sent", 20), ("sent", 5), ("skipped", 20), ("failed", 15), ("failed", 25), ("queued", 40)):
        db.execute(text("INSERT INTO notifications (id, template, channel, recipient, params, status, attempts, category, created_at) VALUES (:i, 'security_notice', 'email', :r, '{}'::jsonb, :s, 0, 'transactional', now() - make_interval(days => :d))"),
                   {"i": uid("ntf"), "r": f"{marker}-{status}-{age}@example.com", "s": status, "d": age})
    db.commit()
    assert purge_old_notifications(days=10) >= 3
    left = {r for r in db.execute(text("SELECT recipient FROM notifications WHERE recipient LIKE :m"), {"m": f"{marker}%"}).scalars()}
    assert left == {f"{marker}-sent-5@example.com", f"{marker}-failed-15@example.com", f"{marker}-queued-40@example.com"}  # recent, failed-within-double, and still-queued rows stay


def test_provider_factories(monkeypatch):
    from clients.push_client import NoPushChannel, PushChannelFactory, WhatsAppChannelFactory

    cfg = AppConfig.get()
    PushChannelFactory.reset()
    monkeypatch.setattr(cfg, "push_provider", "none")
    assert isinstance(PushChannelFactory.create(), NoPushChannel) and PushChannelFactory.create().configured is False
    with pytest.raises(RuntimeError, match="not configured"):
        PushChannelFactory.create().send(["x"], None)
    monkeypatch.setattr(cfg, "push_provider", "pigeon")
    with pytest.raises(RuntimeError, match="Unknown PUSH_PROVIDER"):
        PushChannelFactory.create()
    monkeypatch.setattr(cfg, "whatsapp_provider", "carrier-pigeon")
    with pytest.raises(RuntimeError, match="Unknown WHATSAPP_PROVIDER"):
        WhatsAppChannelFactory.create()
    monkeypatch.setattr(cfg, "app_env", "production")
    for provider, factory in (("console", PushChannelFactory), ("memory", PushChannelFactory)):
        monkeypatch.setattr(cfg, "push_provider", provider)
        PushChannelFactory.reset()
        with pytest.raises(RuntimeError, match="not allowed in production"):
            factory.create()
    monkeypatch.setattr(cfg, "whatsapp_provider", "memory")
    with pytest.raises(RuntimeError, match="not allowed in production"):
        WhatsAppChannelFactory.create()
    monkeypatch.setattr(cfg, "push_provider", "none")
    PushChannelFactory.reset()
    assert PushChannelFactory.create().configured is False  # push switched off is fine in production
    PushChannelFactory.reset()
