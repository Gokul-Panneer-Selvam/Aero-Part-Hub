"""M07 — shipping: chargeable weight and zones, delivery checks, manual shipments, exceptions."""
from helpers import ADDRESS, API, add_address, add_to_cart, make_product, uid
from test_orders import customer, detail, mails, move, new_order, packed_order, pay, ship
from test_replacements import requested as replacement_requested, review
from sqlalchemy import text

from utils.exceptions import AppException
from clients.shipping_client import delivery_window


def settings(client, admin, **changes):
    s = client.get(f"{API}/admin/settings/shipping", headers=admin).json()["data"]
    r = client.put(f"{API}/admin/settings/shipping", json={**s, **changes}, headers=admin)
    return s, r


def restore(client, admin, original):
    assert client.put(f"{API}/admin/settings/shipping", json=original, headers=admin).status_code == 200


def status_of(client, admin, number):
    return client.get(f"{API}/admin/orders/{number}", headers=admin).json()["data"]


# ───────────────────────── rates (FR-052) ─────────────────────────
def test_chargeable_weight_uses_the_larger_of_real_and_volumetric():
    from clients.shipping_client import chargeable_weight_grams as cw

    assert cw(300, 40, 30, 20, 5000) == 4800 and cw(6000, 40, 30, 20, 5000) == 6000
    assert cw(300, None, 30, 20, 5000) == 300 and cw(300, 40, 30, 20, 0) == 300
    assert cw(300, 10, 10, 10, 5000) == 300 and cw(100, 11, 11, 11, 5000) == 267  # rounded up


def test_a_bulky_light_parcel_is_charged_by_volume(client, admin):
    from helpers import preview

    bulky = make_product(client, admin, price=100000, weight=300, lengthCm=40, widthCm=30, heightCm=20)
    assert (bulky["lengthCm"], bulky["widthCm"], bulky["heightCm"]) == (40, 30, 20)
    _, h, a = customer(client)
    add_to_cart(client, h, bulky["id"])
    v = preview(client, h, a).json()["data"]
    assert v["shipping"]["weightGrams"] == 4800 and v["shippingPaise"] == 24000  # 3.4 kg slab, not the 0.5 kg real weight
    s, r = settings(client, admin, volumetricDivisor=20000)
    try:
        assert r.status_code == 200
        v = preview(client, h, a).json()["data"]
        assert v["shipping"]["weightGrams"] == 1200 and v["shippingPaise"] == 14000
    finally:
        restore(client, admin, s)


def test_pincode_zone_surcharge_and_settings_validation(client, admin):
    from helpers import preview

    p = make_product(client, admin, price=100000, weight=300)
    _, h, a = customer(client)
    add_to_cart(client, h, p["id"])
    s, r = settings(client, admin, zoneSurcharges=[{"label": "Bengaluru", "prefixes": ["5600"], "extraPaise": 5000}])
    try:
        assert r.status_code == 200
        assert preview(client, h, a).json()["data"]["shippingPaise"] == 6000 + 5000
        add_to_cart(client, h, p["id"], 49)  # over the free-shipping threshold: no surcharge either
        assert preview(client, h, a).json()["data"]["shippingPaise"] == 0
    finally:
        restore(client, admin, s)
    for bad in ({"volumetricDivisor": 0}, {"zoneSurcharges": [{"label": "x", "prefixes": [], "extraPaise": 1}]}, {"zoneSurcharges": [{"label": "x", "prefixes": ["ab"], "extraPaise": 1}]},
                {"zoneSurcharges": "north"}):
        assert settings(client, admin, **bad)[1].status_code == 422


def test_product_dimensions_are_validated_and_editable(client, admin):
    p = make_product(client, admin)
    r = client.patch(f"{API}/admin/products/{p['id']}", json={"lengthCm": 12, "widthCm": 8, "heightCm": 5}, headers={**admin, "If-Match": f'"{p["version"]}"'})
    assert r.status_code == 200 and (r.json()["data"]["lengthCm"], r.json()["data"]["widthCm"], r.json()["data"]["heightCm"]) == (12, 8, 5)
    assert client.patch(f"{API}/admin/products/{p['id']}", json={"lengthCm": 0}, headers={**admin, "If-Match": f'"{r.json()["data"]["version"]}"'}).status_code == 422


# ───────────────────────── delivery checks (FR-050) ─────────────────────────
def test_product_page_delivery_check(client, admin):
    p = make_product(client, admin, price=100000, weight=300)
    r = client.get(f"{API}/products/{p['id']}/delivery", params={"postalCode": "560038"})
    assert r.status_code == 200
    d = r.json()["data"]
    window = delivery_window(3, 7)
    assert d["serviceable"] is True and d["etaDays"] == {"min": 3, "max": 7} and d["shippingPaise"] == 6000 and d["freeShipping"] is False and d["singleOption"] is True
    assert d["estimatedDelivery"] == {"from": window["from"].isoformat(), "to": window["to"].isoformat()}
    assert client.get(f"{API}/products/{p['id']}/delivery", params={"postalCode": "560038", "quantity": 3}).json()["data"]["weightGrams"] == 900
    assert client.get(f"{API}/products/{p['slug']}/delivery", params={"postalCode": "560038", "quantity": 50}).json()["data"]["freeShipping"] is True
    s, _ = settings(client, admin, unserviceablePincodePrefixes=["7440"])
    try:
        blocked = client.get(f"{API}/products/{p['id']}/delivery", params={"postalCode": "744001"}).json()["data"]
        assert blocked["serviceable"] is False and blocked["shippingPaise"] is None and blocked["estimatedDelivery"] is None and blocked["reason"] == "NOT_SERVICEABLE"
    finally:
        restore(client, admin, s)
    assert client.get(f"{API}/products/{p['id']}/delivery", params={"postalCode": "12"}).status_code == 422
    assert client.get(f"{API}/products/{p['id']}/delivery", params={"postalCode": "01abcd"}).json()["error"]["code"] == "INVALID_PINCODE"
    assert client.get(f"{API}/products/prd_nope/delivery", params={"postalCode": "560038"}).status_code == 404
    assert client.get(f"{API}/products/{p['id']}/delivery", params={"postalCode": "560038", "quantity": 0}).status_code == 422
    assert client.get(f"{API}/products/{p['id']}/delivery").status_code == 422


def test_cart_delivery_check_for_guests_and_customers(client, admin):
    p = make_product(client, admin, price=100000, weight=700)
    empty = client.get(f"{API}/cart/delivery", params={"postalCode": "560038"}).json()["data"]
    assert empty["cartEmpty"] is True and empty["shippingPaise"] is None and empty["serviceable"] is True
    _, h, _ = customer(client)
    add_to_cart(client, h, p["id"], 2)
    d = client.get(f"{API}/cart/delivery", params={"postalCode": "560038"}, headers=h).json()["data"]
    assert d["cartEmpty"] is False and d["weightGrams"] == 1400 and d["shippingPaise"] == 14000 and d["estimatedDelivery"]
    guest = client.post(f"{API}/cart/items", json={"productId": p["id"], "quantity": 1}, headers={"X-Client": "mobile"})
    token = guest.json()["data"]["cartToken"]
    g = client.get(f"{API}/cart/delivery", params={"postalCode": "560038"}, headers={"X-Cart-Token": token}).json()["data"]
    assert g["weightGrams"] == 700 and g["shippingPaise"] == 9000
    assert client.get(f"{API}/cart/delivery", params={"postalCode": "5"}).status_code == 422


def test_serviceability_and_preview_show_the_estimated_delivery_date(client, admin):
    from helpers import preview

    r = client.post(f"{API}/checkout/serviceability", json={"postalCode": "560038"}).json()["data"]
    assert r["estimatedDelivery"]["from"] and r["estimatedDelivery"]["to"] >= r["estimatedDelivery"]["from"]
    assert client.post(f"{API}/checkout/serviceability", json={"postalCode": "012345"}).json()["data"]["estimatedDelivery"] is None
    p = make_product(client, admin)
    _, h, a = customer(client)
    add_to_cart(client, h, p["id"])
    assert preview(client, h, a).json()["data"]["shipping"]["estimatedDelivery"]["from"] == r["estimatedDelivery"]["from"]


# ───────────────────────── booking (manual AWB) ─────────────────────────
def test_without_a_courier_integration_a_tracking_number_is_required(client, admin):
    _, _, number, _ = packed_order(client, admin)
    r = client.post(f"{API}/admin/orders/{number}/shipments", json={}, headers=admin)
    assert r.status_code == 422 and r.json()["error"]["code"] == "AWB_REQUIRED"
    assert status_of(client, admin, number)["status"] == "packed"


def test_staff_can_still_enter_a_tracking_number_by_hand_and_a_link_template_fills_the_url(client, admin, monkeypatch):
    from config import AppConfig

    monkeypatch.setattr(AppConfig.get(), "carrier_tracking_url_template", "https://track.example.org/?awb={awb}")
    _, _, number, _ = packed_order(client, admin)
    sh = ship(client, admin, number, awb="HAND-1234").json()["data"]["shipments"][0]
    assert sh["carrier"] == "courier" and sh["trackingUrl"] == "https://track.example.org/?awb=HAND-1234"
    _, _, other, _ = packed_order(client, admin)
    sh = ship(client, admin, other, awb="HAND-5678", trackingUrl="https://own.example.com/5678").json()["data"]["shipments"][0]
    assert sh["trackingUrl"] == "https://own.example.com/5678"


# ───────────────────────── exceptions ─────────────────────────
def test_exception_flags_the_shipment_and_clears_when_it_moves_again(client, admin):
    from test_orders import scan

    _, h, number, _ = packed_order(client, admin)
    sid = ship(client, admin, number).json()["data"]["shipments"][0]["id"]
    assert scan(client, admin, number, sid, "in_transit").status_code == 200
    assert scan(client, admin, number, sid, "exception", note="Recipient not available").status_code == 200
    o = status_of(client, admin, number)
    assert o["status"] == "shipped" and o["shipments"][0]["status"] == "exception"
    flagged = client.get(f"{API}/admin/orders", params={"shipmentStatus": "exception"}, headers=admin).json()["data"]
    assert number in [x["orderNumber"] for x in flagged]
    assert "Recipient not available" not in client.get(f"{API}/me/orders/{number}", headers=h).text  # staff notes stay internal
    assert scan(client, admin, number, sid, "exception").status_code == 200  # repeating changes nothing
    assert scan(client, admin, number, sid, "out_for_delivery").status_code == 200
    assert status_of(client, admin, number)["shipments"][0]["status"] == "out_for_delivery"
    assert number not in [x["orderNumber"] for x in client.get(f"{API}/admin/orders", params={"shipmentStatus": "exception"}, headers=admin).json()["data"]]
    assert scan(client, admin, number, sid, "delivered").status_code == 200
    assert scan(client, admin, number, sid, "exception").status_code == 200
    assert status_of(client, admin, number)["shipments"][0]["status"] == "delivered"


def test_shipment_status_never_goes_backwards():
    from modules.order.order_service import moves_forward as m

    assert m("shipped", "in_transit") and m("in_transit", "out_for_delivery") and m("out_for_delivery", "delivered") and m("shipped", "delivered")
    assert not m("out_for_delivery", "in_transit") and not m("in_transit", "shipped") and not m("in_transit", "in_transit")
    assert m("in_transit", "exception") and m("shipped", "exception") and not m("exception", "exception")
    assert m("exception", "in_transit") and m("exception", "out_for_delivery") and m("exception", "delivered") and not m("exception", "shipped")
    assert m("in_transit", "rto") and m("exception", "rto")
    for final in ("delivered", "rto"):
        assert not any(m(final, s) for s in ("shipped", "in_transit", "out_for_delivery", "delivered", "exception", "rto"))


# ───────────────────────── reverse pickup ─────────────────────────
def test_reverse_pickup_without_a_courier_integration_needs_a_tracking_number(client, admin):
    _, _, _, _, ref = replacement_requested(client, admin)
    review(client, admin, ref, "approve")
    r = review(client, admin, ref, "reverse-pickup")
    assert r.status_code == 422 and r.json()["error"]["code"] == "AWB_REQUIRED"
    assert review(client, admin, ref, "reverse-pickup", awb=uid("RVP")).status_code == 201
