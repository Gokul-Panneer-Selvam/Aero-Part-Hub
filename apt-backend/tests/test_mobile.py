"""M13 — mobile apps: start-up config and version gate, customer push with deep links, channels and one shared backend (FR-087..FR-090)."""
from datetime import date

import pytest
from conftest import customer_login, register_customer, staff_login
from helpers import API, add_address, add_to_cart, make_product, place, preview, uid
from test_inventory import adjust, deliver
from test_orders import mails, packed_order, pay, scan, ship
from test_quotes_abandoned import flag_one

from config import AppConfig
from clients.push_client import MemoryPushChannel, PushChannelFactory

IOS = {"X-App-Platform": "ios", "X-App-Version": "1.0.0"}
SETTINGS = {
    "ios": {"minVersion": "1.0.0", "latestVersion": "1.0.0", "storeUrl": ""}, "android": {"minVersion": "1.0.0", "latestVersion": "1.0.0", "storeUrl": ""},
    "enforceMinVersion": False, "maintenance": {"enabled": False, "message": ""},
}


@pytest.fixture(autouse=True)
def push(monkeypatch):
    monkeypatch.setattr(AppConfig.get(), "push_provider", "memory")
    PushChannelFactory.reset()
    MemoryPushChannel.reset()
    yield
    MemoryPushChannel.reset()


@pytest.fixture()
def app_settings(client, admin):
    def put(**over):
        r = client.put(f"{API}/admin/settings/mobile-app", json={**SETTINGS, **over}, headers=admin)
        assert r.status_code == 200, r.text
        return r.json()["data"]

    yield put
    assert client.put(f"{API}/admin/settings/mobile-app", json=SETTINGS, headers=admin).status_code == 200  # never leave the shop gated for the next test


def shopper(client, platform="ios"):
    email = f"{uid('mb')}@example.com"
    h = {**register_customer(client, email)[1], "X-App-Platform": platform, "X-App-Version": "1.0.0"}
    return email, h


def device(client, h):
    tok = f"ExponentPushToken[{uid('tok').replace('-', '')}]"
    assert client.post(f"{API}/me/devices", json={"token": tok, "platform": "ios"}, headers=h).status_code == 201
    return tok


def pushes_to(tok):
    return [m for toks, m in MemoryPushChannel.sent if tok in toks]


# ───────────────────────── start-up config ─────────────────────────
def test_app_config_tells_the_app_whether_it_must_or_may_update(client, admin, app_settings):
    plain = client.get(f"{API}/app/config").json()["data"]
    assert plain["platform"] is None and plain["updateRequired"] is False and plain["deepLinkScheme"] == "aeroparthub" and plain["apiVersion"] == "v1" and plain["features"]["push"] is True
    assert plain["policies"]["returns"].endswith("/policies/returns") and plain["maintenance"] == {"enabled": False, "message": ""}
    app_settings(ios={"minVersion": "1.2.0", "latestVersion": "1.4.0", "storeUrl": "https://apps.apple.com/app/aeroparthub/id1"}, android={"minVersion": "2.0.0", "latestVersion": "2.0.0", "storeUrl": ""})
    cfg = lambda platform, version: client.get(f"{API}/app/config", headers={"X-App-Platform": platform, "X-App-Version": version}).json()["data"]
    old, mid, new = cfg("ios", "1.1.9"), cfg("ios", "1.3.0"), cfg("ios", "1.4"),
    assert (old["updateRequired"], old["updateAvailable"]) == (True, True) and old["storeUrl"].startswith("https://apps.apple.com") and old["minVersion"] == "1.2.0"
    assert (mid["updateRequired"], mid["updateAvailable"]) == (False, True)
    assert (new["updateRequired"], new["updateAvailable"]) == (False, False)  # "1.4" counts as 1.4.0
    assert cfg("android", "1.9.9")["updateRequired"] is True and cfg("android", "2.0.0")["updateRequired"] is False
    junk = cfg("ios", "not-a-version")
    assert junk["version"] is None and junk["updateRequired"] is False  # an unreadable version never blocks anyone
    assert cfg("windows-phone", "1.0.0")["platform"] is None


def test_app_settings_are_checked_and_restricted(client, admin, app_settings):
    put = lambda **over: client.put(f"{API}/admin/settings/mobile-app", json={**SETTINGS, **over}, headers=admin)
    assert put(ios={"minVersion": "2.0.0", "latestVersion": "1.0.0", "storeUrl": ""}).json()["error"]["details"][0]["code"] == "ABOVE_LATEST"
    assert put(ios={"minVersion": "one", "latestVersion": "1.0.0", "storeUrl": ""}).status_code == 422
    assert put(android={"minVersion": "1.0.0", "latestVersion": "1.0.0", "storeUrl": "http://play.google.com/x"}).status_code == 422
    assert put(maintenance={"enabled": True, "message": " "}).status_code == 422  # say what is happening
    assert put(enforceMinVersion="yes").status_code == 422
    got = client.get(f"{API}/admin/settings/mobile-app", headers=admin).json()["data"]
    assert got["enforceMinVersion"] is False and got["ios"]["minVersion"] == "1.0.0"
    for who in ("orders@aeroparthub.co", "inventory@aeroparthub.co", "support@aeroparthub.co"):
        assert client.get(f"{API}/admin/settings/mobile-app", headers=staff_login(client, who)[1]).status_code == 403
    assert client.get(f"{API}/admin/settings/mobile-app").status_code == 401


def test_old_apps_are_stopped_only_when_the_owner_switches_enforcement_on(client, admin, app_settings):
    products = f"{API}/products"
    app_settings(ios={"minVersion": "2.0.0", "latestVersion": "2.0.0", "storeUrl": "https://apps.apple.com/app/aeroparthub/id1"})  # enforcement still off
    assert client.get(products, headers=IOS).status_code == 200
    app_settings(ios={"minVersion": "2.0.0", "latestVersion": "2.0.0", "storeUrl": "https://apps.apple.com/app/aeroparthub/id1"}, enforceMinVersion=True)
    r = client.get(products, headers=IOS)
    assert r.status_code == 426 and r.json()["error"]["code"] == "APP_UPDATE_REQUIRED" and r.json()["error"]["minVersion"] == "2.0.0" and r.json()["error"]["storeUrl"].startswith("https://apps.apple.com")
    assert client.get(products, headers={"X-App-Platform": "ios", "X-App-Version": "2.0.0"}).status_code == 200
    assert client.get(products, headers={"X-App-Platform": "ios"}).status_code == 200  # no version sent: not blocked
    assert client.get(products).status_code == 200  # the web is never affected
    assert client.get(f"{API}/app/config", headers=IOS).json()["data"]["updateRequired"] is True  # the app can always ask what to do
    assert client.get(f"{API}/health", headers=IOS).status_code == 200
    assert client.get(f"{API}/admin/settings/mobile-app", headers={**admin, **IOS}).status_code == 200  # staff tools are not locked out


def test_maintenance_mode_pauses_the_apps_but_not_the_web_or_admin(client, admin, app_settings):
    app_settings(maintenance={"enabled": True, "message": "We are upgrading the store. Back at 6 pm."})
    r = client.get(f"{API}/products", headers=IOS)
    assert r.status_code == 503 and r.json()["error"]["code"] == "MAINTENANCE" and "6 pm" in r.json()["error"]["message"] and r.headers["retry-after"] == "300"
    assert client.get(f"{API}/products").status_code == 200
    assert client.get(f"{API}/app/config", headers=IOS).json()["data"]["maintenance"]["enabled"] is True
    assert client.get(f"{API}/admin/settings/mobile-app", headers={**admin, **IOS}).status_code == 200


# ───────────────────────── push to the customer's phone (FR-089) ─────────────────────────
def test_order_updates_reach_the_phone_and_open_the_order(client, admin):
    email, h = shopper(client)
    tok = device(client, h)
    p = make_product(client, admin)
    a = add_address(client, h)["id"]
    add_to_cart(client, h, p["id"], 1)
    r = place(client, h, a, preview(client, h, a).json()["data"])
    assert r.status_code == 201, r.text
    number = r.json()["data"]["order"]["orderNumber"]
    pay(number)
    deliver()
    got = pushes_to(tok)
    assert len(got) == 1 and got[0].title == "Order confirmed" and number in got[0].body
    assert got[0].data["deepLink"] == f"aeroparthub://orders/{number}" and got[0].data["url"].endswith(f"/account/orders/{number}")
    assert len(mails(email, "order_confirmed")) == 1  # the email still goes


def test_shipping_milestones_are_pushed_once_each(client, admin):
    email, h, number, _ = packed_order(client, admin)
    tok = device(client, h)
    sid = ship(client, admin, number, awb="MB-1", trackingUrl="https://track.example.com/MB-1").json()["data"]["shipments"][0]["id"]
    for status in ("in_transit", "out_for_delivery", "delivered"):
        assert scan(client, admin, number, sid, status).status_code == 200
    deliver()
    titles = [m.title for m in pushes_to(tok)]
    assert titles == ["Your order is on its way", "Out for delivery", "Delivered"]  # "in transit" is email only: too noisy for a phone
    assert all(m.data["deepLink"] == f"aeroparthub://orders/{number}" for m in pushes_to(tok))


def test_no_phone_no_push_and_signing_out_stops_it(client, admin):
    email, h = shopper(client)
    p = make_product(client, admin)
    a = add_address(client, h)["id"]
    add_to_cart(client, h, p["id"], 1)
    number = place(client, h, a, preview(client, h, a).json()["data"]).json()["data"]["order"]["orderNumber"]
    pay(number)
    deliver()
    assert MemoryPushChannel.sent == []  # no device registered: nothing queued for the phone
    from sqlalchemy import text

    from clients.db_client import Database

    with Database.get_instance().session() as s:
        assert s.execute(text("SELECT count(*) FROM notifications WHERE channel = 'push' AND recipient LIKE 'customer:%' AND params->>'deepLink' LIKE '%' || :n"), {"n": number}).scalar_one() == 0
    tok = device(client, h)
    assert client.request("DELETE", f"{API}/me/devices", json={"token": tok}, headers=h).status_code == 204
    client.post(f"{API}/admin/orders/{number}/cancel", json={"reason": "changed my mind"}, headers=admin)
    deliver()
    assert pushes_to(tok) == []


def test_back_in_stock_reaches_a_signed_in_phone(client, admin):
    email, h = shopper(client)
    tok = device(client, h)
    p = make_product(client, admin, stock=0)
    assert client.post(f"{API}/products/{p['id']}/back-in-stock", json={"email": email}).status_code == 201
    adjust(client, admin, p["id"], 5, "found")
    deliver()
    got = pushes_to(tok)
    assert len(got) == 1 and got[0].title == "Back in stock" and p["name"] in got[0].body and got[0].data["deepLink"] == f"aeroparthub://products/{p['slug']}"
    assert len(mails(email, "back_in_stock")) == 1


def test_a_cart_offer_also_pings_the_phone_unless_promotional_push_is_off(client, admin, db):
    e, h, cid, p, ab = flag_one(client, admin, db, 300000, 2)
    tok = device(client, h)
    r = client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json={"discountType": "percentage", "value": 10}, headers={**admin, "Idempotency-Key": uid("o") + "-key"})
    assert r.status_code == 201, r.text
    deliver()
    got = pushes_to(tok)
    assert len(got) == 1 and got[0].title == "10% off your cart" and got[0].data["deepLink"].startswith("aeroparthub://cart?offer=") and "/cart?offer=" in got[0].data["url"]
    e2, h2, cid2, p2, ab2 = flag_one(client, admin, db, 300000, 1)
    tok2 = device(client, h2)
    assert client.put(f"{API}/me/notification-preferences", json={"marketingPush": False}, headers=h2).status_code == 200
    assert client.post(f"{API}/admin/carts/abandoned/{ab2['id']}/offer", json={"discountType": "percentage", "value": 10}, headers={**admin, "Idempotency-Key": uid("o") + "-key"}).status_code == 201
    deliver()
    assert pushes_to(tok2) == [] and len(mails(e2, "cart_offer")) == 1  # email only: they declined promotional push


# ───────────────────────── one backend for web, iOS and Android (FR-090) ─────────────────────────
def test_orders_record_their_channel_and_show_in_one_admin_queue(client, admin):
    p = make_product(client, admin, stock=30)
    placed = {}
    for channel, headers in (("ios", {"X-App-Platform": "ios"}), ("android", {"X-App-Platform": "android"}), ("web", {}), ("mobile", {"X-Client": "mobile"})):
        email = f"{uid('ch')}@example.com"
        h = {**register_customer(client, email)[1], **headers}
        a = add_address(client, h)["id"]
        add_to_cart(client, h, p["id"], 1)
        r = place(client, h, a, preview(client, h, a).json()["data"])
        assert r.status_code == 201, r.text
        placed[channel] = r.json()["data"]["order"]["orderNumber"]
        pay(placed[channel])
    for channel, number in placed.items():
        rows = client.get(f"{API}/admin/orders", params={"channel": channel, "limit": 100}, headers=admin).json()["data"]
        assert number in [o["orderNumber"] for o in rows] and all(o["channel"] == channel for o in rows), channel
        assert client.get(f"{API}/admin/orders/{number}", headers=admin).json()["data"]["channel"] == channel
    everything = [o["orderNumber"] for o in client.get(f"{API}/admin/orders", params={"limit": 100}, headers=admin).json()["data"]]
    assert set(placed.values()) <= set(everything)  # one queue for all channels
    assert client.get(f"{API}/admin/orders", params={"channel": "fax"}, headers=admin).status_code == 422
    stats = client.get(f"{API}/admin/analytics/channels", params={"period": "today"}, headers=admin).json()["data"]["data"]
    by = {c["channel"]: c for c in stats}
    assert {"ios", "android", "web", "mobile"} <= set(by) and all(by[c]["orders"] >= 1 and by[c]["revenuePaise"] > 0 for c in ("ios", "android", "web")) and abs(sum(c["sharePercent"] for c in stats) - 100) < 0.5
    assert client.get(f"{API}/admin/analytics/channels", headers=staff_login(client, "support@aeroparthub.co")[1]).status_code == 403


def test_the_same_account_sees_the_same_cart_wishlist_and_orders_on_every_channel(client, admin):
    email = f"{uid('sync')}@example.com"
    register_customer(client, email)
    ios = customer_login(client, email)[1] | {"X-App-Platform": "ios"}
    android = customer_login(client, email)[1] | {"X-App-Platform": "android"}
    p, q = make_product(client, admin), make_product(client, admin)
    add_to_cart(client, ios, p["id"], 2)
    seen = client.get(f"{API}/cart", headers=android).json()["data"]["items"]
    assert [(i["product"]["id"], i["quantity"]) for i in seen] == [(p["id"], 2)]  # added on iOS, visible on Android
    add_to_cart(client, android, q["id"], 1)
    assert {i["product"]["id"] for i in client.get(f"{API}/cart", headers=ios).json()["data"]["items"]} == {p["id"], q["id"]}
    assert client.put(f"{API}/me/wishlist/{p['id']}", headers=ios).status_code in (200, 204)
    assert [w["id"] for w in client.get(f"{API}/me/wishlist", headers=android).json()["data"]["data"]] == [p["id"]]
    a = add_address(client, ios)["id"]
    number = place(client, ios, a, preview(client, ios, a).json()["data"]).json()["data"]["order"]["orderNumber"]
    assert number in [o["orderNumber"] for o in client.get(f"{API}/me/orders", headers=android).json()["data"]]  # ordered on iOS, tracked on Android
    assert client.get(f"{API}/me/addresses", headers=android).json()["data"][0]["id"] == a


def test_a_product_created_in_admin_is_on_every_channel_straight_away(client, admin):
    p = make_product(client, admin, price=123400)
    for headers in ({}, {"X-App-Platform": "ios"}, {"X-App-Platform": "android"}):
        got = client.get(f"{API}/products/{p['slug']}", headers=headers)
        assert got.status_code == 200 and got.json()["data"]["price"]["sellingPaise"] == 123400
        assert p["id"] in [x["id"] for x in client.get(f"{API}/products", params={"q": p["sku"]}, headers=headers).json()["data"]]


def test_deep_links_use_the_configured_scheme(monkeypatch):
    from modules.mobile.mobile_deeplink_util import app_order_path, deep_link, web_link

    assert deep_link(app_order_path("ZP-100001")) == "aeroparthub://orders/ZP-100001" and deep_link("/cart") == "aeroparthub://cart"
    monkeypatch.setattr(AppConfig.get(), "app_scheme", "aeroparthubdev")
    assert deep_link("products/x") == "aeroparthubdev://products/x" and web_link("/policies/privacy").endswith("/policies/privacy")
