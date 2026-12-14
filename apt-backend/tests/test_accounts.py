"""M03 — customer profile, address book, wishlist, email change, Business Buyer tag (FR-027, FR-028)."""
from uuid import uuid4

from conftest import GOOD_PASSWORD, MOBILE, customer_login, last_email, last_otp, register_customer, staff_login
from sqlalchemy import text

API = "/api/v1"
ADDR = {"recipient": "Arjun Mehta", "phone": "98765 43210", "line1": "34/2, Indiranagar 2nd Stage", "city": "Bengaluru", "state": "karnataka", "postalCode": "560038"}


def mk(client, name="Test User"):
    e = f"acct-{uuid4().hex[:10]}@example.com"
    return e, register_customer(client, e, name=name)[1]


def pid(client, sku):
    return next(p["id"] for p in client.get("/api/v1/products", params={"limit": 100, "q": sku}).json()["data"] if p["sku"] == sku)


# ───────────────────────── profile ─────────────────────────
def test_profile_view_and_edit(client):
    e, h = mk(client, "Priya Kulkarni")
    me = client.get(f"{API}/me", headers=h).json()["data"]
    assert me["fullName"] == "Priya Kulkarni" and me["email"] == e and me["phone"] is None and me["preferences"] == {"notificationChannel": "email"}
    assert "passwordHash" not in me and "password_hash" not in me and me["hasPassword"] is True
    r = client.patch(f"{API}/me", json={"fullName": "  Priya   K  ", "phone": "98765-43210", "alternatePhone": "+91 91234 56780", "notificationChannel": "whatsapp"}, headers=h)
    assert r.status_code == 200
    me = r.json()["data"]
    assert me["fullName"] == "Priya K" and me["phone"] == "+919876543210" and me["alternatePhone"] == "+919123456780" and me["preferences"]["notificationChannel"] == "whatsapp"
    assert client.get(f"{API}/me", headers=h).json()["data"]["phone"] == "+919876543210"  # saved immediately
    assert client.patch(f"{API}/me", json={"phone": None}, headers=h).json()["data"]["phone"] is None
    assert client.patch(f"{API}/me", json={"phone": "12345"}, headers=h).json()["error"]["code"] == "INVALID_PHONE"
    assert client.patch(f"{API}/me", json={"fullName": "A"}, headers=h).status_code == 422
    # sensitive / server-owned fields cannot be edited here
    for field in ({"email": "x@y.com"}, {"accountType": "b2b"}, {"gstin": "27AAPFU0939F1ZV"}, {"passwordHash": "x"}, {"emailVerified": False}):
        assert client.patch(f"{API}/me", json=field, headers=h).status_code == 422
    assert client.patch(f"{API}/me", json={"notificationChannel": "sms"}, headers=h).status_code == 422


# ───────────────────────── addresses ─────────────────────────
def test_address_book_default_and_validation(client):
    e, h = mk(client)
    a1 = client.post(f"{API}/me/addresses", json=ADDR, headers=h)
    assert a1.status_code == 201
    a1 = a1.json()["data"]
    assert a1["isDefault"] is True  # the first address becomes the default
    assert a1["state"] == "Karnataka" and a1["stateCode"] == "29" and a1["phone"] == "+919876543210" and a1["type"] == "home"  # normalised; GST state code derived
    a2 = client.post(f"{API}/me/addresses", json={**ADDR, "line1": "12, 2nd Cross, HSR Layout", "state": "Maharashtra", "postalCode": "400001", "type": "office"}, headers=h).json()["data"]
    assert a2["isDefault"] is False and a2["stateCode"] == "27"
    a3 = client.post(f"{API}/me/addresses", json={**ADDR, "line1": "789 Business Hub", "type": "warehouse", "isDefault": True}, headers=h).json()["data"]
    assert a3["isDefault"] is True
    listing = client.get(f"{API}/me/addresses", headers=h).json()["data"]
    assert [a["id"] for a in listing][0] == a3["id"] and sum(a["isDefault"] for a in listing) == 1  # exactly one default, listed first
    # switch default through PATCH
    assert client.patch(f"{API}/me/addresses/{a1['id']}", json={"isDefault": True}, headers=h).json()["data"]["isDefault"] is True
    now = {a["id"]: a["isDefault"] for a in client.get(f"{API}/me/addresses", headers=h).json()["data"]}
    assert now == {a1["id"]: True, a2["id"]: False, a3["id"]: False}
    # partial update re-derives the state code
    up = client.patch(f"{API}/me/addresses/{a2['id']}", json={"state": "Tamil Nadu", "postalCode": "600001"}, headers=h).json()["data"]
    assert up["stateCode"] == "33" and up["line1"] == "12, 2nd Cross, HSR Layout"
    # deleting the default promotes another one
    assert client.delete(f"{API}/me/addresses/{a1['id']}", headers=h).status_code == 204
    left = client.get(f"{API}/me/addresses", headers=h).json()["data"]
    assert len(left) == 2 and sum(a["isDefault"] for a in left) == 1
    assert client.delete(f"{API}/me/addresses/{a1['id']}", headers=h).status_code == 404
    assert client.patch(f"{API}/me/addresses/{a1['id']}", json={"city": "Pune"}, headers=h).status_code == 404


def test_address_validation_and_limits(client):
    e, h = mk(client)
    r = client.post(f"{API}/me/addresses", json={**ADDR, "state": "Narnia", "postalCode": "12345", "phone": "123"}, headers=h)
    assert r.status_code == 422 and {d["field"] for d in r.json()["error"]["details"]} == {"state", "postalCode", "phone"}
    assert client.post(f"{API}/me/addresses", json={**ADDR, "postalCode": "012345"}, headers=h).status_code == 422  # PIN cannot start with 0
    assert client.post(f"{API}/me/addresses", json={**ADDR, "type": "castle"}, headers=h).status_code == 422
    assert client.post(f"{API}/me/addresses", json={**ADDR, "country": "IN"}, headers=h).status_code == 422  # unknown fields rejected
    for i in range(10):
        assert client.post(f"{API}/me/addresses", json={**ADDR, "line1": f"{i} Test Street"}, headers=h).status_code == 201
    r = client.post(f"{API}/me/addresses", json=ADDR, headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "ADDRESS_LIMIT"


def test_addresses_are_private_to_their_owner(client):
    _, h1 = mk(client)
    _, h2 = mk(client)
    mine = client.post(f"{API}/me/addresses", json=ADDR, headers=h1).json()["data"]
    assert client.get(f"{API}/me/addresses", headers=h2).json()["data"] == []
    for call in (lambda: client.patch(f"{API}/me/addresses/{mine['id']}", json={"city": "Pune"}, headers=h2), lambda: client.delete(f"{API}/me/addresses/{mine['id']}", headers=h2)):
        assert call().status_code == 404  # 404, not 403: other customers' ids are not revealed
    assert client.get(f"{API}/me/addresses", headers=h1).json()["data"][0]["city"] == "Bengaluru"


# ───────────────────────── wishlist ─────────────────────────
def test_wishlist_lifecycle(client, admin):
    e, h = mk(client)
    a, b = pid(client, "VE-4S-1500"), pid(client, "TL-2207-1750")
    assert client.put(f"{API}/me/wishlist/{a}", headers=h).status_code == 204
    assert client.put(f"{API}/me/wishlist/{a}", headers=h).status_code == 204  # idempotent
    assert client.put(f"{API}/me/wishlist/{b}", headers=h).status_code == 204
    w = client.get(f"{API}/me/wishlist", headers=h).json()["data"]
    assert [p["id"] for p in w["data"]] == [b, a] and w["data"][0]["price"]["sellingPaise"] > 0 and w["unavailableProductIds"] == []  # newest first, full product cards
    assert client.put(f"{API}/me/wishlist/prd_nope", headers=h).status_code == 404
    # merge a guest wishlist after sign-in: invalid ids ignored, no duplicates
    c = pid(client, "PP-6S-01")
    m = client.post(f"{API}/me/wishlist/merge", json={"productIds": [a, c, "prd_nope", c]}, headers=h).json()
    assert sorted(p["id"] for p in m["data"]["data"]) == sorted([a, b, c])
    # a product taken off sale is reported as unavailable instead of silently disappearing
    assert client.post(f"{API}/admin/products/{b}/stop-sale", headers=admin).status_code == 200
    w = client.get(f"{API}/me/wishlist", headers=h).json()["data"]
    assert w["unavailableProductIds"] == [b] and b not in [p["id"] for p in w["data"]]
    assert client.post(f"{API}/admin/products/{b}/start-sale", headers=admin).status_code == 200
    assert client.delete(f"{API}/me/wishlist/{a}", headers=h).status_code == 204
    assert client.delete(f"{API}/me/wishlist/{a}", headers=h).status_code == 204
    assert a not in [p["id"] for p in client.get(f"{API}/me/wishlist", headers=h).json()["data"]["data"]]
    # wishlists are per customer
    _, h2 = mk(client)
    assert client.get(f"{API}/me/wishlist", headers=h2).json()["data"]["data"] == []


# ───────────────────────── email change (FR-027) ─────────────────────────
def test_email_change_needs_otp_on_the_new_address(client):
    e, h = mk(client)
    new = f"new-{uuid4().hex[:8]}@example.com"
    assert client.post(f"{API}/me/email/change", json={"newEmail": new, "password": "Wrong!Pass1"}, headers=h).status_code == 400
    assert client.post(f"{API}/me/email/change", json={"newEmail": e}, headers=h).status_code == 400  # needs password too
    other, _ = mk(client)
    assert client.post(f"{API}/me/email/change", json={"newEmail": other, "password": GOOD_PASSWORD}, headers=h).json()["error"]["code"] == "EMAIL_TAKEN"
    assert client.post(f"{API}/me/email/change", json={"newEmail": e.upper(), "password": GOOD_PASSWORD}, headers=h).json()["error"]["code"] == "SAME_EMAIL"
    r = client.post(f"{API}/me/email/change", json={"newEmail": new, "password": GOOD_PASSWORD}, headers=h)
    assert r.status_code == 202
    cid = r.json()["data"]["challenge"]["challengeId"]
    assert client.get(f"{API}/me", headers=h).json()["data"]["email"] == e  # unchanged until verified
    code = last_otp(new)  # the code went to the NEW address
    # only the signed-in owner of the account can confirm it
    _, stranger = mk(client)
    assert client.post(f"{API}/auth/otp/verify", json={"challengeId": cid, "code": code}).status_code in (401,)
    ch2 = client.post(f"{API}/me/email/change", json={"newEmail": f"x-{uuid4().hex[:6]}@example.com", "password": GOOD_PASSWORD}, headers=h).json()["data"]["challenge"]["challengeId"]
    assert client.post(f"{API}/auth/otp/verify", json={"challengeId": ch2, "code": "000000"}, headers=stranger).status_code in (400, 401)
    ok = client.post(f"{API}/auth/otp/verify", json={"challengeId": cid, "code": code}, headers=h)
    assert ok.status_code == 200 and ok.json()["data"]["user"]["email"] == new
    assert last_email(e, "security_notice").subject == "Your AeroPartHub email address was changed"  # old address is warned
    assert customer_login(client, new)[0].status_code == 200
    assert customer_login(client, e)[0].status_code == 401


def test_challenge_of_one_customer_cannot_be_used_by_another(client):
    e, h = mk(client)
    _, other = mk(client)
    new = f"swap-{uuid4().hex[:8]}@example.com"
    cid = client.post(f"{API}/me/email/change", json={"newEmail": new, "password": GOOD_PASSWORD}, headers=h).json()["data"]["challenge"]["challengeId"]
    r = client.post(f"{API}/auth/otp/verify", json={"challengeId": cid, "code": last_otp(new)}, headers=other)
    assert r.status_code == 401
    assert client.get(f"{API}/me", headers=h).json()["data"]["email"] == e


# ───────────────────────── Business Buyer auto-tag (FR-028) ─────────────────────────
def test_gst_purchase_tags_business_buyer_and_shows_in_admin(client, admin, db):
    from modules.user.user_service import AccountService

    e, h = mk(client)
    cid = client.get(f"{API}/me", headers=h).json()["data"]["id"]
    assert client.get(f"{API}/me", headers=h).json()["data"]["accountType"] == "b2c"
    svc = AccountService(db, cid)
    from utils.exceptions import AppException
    import pytest

    for bad in ("27AAPFU0939F1ZX", "123", "", "99AAPFU0939F1ZV", "27aapfu0939f1z"):
        with pytest.raises(AppException) as ex:
            svc.record_gst_purchase(bad)
        assert ex.value.status == 422 and ex.value.code == "GSTIN_INVALID"
    assert client.get(f"{API}/me", headers=h).json()["data"]["accountType"] == "b2c"  # invalid GSTIN never tags the account
    out = svc.record_gst_purchase("27aapfu0939f1zv")  # checkout supplies the GSTIN
    db.commit()
    assert out["accountType"] == "b2b" and out["gstin"] == "27AAPFU0939F1ZV"
    me = client.get(f"{API}/me", headers=h).json()["data"]
    assert me["accountType"] == "b2b" and me["gstin"] == "27AAPFU0939F1ZV"  # same normal account, just tagged
    assert client.get(f"{API}/me", headers=h).json()["data"]["fullName"]
    # admin customer list: tag visible + B2B/B2C filter
    b2b = client.get(f"{API}/admin/customers", params={"type": "b2b"}, headers=admin).json()["data"]
    assert [c["email"] for c in b2b] == [e] and b2b[0]["gstin"] == "27AAPFU0939F1ZV" and b2b[0]["accountType"] == "b2b"
    assert e not in [c["email"] for c in client.get(f"{API}/admin/customers", params={"type": "b2c"}, headers=admin).json()["data"]]
    assert client.get(f"{API}/admin/customers", params={"q": e[:12]}, headers=admin).json()["data"][0]["email"] == e
    one = client.get(f"{API}/admin/customers/{cid}", headers=admin).json()["data"]
    assert one["accountType"] == "b2b" and "passwordHash" not in one and "password" not in str(one).lower()
    assert client.get(f"{API}/admin/customers/usr_nope", headers=admin).status_code == 404
    _, support = staff_login(client, "support@aeroparthub.co")
    assert client.get(f"{API}/admin/customers", headers=support).status_code == 403  # Support sees no customer directory
