"""M04 — cart (FR-030, 031, 033, 036) and coupons (FR-035)."""
from datetime import date, timedelta

import pytest
from conftest import GOOD_PASSWORD, MOBILE, customer_login, register_customer
from helpers import API, add_to_cart, make_product, new_brand, seeded_id, uid
from sqlalchemy import text


def customer(client):
    e = f"{uid('c')}@example.com"
    return e, register_customer(client, e)[1]


def guest_cart(client, product_id, qty=1, token=None):
    """Guest cart as a native client: the cart token comes back in the body and is sent as X-Cart-Token."""
    h = {**MOBILE, **({"X-Cart-Token": token} if token else {})}
    r = client.post(f"{API}/cart/items", json={"productId": product_id, "quantity": qty}, headers=h)
    return r


# ───────────────────────── guest + customer cart ─────────────────────────
def test_empty_cart_view(client):
    r = client.get(f"{API}/cart", headers=MOBILE)
    assert r.status_code == 200 and r.json()["data"]["items"] == [] and r.json()["data"]["totals"]["itemCount"] == 0 and r.json()["data"]["id"] is None
    _, h = customer(client)
    assert client.get(f"{API}/cart", headers=h).json()["data"]["items"] == []


def test_guest_cart_roundtrip_with_token(client, admin):
    p = make_product(client, admin, stock=20, price=100000)
    r = guest_cart(client, p["id"], 2)
    assert r.status_code == 200
    token = r.json()["data"]["cartToken"]
    assert token and r.json()["data"]["totals"]["itemCount"] == 2 and r.json()["data"]["totals"]["subtotalPaise"] == 200000
    line = r.json()["data"]["items"][0]
    assert line["quantity"] == 2 and line["unitPaise"] == 100000 and line["linePaise"] == 200000 and line["product"]["name"].startswith("Cart Test") and line["product"]["primaryImage"]["url"]
    # same token = same cart; adding again increases the line instead of duplicating it
    r2 = guest_cart(client, p["id"], 3, token)
    assert "cartToken" not in r2.json()["data"] and len(r2.json()["data"]["items"]) == 1 and r2.json()["data"]["items"][0]["quantity"] == 5
    assert client.get(f"{API}/cart", headers={**MOBILE, "X-Cart-Token": token}).json()["data"]["totals"]["itemCount"] == 5
    assert client.get(f"{API}/cart", headers={**MOBILE, "X-Cart-Token": "wrong"}).json()["data"]["items"] == []  # an unknown token sees nothing
    # update / remove
    lid = r2.json()["data"]["items"][0]["id"]
    h = {**MOBILE, "X-Cart-Token": token}
    assert client.patch(f"{API}/cart/items/{lid}", json={"quantity": 1}, headers=h).json()["data"]["totals"]["itemCount"] == 1
    assert client.patch(f"{API}/cart/items/{lid}", json={"quantity": 0}, headers=h).json()["data"]["items"] == []
    assert client.patch(f"{API}/cart/items/cli_nope", json={"quantity": 1}, headers=h).status_code == 404


def test_guest_cookie_for_browsers(web, admin, client):
    p = make_product(client, admin, stock=5)
    r = web.post(f"{API}/cart/items", json={"productId": p["id"], "quantity": 1})
    assert r.status_code == 200 and "cartToken" not in r.json()["data"]
    c = r.headers["set-cookie"].lower()
    assert "zp_cart=" in c and "httponly" in c and "max-age=2592000" in c
    assert web.get(f"{API}/cart").json()["data"]["totals"]["itemCount"] == 1  # cookie is sent back automatically


def test_cart_persists_across_sessions_for_customers(client, admin):
    p = make_product(client, admin, stock=10)
    e, h = customer(client)
    add_to_cart(client, h, p["id"], 2)
    assert client.post(f"{API}/auth/logout", headers=h).status_code == 204
    _, h2 = customer_login(client, e)
    assert client.get(f"{API}/cart", headers=h2).json()["data"]["totals"]["itemCount"] == 2  # FR-030
    _, other = customer(client)
    assert client.get(f"{API}/cart", headers=other).json()["data"]["items"] == []  # carts are private
    line = client.get(f"{API}/cart", headers=h2).json()["data"]["items"][0]["id"]
    assert client.patch(f"{API}/cart/items/{line}", json={"quantity": 5}, headers=other).status_code == 404  # no cart / not their line


def test_validation_of_add_to_cart(client, admin):
    _, h = customer(client)
    assert client.post(f"{API}/cart/items", json={"productId": "prd_nope", "quantity": 1}, headers=h).status_code == 404
    p = make_product(client, admin, stock=5)
    assert client.post(f"{API}/cart/items", json={"productId": p["id"], "quantity": 0}, headers=h).status_code == 422
    assert client.post(f"{API}/cart/items", json={"productId": p["id"], "quantity": 1, "price": 1}, headers=h).status_code == 422  # clients cannot send prices
    draft = make_product(client, admin, start=False)
    assert client.post(f"{API}/cart/items", json={"productId": draft["id"], "quantity": 1}, headers=h).status_code == 404  # not on sale


# ───────────────────────── FR-036 stock validation ─────────────────────────
def test_quantity_is_capped_at_available_stock_with_a_warning(client, admin):
    p = make_product(client, admin, stock=3)
    _, h = customer(client)
    v = add_to_cart(client, h, p["id"], 10)
    assert v["items"][0]["quantity"] == 3 and v["items"][0]["maxQuantity"] == 3
    w = [x for x in v["warnings"] if x["code"] == "STOCK_CAPPED"]
    assert w and w[0]["message"] == "Only 3 left in stock" and w[0]["available"] == 3 and w[0]["lineId"] == v["items"][0]["id"]
    lid = v["items"][0]["id"]
    up = client.patch(f"{API}/cart/items/{lid}", json={"quantity": 99}, headers=h).json()["data"]
    assert up["items"][0]["quantity"] == 3 and any(x["message"] == "Only 3 left in stock" for x in up["warnings"])
    assert add_to_cart(client, h, p["id"], 1)["items"][0]["quantity"] == 3  # adding more cannot exceed it either


def test_out_of_stock_cannot_be_added_and_stock_drops_are_reflected(client, admin, db):
    p = make_product(client, admin, stock=2)
    _, h = customer(client)
    add_to_cart(client, h, p["id"], 2)
    db.execute(text("UPDATE inventory_levels SET on_hand = 1 WHERE product_id = :p"), {"p": p["id"]})
    db.commit()
    v = client.get(f"{API}/cart", headers=h).json()["data"]  # stock fell: the cart auto-adjusts
    assert v["items"][0]["quantity"] == 1 and v["warnings"][0]["code"] == "STOCK_CAPPED" and v["totals"]["itemCount"] == 1
    db.execute(text("UPDATE inventory_levels SET on_hand = 0 WHERE product_id = :p"), {"p": p["id"]})
    db.commit()
    v = client.get(f"{API}/cart", headers=h).json()["data"]
    assert v["items"][0]["unavailable"] is True and v["totals"]["subtotalPaise"] == 0 and v["warnings"][0]["code"] == "OUT_OF_STOCK"
    r = client.post(f"{API}/cart/items", json={"productId": p["id"], "quantity": 1}, headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "OUT_OF_STOCK"


def test_stopped_product_leaves_the_total(client, admin):
    keep, drop = make_product(client, admin, stock=5, price=100000), make_product(client, admin, stock=5, price=50000)
    _, h = customer(client)
    add_to_cart(client, h, keep["id"], 1)
    add_to_cart(client, h, drop["id"], 1)
    assert client.post(f"{API}/admin/products/{drop['id']}/stop-sale", headers=admin).status_code == 200
    v = client.get(f"{API}/cart", headers=h).json()["data"]
    assert v["totals"]["subtotalPaise"] == 100000 and any(w["code"] == "UNAVAILABLE" for w in v["warnings"])
    assert [i["unavailable"] for i in v["items"]] == [False, True]


def test_price_and_deal_changes_are_picked_up(client, admin):
    p = make_product(client, admin, stock=5, price=100000)
    _, h = customer(client)
    add_to_cart(client, h, p["id"], 1)
    r = client.patch(f"{API}/admin/products/{p['id']}", json={"sellingPaise": 120000}, headers={**admin, "If-Match": f'"{p["version"]}"'})
    assert r.status_code == 200
    assert client.get(f"{API}/cart", headers=h).json()["data"]["totals"]["subtotalPaise"] == 120000  # never a stale client-side price


# ───────────────────────── FR-033 pre-orders ─────────────────────────
def test_pre_order_products_can_be_ordered_with_expected_date(client, admin):
    expected = (date.today() + timedelta(days=30)).isoformat()
    p = make_product(client, admin, stock=0, pre_order=True, expected=expected)
    _, h = customer(client)
    v = add_to_cart(client, h, p["id"], 25)  # pre-orders are limited per order
    line = v["items"][0]
    assert line["preOrder"] is True and line["expectedAvailableOn"] == expected and line["quantity"] == 10 and line["maxQuantity"] == 10
    assert v["hasPreOrder"] is True and line["product"]["availability"]["state"] == "pre_order" and line["product"]["badges"] == ["pre_order"]
    assert any(w["code"] == "STOCK_CAPPED" and "10" in w["message"] for w in v["warnings"])
    # a normal out-of-stock product (no pre-order flag) is refused
    oos = make_product(client, admin, stock=0)
    assert client.post(f"{API}/cart/items", json={"productId": oos["id"], "quantity": 1}, headers=h).status_code == 409


# ───────────────────────── merge after sign-in ─────────────────────────
def test_merge_guest_cart_sums_and_caps_without_double_counting(client, admin):
    a, b, c = (make_product(client, admin, stock=s, price=100000) for s in (10, 4, 10))
    e, h = customer(client)
    add_to_cart(client, h, a["id"], 2)
    add_to_cart(client, h, b["id"], 3)
    g = guest_cart(client, a["id"], 3)
    token = g.json()["data"]["cartToken"]
    guest_cart(client, b["id"], 3, token)
    guest_cart(client, c["id"], 1, token)
    r = client.post(f"{API}/cart/merge", headers={**h, "X-Cart-Token": token})
    assert r.status_code == 200
    qty = {i["product"]["id"]: i["quantity"] for i in r.json()["data"]["items"]}
    assert qty == {a["id"]: 5, b["id"]: 4, c["id"]: 1}  # a: 2+3, b: 3+3 capped at stock 4, c: moved over
    # merging the same guest cart again must not count it twice (the guest cart is gone)
    r2 = client.post(f"{API}/cart/merge", headers={**h, "X-Cart-Token": token})
    assert {i["product"]["id"]: i["quantity"] for i in r2.json()["data"]["items"]} == qty
    assert client.get(f"{API}/cart", headers={**MOBILE, "X-Cart-Token": token}).json()["data"]["items"] == []
    assert client.post(f"{API}/cart/merge").status_code == 401


# ───────────────────────── FR-031 wishlist -> cart ─────────────────────────
def test_move_wishlist_item_to_cart(client, admin):
    p, empty = make_product(client, admin, stock=5), make_product(client, admin, stock=1)
    _, h = customer(client)
    for x in (p, empty):
        assert client.put(f"{API}/me/wishlist/{x['id']}", headers=h).status_code == 204
    r = client.post(f"{API}/me/wishlist/{p['id']}/move-to-cart", headers=h)
    assert r.status_code == 200 and r.json()["data"]["totals"]["itemCount"] == 1
    assert p["id"] not in [x["id"] for x in client.get(f"{API}/me/wishlist", headers=h).json()["data"]["data"]]
    # an item that sold out stays on the wishlist and says so
    from clients.db_client import Database

    with Database.get_instance().session() as s:
        s.execute(text("UPDATE inventory_levels SET on_hand = 0 WHERE product_id = :p"), {"p": empty["id"]})
        s.commit()
    r = client.post(f"{API}/me/wishlist/{empty['id']}/move-to-cart", headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "OUT_OF_STOCK"
    w = client.get(f"{API}/me/wishlist", headers=h).json()["data"]["data"]
    assert [x["id"] for x in w] == [empty["id"]] and w[0]["availability"]["state"] == "out_of_stock"


# ───────────────────────── coupons: admin ─────────────────────────
def coupon_body(**over):
    return {"code": uid("cp").upper().replace("-", "")[:12], "discountType": "percentage", "value": 10, "minOrderPaise": 0, **over}


def test_admin_coupon_lifecycle(client, admin):
    code = coupon_body()["code"]
    r = client.post(f"{API}/admin/coupons", json=coupon_body(code=code.lower(), maxDiscountPaise=50000, usageLimit=100, perCustomerLimit=2, expiresOn=(date.today() + timedelta(days=30)).isoformat()), headers=admin)
    assert r.status_code == 201 and r.json()["data"]["code"] == code and r.json()["data"]["state"] == "active" and r.headers["ETag"] == '"1"'  # codes are stored upper-case
    cid = r.json()["data"]["id"]
    assert client.post(f"{API}/admin/coupons", json=coupon_body(code=code), headers=admin).json()["error"]["code"] == "COUPON_EXISTS"
    for bad in ({"code": "a b"}, {"code": "AB"}, {"value": 150}, {"value": 0}, {"discountType": "amount", "maxDiscountPaise": 10}, {"startsOn": "2030-02-01", "expiresOn": "2030-01-01"}, {"eligibility": {"categoryIds": ["cat_nope"]}}, {"eligibility": {"productIds": ["prd_nope"]}}, {"bogus": 1}):
        assert client.post(f"{API}/admin/coupons", json=coupon_body(**bad), headers=admin).status_code == 422, bad
    assert client.patch(f"{API}/admin/coupons/{cid}", json={"value": 15}, headers=admin).status_code == 428
    up = client.patch(f"{API}/admin/coupons/{cid}", json={"value": 15, "minOrderPaise": 1000}, headers={**admin, "If-Match": '"1"'})
    assert up.status_code == 200 and up.json()["data"]["value"] == 15 and up.json()["data"]["minOrderPaise"] == 1000
    assert client.patch(f"{API}/admin/coupons/{cid}", json={"value": 20}, headers={**admin, "If-Match": '"1"'}).status_code == 412
    assert client.post(f"{API}/admin/coupons/{cid}/deactivate", headers=admin).json()["data"]["state"] == "inactive"
    assert client.post(f"{API}/admin/coupons/{cid}/activate", headers=admin).json()["data"]["state"] == "active"
    assert code in [c["code"] for c in client.get(f"{API}/admin/coupons", params={"state": "active"}, headers=admin).json()["data"]]
    assert client.get(f"{API}/admin/coupons/{cid}/redemptions", headers=admin).json()["data"] == []
    assert client.post(f"{API}/admin/coupons/cpn_nope/activate", headers=admin).status_code == 404
    # only Owner/Admin
    from conftest import staff_login

    _, inv = staff_login(client, "inventory@aeroparthub.co")
    assert client.get(f"{API}/admin/coupons", headers=inv).status_code == 403


# ───────────────────────── coupons: applying them ─────────────────────────
def mkcoupon(client, admin, **over):
    r = client.post(f"{API}/admin/coupons", json=coupon_body(**over), headers=admin)
    assert r.status_code == 201, r.text
    return r.json()["data"]


def apply(client, h, code):
    return client.post(f"{API}/cart/coupon", json={"code": code}, headers=h)


def test_apply_percentage_and_flat_coupons(client, admin):
    p = make_product(client, admin, stock=20, price=100000)
    _, h = customer(client)
    add_to_cart(client, h, p["id"], 3)  # ₹3,000
    pct = mkcoupon(client, admin, value=10)
    v = apply(client, h, pct["code"].lower()).json()["data"]  # case-insensitive
    assert v["coupon"] == {"code": pct["code"], "applied": True, "discountPaise": 30000} and v["totals"]["discountPaise"] == 30000 and v["totals"]["totalPaise"] == 270000
    flat = mkcoupon(client, admin, discountType="amount", value=50000)
    assert apply(client, h, flat["code"]).json()["data"]["totals"]["discountPaise"] == 50000
    capped = mkcoupon(client, admin, value=50, maxDiscountPaise=20000)
    assert apply(client, h, capped["code"]).json()["data"]["totals"]["discountPaise"] == 20000
    huge = mkcoupon(client, admin, discountType="amount", value=99999999)
    assert apply(client, h, huge["code"]).json()["data"]["totals"]["discountPaise"] == 300000  # never more than the cart
    v = client.delete(f"{API}/cart/coupon", headers=h).json()["data"]
    assert v["coupon"] is None and v["totals"]["discountPaise"] == 0


def test_coupon_errors_are_clear(client, admin, db):
    p = make_product(client, admin, stock=20, price=100000)
    e, h = customer(client)
    err = lambda r: r.json()["error"]
    assert apply(client, h, "WHATEVER").status_code == 404  # no cart yet
    add_to_cart(client, h, p["id"], 1)
    assert err(apply(client, h, "NOSUCHCODE"))["code"] == "COUPON_INVALID"
    assert apply(client, h, "").status_code == 422
    expired = mkcoupon(client, admin, expiresOn=(date.today() - timedelta(days=1)).isoformat())
    assert err(apply(client, h, expired["code"]))["code"] == "COUPON_EXPIRED"
    future = mkcoupon(client, admin, startsOn=(date.today() + timedelta(days=5)).isoformat())
    assert err(apply(client, h, future["code"]))["code"] == "COUPON_NOT_STARTED"
    minimum = mkcoupon(client, admin, minOrderPaise=500000)
    r = apply(client, h, minimum["code"])
    assert err(r)["code"] == "COUPON_MIN_ORDER" and "₹4,000" in err(r)["message"]
    off = mkcoupon(client, admin)
    client.post(f"{API}/admin/coupons/{off['id']}/deactivate", headers=admin)
    assert err(apply(client, h, off["code"]))["code"] == "COUPON_INVALID"
    limited = mkcoupon(client, admin, usageLimit=1)
    db.execute(text("INSERT INTO coupon_redemptions (id, coupon_id, customer_id, order_id, discount_paise) SELECT 'rdm_x1', :c, id, 'ord_x', 100 FROM customers LIMIT 1"), {"c": limited["id"]})
    db.commit()
    assert err(apply(client, h, limited["code"]))["code"] == "COUPON_LIMIT_REACHED"
    own = mkcoupon(client, admin, perCustomerLimit=1)
    cust = db.execute(text("SELECT id FROM customers WHERE email = :e"), {"e": e}).scalar_one()
    db.execute(text("INSERT INTO coupon_redemptions (id, coupon_id, customer_id, order_id, discount_paise) VALUES ('rdm_x2', :c, :u, 'ord_y', 100)"), {"c": own["id"], "u": cust})
    db.commit()
    assert err(apply(client, h, own["code"]))["code"] == "COUPON_LIMIT_REACHED"
    # a released redemption (cancelled order) gives the use back
    db.execute(text("UPDATE coupon_redemptions SET released_at = now() WHERE id = 'rdm_x2'"))
    db.commit()
    assert apply(client, h, own["code"]).status_code == 200


def test_coupon_eligibility_by_product_and_category_and_deal_items(client, admin):
    p1, p2 = make_product(client, admin, stock=20, price=100000), make_product(client, admin, stock=20, price=100000)
    _, h = customer(client)
    add_to_cart(client, h, p1["id"], 1)
    add_to_cart(client, h, p2["id"], 1)
    only_p1 = mkcoupon(client, admin, value=50, eligibility={"productIds": [p1["id"]]})
    assert apply(client, h, only_p1["code"]).json()["data"]["totals"]["discountPaise"] == 50000  # 50% of p1 only
    cat = mkcoupon(client, admin, value=10, eligibility={"categoryIds": [p1["category"]["id"]]})
    assert apply(client, h, cat["code"]).json()["data"]["totals"]["discountPaise"] == 20000
    other = mkcoupon(client, admin, eligibility={"productIds": [seeded_id(client, "PP-6S-01")]})
    r = apply(client, h, other["code"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "COUPON_NOT_ELIGIBLE"
    # items on an active deal are excluded from coupons (business decision: no stacking, configurable)
    deal_product = make_product(client, admin, stock=20, price=100000)
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    d = client.post(f"{API}/admin/deals", json={"name": "Deal", "placement": "week_deal", "productId": deal_product["id"], "discountType": "percentage", "value": 10, "startsAt": (now - timedelta(hours=1)).isoformat(), "endsAt": (now + timedelta(days=1)).isoformat()}, headers=admin)
    assert d.status_code == 201
    client.delete(f"{API}/cart", headers=h)
    add_to_cart(client, h, deal_product["id"], 1)
    r = apply(client, h, mkcoupon(client, admin)["code"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "COUPON_NOT_ELIGIBLE"
    add_to_cart(client, h, p1["id"], 1)
    v = apply(client, h, mkcoupon(client, admin, value=10)["code"]).json()["data"]
    assert v["totals"]["discountPaise"] == 10000  # 10% of the non-deal line only


def test_coupon_is_dropped_when_the_cart_no_longer_qualifies(client, admin):
    p = make_product(client, admin, stock=20, price=100000)
    _, h = customer(client)
    v = add_to_cart(client, h, p["id"], 3)
    c = mkcoupon(client, admin, minOrderPaise=250000)
    assert apply(client, h, c["code"]).status_code == 200
    v = client.patch(f"{API}/cart/items/{v['items'][0]['id']}", json={"quantity": 1}, headers=h).json()["data"]
    assert v["coupon"] is None and v["totals"]["discountPaise"] == 0 and any(w["code"] == "COUPON_REMOVED" and w["reason"] == "COUPON_MIN_ORDER" for w in v["warnings"])


def test_free_shipping_progress(client, admin):
    p = make_product(client, admin, stock=20, price=100000)
    _, h = customer(client)
    t = add_to_cart(client, h, p["id"], 2)["totals"]
    assert t["freeShippingRemainingPaise"] == 300000  # default threshold ₹5,000 (owner-configurable)
    assert add_to_cart(client, h, p["id"], 4)["totals"]["freeShippingRemainingPaise"] == 0
