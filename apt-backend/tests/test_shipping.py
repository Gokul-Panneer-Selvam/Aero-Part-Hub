"""M07 — shipping: chargeable weight and zones, delivery checks, courier booking, tracking feed (webhook + poller), exceptions."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from helpers import ADDRESS, API, add_address, add_to_cart, make_product, uid, download
from test_orders import customer, delivered_order, detail, mails, move, new_order, packed_order, pay, ship
from test_replacements import requested as replacement_requested, review
from sqlalchemy import text

from clients.exceptions import CarrierPayloadInvalid, CarrierUnavailable
from utils.exceptions import AppException
from clients.shipping_client import Booking, BookingRequest, RateCardCarrier, ShippingCarrierFactory, TrackEvent, delivery_window


class FakeCarrier(RateCardCarrier):
    """A courier with an API, standing in for a real one: books parcels, serves scans and sends webhooks."""

    code = "fake"
    supports_booking = True
    scans: dict[str, list[TrackEvent]] = {}
    fail_book = False
    fail_track = False
    booked: list[BookingRequest] = []
    counter = 0

    def book(self, request: BookingRequest) -> Booking:
        if FakeCarrier.fail_book:
            raise CarrierUnavailable()
        FakeCarrier.counter += 1
        FakeCarrier.booked.append(request)
        awb = f"FK{uid('')[1:].upper()}{FakeCarrier.counter}"
        return Booking(awb, f"https://track.example.com/{awb}", b"%PDF-1.4 fake label", "application/pdf")

    def track(self, awb: str) -> list[TrackEvent]:
        if FakeCarrier.fail_track:
            raise CarrierUnavailable()
        return FakeCarrier.scans.get(awb, [])

    def parse_webhook(self, raw_body: bytes) -> list[TrackEvent]:
        try:
            items = json.loads(raw_body)["events"]
            return [TrackEvent(i["awb"], i["status"], datetime.fromisoformat(i["at"]), i.get("location", ""), "", i.get("id")) for i in items]
        except (ValueError, KeyError, TypeError):
            raise CarrierPayloadInvalid()

    @classmethod
    def reset(cls):
        cls.scans, cls.booked, cls.fail_book, cls.fail_track = {}, [], False, False


@pytest.fixture()
def courier():
    """Switch the shop to a courier that can book and track, then back."""
    from config import AppConfig

    cfg = AppConfig.get()
    FakeCarrier.reset()
    ShippingCarrierFactory.register("fake", lambda session: FakeCarrier(__import__("clients.shipping_client", fromlist=["x"]).ShippingSettingsService(session).get()))
    cfg.shipping_provider = "fake"
    yield FakeCarrier
    cfg.shipping_provider = "ratecard"
    ShippingCarrierFactory._registry.pop("fake", None)
    FakeCarrier.reset()


def at(minutes_ago=4):  # scans cannot predate the order (5 minutes of clock skew allowed), and the test orders are seconds old
    return datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)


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


# ───────────────────────── booking (FR-049) ─────────────────────────
def test_without_a_courier_integration_a_tracking_number_is_required(client, admin):
    _, _, number, _ = packed_order(client, admin)
    r = client.post(f"{API}/admin/orders/{number}/shipments", json={}, headers=admin)
    assert r.status_code == 422 and r.json()["error"]["code"] == "AWB_REQUIRED"
    assert status_of(client, admin, number)["status"] == "packed"


def test_the_courier_integration_books_the_parcel_and_supplies_a_label(client, admin, db, courier):
    _, h, number, (p,) = packed_order(client, admin, qty=2)
    r = client.post(f"{API}/admin/orders/{number}/shipments", json={"packages": [{"weightGrams": 800, "lengthCm": 20, "widthCm": 15, "heightCm": 10}]}, headers=admin)
    assert r.status_code == 201, r.text
    sh = r.json()["data"]["shipments"][0]
    assert sh["carrier"] == "fake" and sh["awb"].startswith("FK") and sh["trackingUrl"] == f"https://track.example.com/{sh['awb']}"
    assert status_of(client, admin, number)["status"] == "shipped"
    booked = courier.booked[-1]
    assert (booked.order_number, booked.kind, booked.parcels[0].weight_grams, booked.parcels[0].length_cm, booked.declared_value_paise > 0) == (number, "forward", 800, 20, True)
    assert booked.address["postalCode"] == ADDRESS["postalCode"]
    label = download(client, client.get(f"{API}/admin/orders/{number}/shipments/{sh['id']}/label", headers=admin))
    assert label.status_code == 200 and label.content.startswith(b"%PDF") and label.headers["content-type"] == "application/pdf"
    assert client.get(f"{API}/admin/orders/{number}/shipments/shp_nope/label", headers=admin).status_code == 404
    assert db.execute(text("SELECT packages FROM shipments WHERE awb = :a"), {"a": sh["awb"]}).scalar_one() == [{"weightGrams": 800, "lengthCm": 20, "widthCm": 15, "heightCm": 10}]
    assert detail(client, h, number)["shipments"][0]["trackingUrl"] == sh["trackingUrl"]


def test_default_parcel_is_the_order_weight_and_a_failed_booking_changes_nothing(client, admin, db, courier):
    _, _, number, (p,) = packed_order(client, admin, qty=2)
    from helpers import stock_of

    before = stock_of(db, p["id"])
    courier.fail_book = True
    r = client.post(f"{API}/admin/orders/{number}/shipments", json={}, headers=admin)
    assert r.status_code == 502 and r.json()["error"]["code"] == "CARRIER_UNAVAILABLE"
    o = status_of(client, admin, number)
    assert o["status"] == "packed" and o["shipments"] == [] and stock_of(db, p["id"]) == before
    courier.fail_book = False
    assert client.post(f"{API}/admin/orders/{number}/shipments", json={}, headers=admin).status_code == 201
    assert courier.booked[-1].parcels[0].weight_grams == 600  # 2 x 300 g


def test_staff_can_still_enter_a_tracking_number_by_hand_and_a_link_template_fills_the_url(client, admin, monkeypatch):
    from config import AppConfig

    monkeypatch.setattr(AppConfig.get(), "carrier_tracking_url_template", "https://track.example.org/?awb={awb}")
    _, _, number, _ = packed_order(client, admin)
    sh = ship(client, admin, number, awb="HAND-1234").json()["data"]["shipments"][0]
    assert sh["carrier"] == "courier" and sh["trackingUrl"] == "https://track.example.org/?awb=HAND-1234"
    _, _, other, _ = packed_order(client, admin)
    sh = ship(client, admin, other, awb="HAND-5678", trackingUrl="https://own.example.com/5678").json()["data"]["shipments"][0]
    assert sh["trackingUrl"] == "https://own.example.com/5678"


# ───────────────────────── tracking feed (FR-039, FR-051) ─────────────────────────
def booked_order(client, admin, courier):
    email, h, number, products = packed_order(client, admin)
    sh = client.post(f"{API}/admin/orders/{number}/shipments", json={}, headers=admin).json()["data"]["shipments"][0]
    return email, h, number, sh


def feed(client, events, key="webhook-key"):
    return client.post(f"{API}/webhooks/courier", content=json.dumps({"events": events}), headers={"X-AeroPartHub-Webhook-Key": key, "Content-Type": "application/json"})


def event(awb, status, minutes_ago=1, **extra):
    return {"awb": awb, "status": status, "at": at(minutes_ago).isoformat(), **extra}


def test_webhook_is_authenticated_deduplicated_and_drives_the_order(client, admin, courier, monkeypatch):
    from config import AppConfig

    email, h, number, sh = booked_order(client, admin, courier)
    assert feed(client, [event(sh["awb"], "in_transit")]).status_code == 401  # no key configured: the route is closed
    monkeypatch.setattr(AppConfig.get(), "carrier_webhook_key", "webhook-key")
    assert feed(client, [event(sh["awb"], "in_transit")], key="wrong").status_code == 401
    assert feed(client, [event(sh["awb"], "in_transit")], key="").status_code == 401
    r = feed(client, [event(sh["awb"], "in_transit", 4, id="e1", location="Hub"), event("NOPE-1", "in_transit"), event(sh["awb"], "out_for_delivery", 3, id="e2")])
    assert r.status_code == 200 and r.json()["data"] == {"received": 3, "recorded": 2, "unknown": 1}
    assert feed(client, [event(sh["awb"], "out_for_delivery", 3, id="e2")]).json()["data"]["recorded"] == 0  # same carrier event id
    assert detail(client, h, number)["shipments"][0]["status"] == "out_for_delivery"
    assert len(mails(email, "order_out_for_delivery")) == 1
    r = feed(client, [event(sh["awb"], "delivered", 1, id="e3"), event(sh["awb"], "in_transit", 2, id="e0")])  # late scan after the final one
    assert r.json()["data"]["recorded"] == 2
    d = detail(client, h, number)
    assert d["status"] == "delivered" and d["shipments"][0]["status"] == "delivered" and len(mails(email, "order_delivered")) == 1
    assert [e["status"] for e in d["shipments"][0]["events"]].count("in_transit") == 2  # kept in the history
    assert feed(client, [{"awb": sh["awb"]}]).status_code == 400
    assert client.post(f"{API}/webhooks/courier", content=b"not json", headers={"X-AeroPartHub-Webhook-Key": "webhook-key"}).status_code == 400


def test_scans_without_an_event_id_are_deduplicated_by_status_and_time(client, admin, courier, monkeypatch):
    from config import AppConfig

    monkeypatch.setattr(AppConfig.get(), "carrier_webhook_key", "webhook-key")
    _, _, number, sh = booked_order(client, admin, courier)
    scan = event(sh["awb"], "in_transit", 4)
    assert feed(client, [scan]).json()["data"]["recorded"] == 1
    assert feed(client, [scan]).json()["data"]["recorded"] == 0
    assert feed(client, [event(sh["awb"], "in_transit", 2)]).json()["data"]["recorded"] == 1  # a new scan at a new time


def test_webhook_is_unavailable_without_a_courier_integration(client, monkeypatch):
    from config import AppConfig

    monkeypatch.setattr(AppConfig.get(), "carrier_webhook_key", "webhook-key")
    r = feed(client, [event("X1", "in_transit")])
    assert r.status_code == 404 and r.json()["error"]["code"] == "CARRIER_WEBHOOK_UNAVAILABLE"


def test_poller_pulls_scans_for_open_shipments_only_and_survives_courier_outages(client, admin, courier, db):
    from modules.shipping.shipping_tracking_service import poll_open_shipments

    _, h, number, sh = booked_order(client, admin, courier)
    _, _, done, done_sh = booked_order(client, admin, courier)
    courier.scans[sh["awb"]] = [TrackEvent(sh["awb"], "in_transit", at(4), "Hub", "", "p1"), TrackEvent(sh["awb"], "out_for_delivery", at(3), "Local", "", "p2")]
    courier.scans[done_sh["awb"]] = [TrackEvent(done_sh["awb"], "delivered", at(3), "", "", "d1")]
    assert poll_open_shipments() == 3
    assert poll_open_shipments() == 0  # nothing new; the delivered shipment is no longer asked about
    assert detail(client, h, number)["shipments"][0]["status"] == "out_for_delivery" and status_of(client, admin, done)["status"] == "delivered"
    courier.scans[sh["awb"]].append(TrackEvent(sh["awb"], "delivered", at(1), "", "", "p3"))
    courier.fail_track = True
    assert poll_open_shipments() == 0  # courier down: no error, no change
    courier.fail_track = False
    assert poll_open_shipments() == 1 and status_of(client, admin, number)["status"] == "delivered"
    db.rollback()
    assert db.execute(text("SELECT last_polled_at IS NOT NULL FROM shipments WHERE awb = :a"), {"a": sh["awb"]}).scalar_one() is True


def test_poller_does_nothing_without_a_courier_integration(client, admin):
    from modules.shipping.shipping_tracking_service import poll_open_shipments

    packed = packed_order(client, admin)
    ship(client, admin, packed[2])
    assert poll_open_shipments() == 0


def test_poller_ignores_scans_with_impossible_times(client, admin, courier):
    from modules.shipping.shipping_tracking_service import poll_open_shipments

    _, _, number, sh = booked_order(client, admin, courier)
    courier.scans[sh["awb"]] = [TrackEvent(sh["awb"], "delivered", datetime.now(timezone.utc) + timedelta(days=2), "", "", "f1"), TrackEvent(sh["awb"], "in_transit", at(3), "", "", "f2")]
    assert poll_open_shipments() == 1
    assert status_of(client, admin, number)["status"] == "shipped"


def test_admin_refresh_pulls_scans_now(client, admin, courier):
    _, _, number, sh = booked_order(client, admin, courier)
    ep = f"{API}/admin/orders/{number}/shipments/{sh['id']}/refresh"
    courier.scans[sh["awb"]] = [TrackEvent(sh["awb"], "in_transit", at(4), "Hub", "", "r1")]
    r = client.post(ep, headers=admin)
    assert r.status_code == 200 and r.json()["data"]["shipments"][0]["status"] == "in_transit"
    assert client.post(ep, headers=admin).status_code == 200  # repeating is harmless
    _, _, manual, _ = packed_order(client, admin)
    msh = ship(client, admin, manual, awb="MAN-0001").json()["data"]["shipments"][0]
    ep2 = f"{API}/admin/orders/{manual}/shipments/{msh['id']}/refresh"
    r = client.post(ep2, headers=admin)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CARRIER_TRACKING_UNAVAILABLE"  # booked by hand with another carrier name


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
def test_reverse_pickup_is_booked_through_the_courier_when_available(client, admin, courier):
    email, h, number, _, ref = replacement_requested(client, admin)
    review(client, admin, ref, "approve")
    r = review(client, admin, ref, "reverse-pickup")
    assert r.status_code == 201, r.text
    pickup = r.json()["data"]["reversePickup"]
    assert pickup["carrier"] == "fake" and pickup["kind"] == "reverse_pickup" and pickup["trackingUrl"].startswith("https://track.example.com/")
    booked = courier.booked[-1]
    assert (booked.kind, booked.parcels[0].weight_grams, booked.order_number) == ("reverse_pickup", 300, number)
    assert pickup["awb"] in mails(email, "replacement_update")[-1].text


def test_reverse_pickup_without_a_courier_integration_needs_a_tracking_number(client, admin):
    _, _, _, _, ref = replacement_requested(client, admin)
    review(client, admin, ref, "approve")
    r = review(client, admin, ref, "reverse-pickup")
    assert r.status_code == 422 and r.json()["error"]["code"] == "AWB_REQUIRED"
    assert review(client, admin, ref, "reverse-pickup", awb=uid("RVP")).status_code == 201


def test_shipping_permissions(client, admin, courier):
    from conftest import staff_login

    _, _, number, sh = booked_order(client, admin, courier)
    base = f"{API}/admin/orders/{number}/shipments/{sh['id']}"
    for who in ("inventory@aeroparthub.co", "support@aeroparthub.co"):
        _, staff = staff_login(client, who)
        assert client.get(f"{base}/label", headers=staff).status_code == 403
        assert client.post(f"{base}/refresh", headers=staff).status_code == 403
    _, manager = staff_login(client, "orders@aeroparthub.co")
    assert client.get(f"{base}/label", headers=manager).status_code == 200
    assert client.post(f"{base}/refresh", headers=manager).status_code == 200
