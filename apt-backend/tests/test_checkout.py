"""M04 — checkout: serviceability, server-priced preview with GST split, idempotent order placement, stock reservation (FR-032, FR-038)."""
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from uuid import uuid4

import pytest
from conftest import register_customer, staff_login
from helpers import ADDRESS, API, MAHARASHTRA, add_address, add_to_cart, make_product, new_brand, place, preview, seeded_id, stock_of, uid
from sqlalchemy import text

# a GSTIN with a valid checksum (see tests/test_m03_units.py)
GSTIN = "27AAPFU0939F1ZV"


def customer(client, address=None):
    e = f"{uid('co')}@example.com"
    h = register_customer(client, e)[1]
    a = add_address(client, h, address)
    return e, h, a["id"]


def ready(client, admin, **kw):
    return make_product(client, admin, **kw)


# ───────────────────────── serviceability ─────────────────────────
def test_serviceability_by_pincode(client, admin):
    ok = client.post(f"{API}/checkout/serviceability", json={"postalCode": "560038"})
    assert ok.status_code == 200 and {k: v for k, v in ok.json()["data"].items() if k != "estimatedDelivery"} == {"postalCode": "560038", "serviceable": True, "etaDays": {"min": 3, "max": 7}, "reason": None}
    assert ok.json()["data"]["estimatedDelivery"]["from"] < ok.json()["data"]["estimatedDelivery"]["to"]
    assert client.post(f"{API}/checkout/serviceability", json={"postalCode": "12"}).status_code == 422
    assert client.post(f"{API}/checkout/serviceability", json={"postalCode": "012345"}).json()["data"]["serviceable"] is False
    # the owner can block areas the courier does not serve
    s = client.get(f"{API}/admin/settings/shipping", headers=admin).json()["data"]
    assert client.put(f"{API}/admin/settings/shipping", json={**s, "unserviceablePincodePrefixes": ["7440"]}, headers=admin).status_code == 200
    r = client.post(f"{API}/checkout/serviceability", json={"postalCode": "744001"}).json()["data"]
    assert r["serviceable"] is False and r["reason"] == "NOT_SERVICEABLE" and r["etaDays"] is None
    assert client.put(f"{API}/admin/settings/shipping", json={**s, "unserviceablePincodePrefixes": []}, headers=admin).status_code == 200


def test_shipping_settings_admin(client, admin, db):
    s = client.get(f"{API}/admin/settings/shipping", headers=admin).json()["data"]
    assert s["freeShippingThresholdPaise"] == 500000 and s["slabs"][0] == {"upToGrams": 500, "paise": 6000} and s["ownerApproved"] is False
    bad = client.put(f"{API}/admin/settings/shipping", json={**s, "slabs": []}, headers=admin)
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "INVALID_SHIPPING_SETTINGS"
    new = {**s, "freeShippingThresholdPaise": 100000, "ownerApproved": True}
    assert client.put(f"{API}/admin/settings/shipping", json=new, headers=admin).json()["data"]["freeShippingThresholdPaise"] == 100000
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'shipping.updated'")).scalar_one() >= 1
    for who in ("inventory@aeroparthub.co", "orders@aeroparthub.co", "support@aeroparthub.co"):
        _, h = staff_login(client, who)
        assert client.get(f"{API}/admin/settings/shipping", headers=h).status_code == 403  # Owner/Admin only
    assert client.put(f"{API}/admin/settings/shipping", json=s, headers=admin).status_code == 200  # restore the default


# ───────────────────────── preview (FR-032, FR-038) ─────────────────────────
def test_preview_intra_state_gst_split_shipping_and_totals(client, admin):
    p = ready(client, admin, price=200000, weight=300)
    _, h, a = customer(client)
    add_to_cart(client, h, p["id"], 1)
    r = preview(client, h, a)
    assert r.status_code == 200
    v = r.json()["data"]
    assert v["supply"] == "intra_state" and v["subtotalPaise"] == 200000 and v["discountPaise"] == 0 and v["shippingPaise"] == 6000 and v["totalPaise"] == 206000
    line = v["lines"][0]
    assert (line["taxablePaise"], line["cgstPaise"], line["sgstPaise"], line["igstPaise"], line["linePaise"], line["gstRatePercent"], line["hsn"]) == (169492, 15254, 15254, 0, 200000, 18.0, "8507")
    assert v["gstBreakup"] == {"taxablePaise": 169492 + 5085, "cgstPaise": 15254 + 457, "sgstPaise": 15254 + 458, "igstPaise": 0} and v["taxPaise"] == 31423
    assert v["gstBreakup"]["taxablePaise"] + v["taxPaise"] == v["totalPaise"]  # FR-038: the total is the sum of its components
    assert {k: x for k, x in v["shipping"].items() if k != "estimatedDelivery"} == {"carrier": "ratecard", "serviceable": True, "free": False, "etaDays": {"min": 3, "max": 7}, "weightGrams": 300, "single_option": True}  # one standard option, no method choice
    assert v["shipping"]["estimatedDelivery"]["from"] and v["shipping"]["estimatedDelivery"]["to"]
    assert v["previewToken"] and v["expiresAt"] and v["taxInclusive"] is True and v["b2b"] is False and v["hasPreOrder"] is False


def test_preview_inter_state_is_igst(client, admin):
    p = ready(client, admin, price=200000, weight=300)
    _, h, a = customer(client, MAHARASHTRA)
    add_to_cart(client, h, p["id"], 1)
    v = preview(client, h, a).json()["data"]
    assert v["supply"] == "inter_state" and v["gstBreakup"]["cgstPaise"] == v["gstBreakup"]["sgstPaise"] == 0 and v["gstBreakup"]["igstPaise"] == 31423
    assert v["lines"][0]["igstPaise"] == 30508 and v["totalPaise"] == 206000


def test_shipping_depends_on_weight_and_is_free_over_the_threshold(client, admin):
    heavy = ready(client, admin, price=100000, weight=1800)
    _, h, a = customer(client)
    add_to_cart(client, h, heavy["id"], 1)
    assert preview(client, h, a).json()["data"]["shippingPaise"] == 14000  # 1.8 kg -> 2 kg slab
    add_to_cart(client, h, heavy["id"], 1)  # 3.6 kg
    assert preview(client, h, a).json()["data"]["shippingPaise"] == 24000
    add_to_cart(client, h, heavy["id"], 4)  # subtotal ₹6,000 >= ₹5,000 threshold
    v = preview(client, h, a).json()["data"]
    assert v["shippingPaise"] == 0 and v["shipping"]["free"] is True and v["totalPaise"] == v["subtotalPaise"]
    # weight missing on a product falls back to the configured default weight
    nw = ready(client, admin, price=100000, weight=None)
    _, h2, a2 = customer(client)
    add_to_cart(client, h2, nw["id"], 1)
    assert preview(client, h2, a2).json()["data"]["shipping"]["weightGrams"] == 500


def test_preview_with_coupon_and_deal_prices(client, admin):
    p = ready(client, admin, price=100000, weight=200)
    _, h, a = customer(client)
    add_to_cart(client, h, p["id"], 4)  # ₹4,000
    c = client.post(f"{API}/admin/coupons", json={"code": uid("pv").upper().replace("-", "")[:10], "discountType": "percentage", "value": 25}, headers=admin).json()["data"]
    assert client.post(f"{API}/cart/coupon", json={"code": c["code"]}, headers=h).status_code == 200
    v = preview(client, h, a).json()["data"]
    assert v["discountPaise"] == 100000 and v["coupon"] == {"code": c["code"], "discountPaise": 100000}  # FR-035: reflected before payment
    assert v["lines"][0]["discountPaise"] == 100000 and v["totalPaise"] == 300000 + 9000  # 800 g -> 1 kg slab
    assert sum(l["linePaise"] for l in v["lines"]) + v["shippingPaise"] == v["totalPaise"]
    # a coupon code can also be sent with the preview request
    c2 = client.post(f"{API}/admin/coupons", json={"code": uid("pw").upper().replace("-", "")[:10], "discountType": "amount", "value": 10000}, headers=admin).json()["data"]
    assert preview(client, h, a, couponCode=c2["code"]).json()["data"]["discountPaise"] == 10000


def test_preview_errors(client, admin):
    e, h, a = customer(client)
    r = preview(client, h, a)
    assert r.status_code == 422 and r.json()["error"]["code"] == "CART_EMPTY"
    p = ready(client, admin, price=100000)
    add_to_cart(client, h, p["id"], 1)
    assert preview(client, h, "adr_nope").json()["error"]["code"] == "ADDRESS_NOT_FOUND"
    _, _, other_addr = customer(client)
    assert preview(client, h, other_addr).json()["error"]["code"] == "ADDRESS_NOT_FOUND"  # someone else's address
    assert preview(client, h, a, gstin="27AAPFU0939F1ZX").json()["error"]["code"] == "GSTIN_INVALID"
    assert client.post(f"{API}/checkout/preview", json={"shippingAddressId": a}).status_code == 401
    assert client.post(f"{API}/checkout/preview", json={"shippingAddressId": a, "total": 1}, headers=h).status_code == 422  # clients cannot send totals
    # unserviceable PIN code
    s = client.get(f"{API}/admin/settings/shipping", headers=admin).json()["data"]
    bad_addr = add_address(client, h, ADDRESS, postalCode="744101")["id"]
    client.put(f"{API}/admin/settings/shipping", json={**s, "unserviceablePincodePrefixes": ["7441"]}, headers=admin)
    try:
        r = preview(client, h, bad_addr)
        assert r.status_code == 422 and r.json()["error"]["code"] == "ADDRESS_NOT_SERVICEABLE"
    finally:
        client.put(f"{API}/admin/settings/shipping", json={**s, "unserviceablePincodePrefixes": []}, headers=admin)
    # stock fell below the cart quantity: the customer must review the cart first
    from clients.db_client import Database

    add_to_cart(client, h, p["id"], 2)
    with Database.get_instance().session() as db:
        db.execute(text("UPDATE inventory_levels SET on_hand = 1 WHERE product_id = :p"), {"p": p["id"]})
        db.commit()
    r = preview(client, h, a)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CART_CHANGED" and r.json()["error"]["details"][0]["code"] == "STOCK_CAPPED"


def test_business_buyer_gstin_in_preview_and_order(client, admin):
    p = ready(client, admin, price=100000)
    _, h, a = customer(client)
    add_to_cart(client, h, p["id"], 1)
    assert preview(client, h, a, gstin=GSTIN.lower()).json()["data"]["b2b"] is True
    assert client.get(f"{API}/me", headers=h).json()["data"]["accountType"] == "b2c"  # a preview does not tag the account
    pv = preview(client, h, a, gstin=GSTIN).json()["data"]
    r = place(client, h, a, pv, gstin=GSTIN)
    assert r.status_code == 201 and r.json()["data"]["order"]["b2b"] is True and r.json()["data"]["order"]["gstin"] == GSTIN
    me = client.get(f"{API}/me", headers=h).json()["data"]
    assert me["accountType"] == "b2b" and me["gstin"] == GSTIN  # FR-028: tagged by the purchase


# ───────────────────────── placing the order ─────────────────────────
def test_place_order_end_to_end(client, admin, db):
    a_prod, b_prod = ready(client, admin, price=200000, weight=300, stock=10), ready(client, admin, price=50000, weight=100, stock=5)
    _, h, a = customer(client)
    add_to_cart(client, h, a_prod["id"], 2)
    add_to_cart(client, h, b_prod["id"], 1)
    before = (stock_of(db, a_prod["id"]), stock_of(db, b_prod["id"]))
    pv = preview(client, h, a).json()["data"]
    r = place(client, h, a, pv, notes="Leave at the gate")
    assert r.status_code == 201 and r.headers["Idempotent-Replayed"] == "false"
    o = r.json()["data"]["order"]
    assert o["orderNumber"].startswith("ZP-") and o["status"] == "placed" and o["paymentStatus"] == "pending" and o["payment"] is None and o["itemCount"] == 3
    assert o["totalPaise"] == pv["totalPaise"] and o["totals"]["subtotalPaise"] == 450000 and o["totals"]["shippingPaise"] == 9000 and o["paymentDeadline"]
    assert o["shippingAddress"]["state"] == "Karnataka" and o["shippingAddress"]["stateCode"] == "29" and o["billingAddress"] == o["shippingAddress"]
    # line snapshots + totals reconcile
    assert [l["quantity"] for l in o["lines"]] == [2, 1] or sorted(l["quantity"] for l in o["lines"]) == [1, 2]
    assert sum(l["linePaise"] for l in o["lines"]) + o["totals"]["shippingPaise"] == o["totalPaise"]
    assert all(l["name"] and l["image"] and l["taxablePaise"] + l["cgstPaise"] + l["sgstPaise"] + l["igstPaise"] == l["linePaise"] for l in o["lines"])
    # stock is reserved (not yet deducted), the cart is emptied
    assert stock_of(db, a_prod["id"]) == (before[0][0], before[0][1] + 2) and stock_of(db, b_prod["id"]) == (before[1][0], before[1][1] + 1)
    assert client.get(f"{API}/cart", headers=h).json()["data"]["items"] == []
    res = db.execute(text("SELECT state, quantity FROM stock_reservations WHERE order_id = :o ORDER BY quantity"), {"o": o["id"]}).all()
    assert [(r.state, r.quantity) for r in res] == [("held", 1), ("held", 2)]
    row = db.execute(text("SELECT notes, channel, shipping_taxable_paise, tax_paise, cgst_paise, sgst_paise FROM orders WHERE id = :o"), {"o": o["id"]}).one()
    assert row.notes == "Leave at the gate" and row.channel == "web" and row.tax_paise == row.cgst_paise + row.sgst_paise
    # the order is visible to its owner only
    assert client.get(f"{API}/me/orders/{o['orderNumber']}", headers=h).json()["data"]["id"] == o["id"]
    _, other, _ = customer(client)
    assert client.get(f"{API}/me/orders/{o['orderNumber']}", headers=other).status_code == 404
    # snapshots are immutable: later price/address changes do not touch the order
    client.patch(f"{API}/me/addresses/{a}", json={"city": "Pune"}, headers=h)
    again = client.get(f"{API}/me/orders/{o['orderNumber']}", headers=h).json()["data"]
    assert again["shippingAddress"]["city"] == "Bengaluru" and again["totalPaise"] == o["totalPaise"]


def test_order_numbers_are_unique_and_increasing(client, admin):
    nums = []
    for _ in range(3):
        p = ready(client, admin, price=100000)
        _, h, a = customer(client)
        add_to_cart(client, h, p["id"], 1)
        nums.append(int(place(client, h, a, preview(client, h, a).json()["data"]).json()["data"]["order"]["orderNumber"][3:]))
    assert nums == sorted(nums) and len(set(nums)) == 3 and nums[0] >= 240001


def test_idempotency_key_rules(client, admin, db):
    p = ready(client, admin, price=100000, stock=10)
    _, h, a = customer(client)
    add_to_cart(client, h, p["id"], 1)
    pv = preview(client, h, a).json()["data"]
    body = {"shippingAddressId": a, "previewToken": pv["previewToken"]}
    assert client.post(f"{API}/orders", json=body, headers=h).json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"
    assert client.post(f"{API}/orders", json=body, headers={**h, "Idempotency-Key": "short"}).status_code == 400
    key = uid("order") + "-aaaa"
    first = client.post(f"{API}/orders", json=body, headers={**h, "Idempotency-Key": key})
    assert first.status_code == 201
    replay = client.post(f"{API}/orders", json=body, headers={**h, "Idempotency-Key": key})
    assert replay.status_code == 200 and replay.headers["Idempotent-Replayed"] == "true" and replay.json()["data"]["order"]["id"] == first.json()["data"]["order"]["id"]
    assert db.execute(text("SELECT count(*) FROM orders WHERE idempotency_key = :k"), {"k": key}).scalar_one() == 1
    assert stock_of(db, p["id"])[1] == 1  # reserved once, not twice
    # same key, different request -> conflict
    other = client.post(f"{API}/orders", json={**body, "notes": "different"}, headers={**h, "Idempotency-Key": key})
    assert other.status_code == 409 and other.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    # keys are per customer
    _, h2, a2 = customer(client)
    add_to_cart(client, h2, p["id"], 1)
    pv2 = preview(client, h2, a2).json()["data"]
    assert client.post(f"{API}/orders", json={"shippingAddressId": a2, "previewToken": pv2["previewToken"]}, headers={**h2, "Idempotency-Key": key}).status_code == 201


def test_price_change_after_preview_is_rejected(client, admin):
    p = ready(client, admin, price=100000)
    _, h, a = customer(client)
    add_to_cart(client, h, p["id"], 1)
    pv = preview(client, h, a).json()["data"]
    client.patch(f"{API}/admin/products/{p['id']}", json={"sellingPaise": 110000}, headers={**admin, "If-Match": f'"{p["version"]}"'})
    r = place(client, h, a, pv)
    assert r.status_code == 409 and r.json()["error"]["code"] == "PRICE_CHANGED"
    assert place(client, h, a, preview(client, h, a).json()["data"]).status_code == 201  # fresh review works


def test_preview_token_checks(client, admin):
    p = ready(client, admin, price=100000)
    _, h, a = customer(client)
    add_to_cart(client, h, p["id"], 1)
    pv = preview(client, h, a).json()["data"]
    assert place(client, h, a, {"previewToken": "garbage"}).json()["error"]["code"] == "PREVIEW_INVALID"
    tampered = pv["previewToken"].split(".")[0] + ".deadbeef"
    assert place(client, h, a, {"previewToken": tampered}).json()["error"]["code"] == "PREVIEW_INVALID"
    # another customer cannot use it, and without a token the request is invalid
    _, h2, a2 = customer(client)
    add_to_cart(client, h2, p["id"], 1)
    assert place(client, h2, a2, pv).json()["error"]["code"] in ("PREVIEW_STALE",)
    assert client.post(f"{API}/orders", json={"shippingAddressId": a}, headers={**h, "Idempotency-Key": uid("k") + "-xxxx"}).status_code == 422
    # token from before a cart change is refused with the price check
    add_to_cart(client, h, p["id"], 1)
    assert place(client, h, a, pv).json()["error"]["code"] == "PRICE_CHANGED"
    # an expired token
    from modules.checkout.checkout_service import sign_preview

    import time

    expired = sign_preview({"c": "x", "u": "y", "t": 1, "exp": time.time() - 5})
    assert place(client, h, a, {"previewToken": expired}).json()["error"]["code"] == "PREVIEW_EXPIRED"


def test_empty_cart_and_changed_cart_cannot_be_ordered(client, admin):
    _, h, a = customer(client)
    r = client.post(f"{API}/orders", json={"shippingAddressId": a, "previewToken": "x"}, headers={**h, "Idempotency-Key": uid("k") + "-xxxx"})
    assert r.status_code in (400, 409)  # no usable preview for an empty cart
    p = ready(client, admin, price=100000, stock=3)
    add_to_cart(client, h, p["id"], 3)
    pv = preview(client, h, a).json()["data"]
    from clients.db_client import Database

    with Database.get_instance().session() as db:
        db.execute(text("UPDATE inventory_levels SET on_hand = 2 WHERE product_id = :p"), {"p": p["id"]})
        db.commit()
    r = place(client, h, a, pv)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CART_CHANGED"


# ───────────────────────── stock reservation ─────────────────────────
def test_cannot_oversell_when_two_customers_race_for_the_last_unit(app, admin, client, db):
    p = ready(client, admin, price=100000, stock=1)
    users = []
    for _ in range(2):
        _, h, a = customer(client)
        add_to_cart(client, h, p["id"], 1)
        users.append((h, a, preview(client, h, a).json()["data"]))
    barrier = threading.Barrier(2)

    def go(u):
        from fastapi.testclient import TestClient

        h, a, pv = u
        with TestClient(app) as c:
            barrier.wait()
            return place(c, h, a, pv).status_code

    with ThreadPoolExecutor(2) as ex:
        results = sorted(ex.map(go, users))
    assert results == [201, 409]  # exactly one wins, the other is told the stock is gone
    assert stock_of(db, p["id"]) == (1, 1)
    loser = db.execute(text("SELECT count(*) FROM orders o JOIN order_lines l ON l.order_id = o.id WHERE l.product_id = :p"), {"p": p["id"]}).scalar_one()
    assert loser == 1


def test_many_concurrent_checkouts_never_exceed_stock(app, admin, client, db):
    p = ready(client, admin, price=100000, stock=5)
    users = []
    for _ in range(9):
        _, h, a = customer(client)
        add_to_cart(client, h, p["id"], 1)
        users.append((h, a, preview(client, h, a).json()["data"]))
    barrier = threading.Barrier(9)

    def go(u):
        from fastapi.testclient import TestClient

        h, a, pv = u
        with TestClient(app) as c:
            barrier.wait()
            return place(c, h, a, pv).status_code

    with ThreadPoolExecutor(9) as ex:
        codes = list(ex.map(go, users))
    assert codes.count(201) == 5 and codes.count(409) == 4, codes  # the rest are told the cart changed / stock is gone
    assert stock_of(db, p["id"]) == (5, 5)


def test_stock_that_disappears_after_preview_blocks_the_order_without_partial_reservation(client, admin, db):
    ok, scarce = ready(client, admin, price=100000, stock=5), ready(client, admin, price=100000, stock=5)
    _, h, a = customer(client)
    add_to_cart(client, h, ok["id"], 1)
    add_to_cart(client, h, scarce["id"], 2)
    pv = preview(client, h, a).json()["data"]
    db.execute(text("UPDATE inventory_levels SET reserved = 4 WHERE product_id = :p"), {"p": scarce["id"]})  # someone else reserved it
    db.commit()
    r = place(client, h, a, pv)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CART_CHANGED"
    d = r.json()["error"]["details"]
    assert d[0]["code"] == "STOCK_CAPPED" and d[0]["message"] == "Only 1 left in stock"
    assert stock_of(db, ok["id"]) == (5, 0)  # nothing was reserved for the other line
    assert db.execute(text("SELECT count(*) FROM orders o JOIN order_lines l ON l.order_id = o.id WHERE l.product_id = ANY(:p)"), {"p": [ok["id"], scarce["id"]]}).scalar_one() == 0


def test_reservation_service_is_all_or_nothing(client, admin, db):
    from clients.db_client import UnitOfWork
    from utils.exceptions import AppException
    from modules.inventory.inventory_service import InventoryReservationService

    a, b = ready(client, admin, price=100000, stock=5), ready(client, admin, price=100000, stock=2)
    with pytest.raises(AppException) as e:
        with UnitOfWork() as uow:  # the second line is short: the first must not stay reserved either
            InventoryReservationService(uow.session).reserve("ord_unit_test", {a["id"]: 3, b["id"]: 3}, 30)
    assert e.value.code == "STOCK_UNAVAILABLE" and e.value.status == 409
    d = e.value.details
    assert len(d) == 1 and d[0]["field"] == b["id"] and d[0]["available"] == 2 and d[0]["requested"] == 3
    assert stock_of(db, a["id"]) == (5, 0) and stock_of(db, b["id"]) == (2, 0)


def test_pre_order_lines_are_not_reserved_and_flag_the_order(client, admin, db):
    expected = (date.today() + timedelta(days=21)).isoformat()
    pre = ready(client, admin, price=100000, stock=0, pre_order=True, expected=expected)
    normal = ready(client, admin, price=100000, stock=5)
    _, h, a = customer(client)
    add_to_cart(client, h, pre["id"], 2)
    add_to_cart(client, h, normal["id"], 1)
    pv = preview(client, h, a).json()["data"]
    assert pv["hasPreOrder"] is True and {l["preOrder"] for l in pv["lines"]} == {True, False} and [l for l in pv["lines"] if l["preOrder"]][0]["expectedAvailableOn"] == expected
    o = place(client, h, a, pv).json()["data"]["order"]
    assert o["hasPreOrder"] is True and sorted(l["preOrder"] for l in o["lines"]) == [False, True]  # FR-033: charged at order time, flagged for later dispatch
    assert stock_of(db, pre["id"]) == (0, 0) and stock_of(db, normal["id"]) == (5, 1)


def test_unpaid_orders_expire_and_give_everything_back(client, admin, db):
    from modules.checkout.checkout_service import expire_unpaid_orders

    p = ready(client, admin, price=200000, stock=5)
    c = client.post(f"{API}/admin/coupons", json={"code": uid("ex").upper().replace("-", "")[:10], "discountType": "percentage", "value": 10, "usageLimit": 1}, headers=admin).json()["data"]
    _, h, a = customer(client)
    add_to_cart(client, h, p["id"], 2)
    assert client.post(f"{API}/cart/coupon", json={"code": c["code"]}, headers=h).status_code == 200
    o = place(client, h, a, preview(client, h, a).json()["data"]).json()["data"]["order"]
    assert stock_of(db, p["id"]) == (5, 2) and o["coupon"] == c["code"]
    # still inside the payment window: nothing happens
    assert expire_unpaid_orders() == 0
    db.execute(text("UPDATE orders SET payment_deadline = now() - interval '1 minute' WHERE id = :o"), {"o": o["id"]})
    db.commit()
    assert expire_unpaid_orders() >= 1
    assert expire_unpaid_orders() == 0  # idempotent
    row = db.execute(text("SELECT status, payment_status, cancel_reason FROM orders WHERE id = :o"), {"o": o["id"]}).one()
    assert tuple(row) == ("cancelled", "expired", "payment_timeout")
    assert stock_of(db, p["id"]) == (5, 0)
    assert db.execute(text("SELECT state FROM stock_reservations WHERE order_id = :o"), {"o": o["id"]}).scalar_one() == "released"
    assert db.execute(text("SELECT released_at IS NOT NULL FROM coupon_redemptions WHERE order_id = :o"), {"o": o["id"]}).scalar_one() is True
    # the single-use coupon can be used again by someone else
    _, h2, a2 = customer(client)
    add_to_cart(client, h2, p["id"], 1)
    assert client.post(f"{API}/cart/coupon", json={"code": c["code"]}, headers=h2).status_code == 200


def test_coupon_usage_limit_holds_under_concurrency(app, admin, client, db):
    p = ready(client, admin, price=100000, stock=20)
    c = client.post(f"{API}/admin/coupons", json={"code": uid("lm").upper().replace("-", "")[:10], "discountType": "percentage", "value": 10, "usageLimit": 2}, headers=admin).json()["data"]
    users = []
    for _ in range(5):
        _, h, a = customer(client)
        add_to_cart(client, h, p["id"], 1)
        client.post(f"{API}/cart/coupon", json={"code": c["code"]}, headers=h)
        users.append((h, a, preview(client, h, a).json()["data"]))
    barrier = threading.Barrier(5)

    def go(u):
        from fastapi.testclient import TestClient

        h, a, pv = u
        with TestClient(app) as cl:
            barrier.wait()
            return place(cl, h, a, pv).status_code

    with ThreadPoolExecutor(5) as ex:
        codes = list(ex.map(go, users))
    assert codes.count(201) == 2 and all(c in (201, 409, 422) for c in codes), codes  # the limit is never exceeded
    assert db.execute(text("SELECT count(*) FROM coupon_redemptions WHERE coupon_id = :c AND released_at IS NULL"), {"c": c["id"]}).scalar_one() == 2
    assert stock_of(db, p["id"])[1] == 2  # the losers' reservations were rolled back


def test_coupon_per_customer_limit_and_redemption_log(client, admin):
    p = ready(client, admin, price=100000, stock=20)
    c = client.post(f"{API}/admin/coupons", json={"code": uid("pc").upper().replace("-", "")[:10], "discountType": "percentage", "value": 10, "perCustomerLimit": 1}, headers=admin).json()["data"]
    e, h, a = customer(client)
    add_to_cart(client, h, p["id"], 1)
    client.post(f"{API}/cart/coupon", json={"code": c["code"]}, headers=h)
    o = place(client, h, a, preview(client, h, a).json()["data"]).json()["data"]["order"]
    assert o["totals"]["discountPaise"] == 10000
    add_to_cart(client, h, p["id"], 1)
    r = client.post(f"{API}/cart/coupon", json={"code": c["code"]}, headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "COUPON_LIMIT_REACHED"
    log = client.get(f"{API}/admin/coupons/{c['id']}/redemptions", headers=admin).json()["data"]
    assert len(log) == 1 and log[0]["customerEmail"] == e and log[0]["discountPaise"] == 10000 and log[0]["orderId"] == o["id"]
    assert client.get(f"{API}/admin/coupons", headers=admin).json()["data"][0]["usedCount"] >= 0
