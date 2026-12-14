"""M06 — Razorpay payments: sessions, verification, signed webhooks, failure/retry, expiry, late money and reconciliation (FR-046, FR-047)."""
import base64
import hashlib
import hmac
import json

import httpx
import pytest
from conftest import staff_login
from helpers import API, uid
from sqlalchemy import text
from test_orders import customer, detail, mails, new_order

from clients.payment_client import MockGateway


@pytest.fixture(autouse=True)
def _gateway():
    MockGateway.reset()
    yield
    MockGateway.reset()


def open_session(client, h, number, expect=201):
    r = client.post(f"{API}/orders/{number}/payments", headers=h)
    assert r.status_code == expect, r.text
    return r.json()["data"] if r.status_code < 400 else r.json()


def fresh(client, admin, **kw):
    email, h, order, _ = new_order(client, admin, **kw)
    return email, h, order, open_session(client, h, order["orderNumber"])


def entity(session, payment_id, status, amount=None, **extra):
    return {"id": payment_id, "order_id": session["providerOrderId"], "amount": session["amountPaise"] if amount is None else amount, "currency": "INR", "status": status, "method": "upi", **extra}


def webhook(client, event, ent, event_id=None, sign=True, headers=None, payload_extra=None):
    body = json.dumps({"event": event, "payload": {"payment": {"entity": ent}, **(payload_extra or {})}}).encode()
    h = {"X-Razorpay-Signature": MockGateway.webhook_signature(body) if sign else "bad", "Content-Type": "application/json", **(headers if headers is not None else {"X-Razorpay-Event-Id": event_id or uid("evt")})}
    return client.post(f"{API}/webhooks/razorpay", content=body, headers=h)


def pay_id():
    return uid("pay_t")


def capture(client, session, payment_id=None, **kw):
    pid = payment_id or pay_id()
    return webhook(client, "payment.captured", entity(session, pid, "captured", **kw))


def status_of(client, admin, number):
    return client.get(f"{API}/admin/orders/{number}", headers=admin).json()["data"]


def expire_now(db, number):
    from modules.checkout.checkout_service import expire_unpaid_orders

    db.execute(text("UPDATE orders SET payment_deadline = now() - interval '1 hour' WHERE order_number = :n"), {"n": number})
    db.commit()
    expire_unpaid_orders()
    db.rollback()


# ───────────────────────── gateway layer ─────────────────────────
def test_factory_rules(monkeypatch):
    from config import AppConfig
    from clients.payment_client import MockGateway as Mock, PaymentGatewayFactory, RazorpayGateway

    PaymentGatewayFactory.reset()
    cfg = AppConfig.get()
    assert isinstance(PaymentGatewayFactory.create(), Mock)
    assert set(PaymentGatewayFactory._registry) == {"razorpay", "mock"}  # Razorpay is the only real provider
    monkeypatch.setattr(cfg, "payment_provider", "stripe")
    with pytest.raises(RuntimeError, match="Unknown PAYMENT_PROVIDER"):
        PaymentGatewayFactory.create()
    monkeypatch.setattr(cfg, "payment_provider", "razorpay")
    with pytest.raises(RuntimeError, match="RAZORPAY_KEY_ID"):
        PaymentGatewayFactory.create()
    monkeypatch.setattr(cfg, "razorpay_key_id", "rzp_test_abc")
    monkeypatch.setattr(cfg, "razorpay_key_secret", "secret")
    assert isinstance(PaymentGatewayFactory.create(), RazorpayGateway)
    PaymentGatewayFactory.reset()
    monkeypatch.setattr(cfg, "payment_provider", "mock")
    monkeypatch.setattr(cfg, "app_env", "production")
    with pytest.raises(RuntimeError, match="not allowed in production"):
        PaymentGatewayFactory.create()
    PaymentGatewayFactory.reset()


def test_razorpay_adapter_requests_and_signatures():
    from utils.exceptions import AppException
    from clients.payment_client import RazorpayGateway

    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/orders") and request.method == "POST":
            return httpx.Response(200, json={"id": "order_ABC", "status": "created"})
        if request.url.path == "/v1/payments/pay_1":
            return httpx.Response(200, json={"id": "pay_1", "order_id": "order_ABC", "amount": 12300, "currency": "INR", "status": "captured", "method": "card", "card": {"last4": "1111"}})
        if request.url.path == "/v1/orders/order_ABC/payments":
            return httpx.Response(200, json={"items": [{"id": "pay_1", "order_id": "order_ABC", "amount": 12300, "currency": "INR", "status": "failed", "error_code": "BAD_REQUEST_ERROR"}]})
        return httpx.Response(500, json={"error": {"code": "SERVER_ERROR", "description": "boom"}})

    gw = RazorpayGateway("rzp_test_key", "key-secret", "hook-secret", "https://api.razorpay.com/v1", 5, httpx.MockTransport(handler))
    assert gw.create_order(amount_paise=12300, currency="INR", receipt="ZP-240001", notes={"orderNumber": "ZP-240001"}).id == "order_ABC"
    req = seen[0]
    assert str(req.url) == "https://api.razorpay.com/v1/orders"
    assert req.headers["authorization"] == "Basic " + base64.b64encode(b"rzp_test_key:key-secret").decode()
    assert json.loads(req.content) == {"amount": 12300, "currency": "INR", "receipt": "ZP-240001", "notes": {"orderNumber": "ZP-240001"}}
    p = gw.fetch_payment("pay_1")
    assert (p.id, p.order_id, p.amount_paise, p.status, p.method) == ("pay_1", "order_ABC", 12300, "captured", "card")
    assert gw.list_order_payments("order_ABC")[0].error_code == "BAD_REQUEST_ERROR"

    checkout = hmac.new(b"key-secret", b"order_ABC|pay_1", hashlib.sha256).hexdigest()
    assert gw.verify_checkout_signature("order_ABC", "pay_1", checkout) and not gw.verify_checkout_signature("order_ABC", "pay_2", checkout)
    body = b'{"event":"payment.captured"}'
    assert gw.verify_webhook_signature(body, hmac.new(b"hook-secret", body, hashlib.sha256).hexdigest())
    assert not gw.verify_webhook_signature(body, hmac.new(b"key-secret", body, hashlib.sha256).hexdigest()) and not gw.verify_webhook_signature(body, "")

    def down(request):
        raise httpx.ConnectError("no route")

    # transport failures are named after the provider: PAYMENT_PROVIDER_UNAVAILABLE (502) and PAYMENT_PROVIDER_TIMEOUT (504)
    with pytest.raises(AppException) as e:
        RazorpayGateway("k", "s", "w", "https://x.test/v1", 5, httpx.MockTransport(down)).create_order(amount_paise=100, currency="INR", receipt="r", notes={})
    assert e.value.status_code == 502 and e.value.code == "PAYMENT_PROVIDER_UNAVAILABLE"

    def slow(request):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(AppException) as e:
        RazorpayGateway("k", "s", "w", "https://x.test/v1", 5, httpx.MockTransport(slow)).fetch_payment("pay_1")
    assert e.value.status_code == 504 and e.value.code == "PAYMENT_PROVIDER_TIMEOUT"
    with pytest.raises(AppException) as e:
        RazorpayGateway("k", "s", "w", "https://x.test/v1", 5, httpx.MockTransport(handler)).fetch_payment("pay_missing")
    assert e.value.status_code == 502 and "boom" not in e.value.message


# ───────────────────────── sessions ─────────────────────────
def test_session_uses_the_server_total_and_is_reused(client, admin, db):
    _, h, order, s = fresh(client, admin, qty=2)
    assert s["amountPaise"] == order["totalPaise"] and s["provider"] == "mock" and s["keyId"] == "rzp_test_mock" and s["attempt"] == 1 and s["currency"] == "INR"
    assert s["providerOrderId"].startswith("order_mock_") and s["prefill"]["email"] and s["retryUntil"]
    assert open_session(client, h, order["orderNumber"])["paymentId"] == s["paymentId"]  # resumed, not duplicated
    assert db.execute(text("SELECT count(*) FROM payments WHERE order_id = :o"), {"o": order["id"]}).scalar_one() == 1
    d = detail(client, h, order["orderNumber"])["payment"]
    assert d["status"] == "created" and d["attempt"] == 1 and d["amountPaise"] == order["totalPaise"] and d["retryUntil"]
    got = client.get(f"{API}/payments/{s['paymentId']}", headers=h).json()["data"]
    assert got["status"] == "created" and got["orderPaymentStatus"] == "pending" and "reviewReason" not in got


def test_session_rules(client, admin, db):
    _, h, order, s = fresh(client, admin)
    number = order["orderNumber"]
    _, other, _ = customer(client)
    assert client.post(f"{API}/orders/{number}/payments", headers=other).status_code == 404
    assert client.get(f"{API}/payments/{s['paymentId']}", headers=other).status_code == 404
    assert client.post(f"{API}/orders/{number}/payments").status_code == 401
    MockGateway.fail_next_create = True
    _, h2, order2, _ = new_order(client, admin)
    r = client.post(f"{API}/orders/{order2['orderNumber']}/payments", headers=h2)
    assert r.status_code == 502 and r.json()["error"]["code"] == "PAYMENT_PROVIDER_UNAVAILABLE"
    assert db.execute(text("SELECT count(*) FROM payments WHERE order_id = :o"), {"o": order2["id"]}).scalar_one() == 0
    assert open_session(client, h2, order2["orderNumber"])["attempt"] == 1  # the failed call left nothing behind
    db.execute(text("UPDATE orders SET payment_deadline = now() - interval '1 minute' WHERE order_number = :n"), {"n": number})
    db.commit()
    r = client.post(f"{API}/orders/{number}/payments", headers=h)
    db.execute(text("UPDATE orders SET payment_deadline = now() + interval '20 minutes' WHERE order_number = :n"), {"n": number})
    db.commit()
    assert r.status_code == 422 and r.json()["error"]["code"] == "PAYMENT_WINDOW_CLOSED"


def test_paid_cancelled_and_replacement_orders_cannot_start_a_payment(client, admin):
    _, h, order, s = fresh(client, admin)
    assert capture(client, s).status_code == 200
    assert open_session(client, h, order["orderNumber"], 409)["error"]["code"] == "ORDER_NOT_PAYABLE"
    _, h2, order2, _ = new_order(client, admin)
    client.post(f"{API}/me/orders/{order2['orderNumber']}/cancel", json={"reason": "changed my mind"}, headers=h2)
    assert open_session(client, h2, order2["orderNumber"], 409)["error"]["code"] == "ORDER_NOT_PAYABLE"


# ───────────────────────── webhook (the authoritative path) ─────────────────────────
def test_webhook_marks_paid_once_commits_stock_and_emails_once(client, admin, db):
    email, h, order, s = fresh(client, admin)
    number = order["orderNumber"]
    pid = pay_id()
    r = webhook(client, "payment.captured", entity(s, pid, "captured"), event_id="evt-fixed-1")
    assert r.status_code == 200 and r.json()["data"] == {"status": "ok", "result": "paid"}
    again = webhook(client, "payment.captured", entity(s, pid, "captured"), event_id="evt-fixed-1")
    assert again.status_code == 200 and again.json()["data"] == {"status": "duplicate"}
    assert webhook(client, "order.paid", entity(s, pid, "captured")).json()["data"]["result"] == "already_paid"  # a different event for the same payment
    o = status_of(client, admin, number)
    assert (o["paymentStatus"], o["status"]) == ("paid", "placed") and o["allowedTransitions"] == ["processing", "cancelled"]
    assert o["payments"][0]["status"] == "paid" and o["payments"][0]["providerPaymentId"] == pid and o["payments"][0]["method"] == "upi"
    assert len(mails(email, "order_confirmed")) == 1
    assert db.execute(text("SELECT state FROM stock_reservations WHERE order_id = :o"), {"o": order["id"]}).scalar_one() == "committed"
    assert detail(client, h, number)["payment"]["status"] == "paid"
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM payment_events WHERE event_id = 'evt-fixed-1'")).scalar_one() == 1


def test_webhook_rejects_bad_signatures_and_stores_no_card_data(client, admin, db):
    _, _, order, s = fresh(client, admin)
    pid = pay_id()
    ent = entity(s, pid, "captured", card={"last4": "1111", "network": "Visa"}, vpa="someone@upi", email="payer@example.com", contact="+919999999999")
    assert webhook(client, "payment.captured", ent, sign=False).status_code == 401
    assert webhook(client, "payment.captured", ent, headers={}).status_code == 400  # signed, but no event id
    assert status_of(client, admin, order["orderNumber"])["paymentStatus"] == "pending"  # neither call had any effect
    assert webhook(client, "payment.captured", ent, event_id="evt-sanitise").status_code == 200
    db.rollback()
    stored = db.execute(text("SELECT payload::text FROM payment_events WHERE event_id = 'evt-sanitise'")).scalar_one()
    for secret in ("1111", "Visa", "someone@upi", "payer@example.com", "+919999999999"):
        assert secret not in stored
    assert "pay_t" in stored


def test_webhook_amount_mismatch_is_not_paid_and_alerts_support(client, admin, db):
    _, _, order, s = fresh(client, admin)
    from config import AppConfig

    r = capture(client, s, amount=s["amountPaise"] - 100)
    assert r.json()["data"]["result"] == "amount_mismatch"
    o = status_of(client, admin, order["orderNumber"])
    assert o["paymentStatus"] == "pending" and o["payments"][0]["reviewReason"] == "amount_mismatch" and o["payments"][0]["status"] == "created"
    alert = mails(AppConfig.get().support_email, "payment_alert")[-1]
    assert order["orderNumber"] in alert.subject and "differs" in alert.text
    q = client.get(f"{API}/admin/payments", params={"needsReview": "true", "q": order["orderNumber"]}, headers=admin).json()["data"]
    assert [p["reviewReason"] for p in q] == ["amount_mismatch"]


def test_failure_keeps_the_order_and_allows_a_retry_until_the_deadline(client, admin):
    email, h, order, s1 = fresh(client, admin)
    number = order["orderNumber"]
    r = webhook(client, "payment.failed", entity(s1, pay_id(), "failed", error_code="BAD_REQUEST_ERROR", error_description="Your bank declined the payment"))
    assert r.json()["data"]["result"] == "failed"
    d = detail(client, h, number)
    assert d["status"] == "placed" and d["paymentStatus"] == "pending" and d["payment"]["status"] == "failed" and d["payment"]["failureMessage"] == "Your bank declined the payment"
    assert len(mails(email, "payment_failed")) == 1 and "declined" in mails(email, "payment_failed")[0].text and "try again" in mails(email, "payment_failed")[0].text.lower()
    s2 = open_session(client, h, number)
    assert s2["attempt"] == 2 and s2["paymentId"] != s1["paymentId"] and s2["providerOrderId"] != s1["providerOrderId"]
    assert capture(client, s2).json()["data"]["result"] == "paid"
    assert [p["status"] for p in status_of(client, admin, number)["payments"]] == ["failed", "paid"]
    # the first attempt's checkout was still open and also took the money: flagged, never silently ignored
    assert capture(client, s1).json()["data"]["result"] == "duplicate_payment"
    assert status_of(client, admin, number)["payments"][0]["reviewReason"] == "duplicate_payment"
    assert webhook(client, "payment.failed", entity(s2, pay_id(), "failed")).json()["data"]["result"] == "ignored_after_paid"
    assert len(mails(email, "order_confirmed")) == 1


def test_a_failed_attempt_can_still_succeed_when_the_customer_retries_inside_checkout(client, admin):
    _, _, order, s = fresh(client, admin)
    webhook(client, "payment.failed", entity(s, pay_id(), "failed", error_code="X"))
    assert capture(client, s).json()["data"]["result"] == "paid"
    assert status_of(client, admin, order["orderNumber"])["paymentStatus"] == "paid"


def test_money_after_the_order_expired_is_flagged_for_a_person(client, admin, db):
    from config import AppConfig

    email, h, order, s = fresh(client, admin)
    number = order["orderNumber"]
    expire_now(db, number)
    o = status_of(client, admin, number)
    assert o["status"] == "cancelled" and o["payments"][0]["status"] == "expired"
    assert capture(client, s).json()["data"]["result"] == "late_capture"
    o = status_of(client, admin, number)
    assert o["status"] == "cancelled" and o["paymentStatus"] == "expired" and o["payments"][0]["status"] == "paid" and o["payments"][0]["reviewReason"] == "late_capture"
    assert "after the order was cancelled" in mails(AppConfig.get().support_email, "payment_alert")[-1].text
    assert len(mails(email, "order_confirmed")) == 0


def test_an_attempt_in_flight_delays_expiry_for_a_short_grace_period(client, admin, db):
    _, _, order, s = fresh(client, admin)
    number = order["orderNumber"]
    assert webhook(client, "payment.authorized", entity(s, pay_id(), "authorized")).json()["data"]["result"] == "pending"
    expire_now(db, number)
    assert status_of(client, admin, number)["status"] == "placed"  # the customer is mid-payment
    db.execute(text("UPDATE payments SET updated_at = now() - interval '10 minutes' WHERE order_id = :o"), {"o": order["id"]})
    db.commit()
    from modules.checkout.checkout_service import expire_unpaid_orders

    expire_unpaid_orders()
    assert status_of(client, admin, number)["status"] == "cancelled"


def test_unknown_and_refund_events_are_acknowledged_without_effect(client, admin):
    _, _, order, s = fresh(client, admin)
    stranger = {"id": pay_id(), "order_id": "order_unknown", "amount": 100, "currency": "INR", "status": "captured"}
    assert webhook(client, "payment.captured", stranger).json()["data"]["result"] == "unknown_payment"
    assert webhook(client, "refund.processed", entity(s, pay_id(), "processed")).json()["data"]["result"] == "refund_noted"
    assert webhook(client, "subscription.charged", entity(s, pay_id(), "captured")).json()["data"]["result"] == "ignored"
    assert status_of(client, admin, order["orderNumber"])["paymentStatus"] == "pending"


def test_order_paid_event_with_order_entity_marks_paid(client, admin):
    _, _, order, s = fresh(client, admin)
    r = webhook(client, "order.paid", entity(s, pay_id(), "captured"), payload_extra={"order": {"entity": {"id": s["providerOrderId"], "status": "paid"}}})
    assert r.json()["data"]["result"] == "paid" and status_of(client, admin, order["orderNumber"])["paymentStatus"] == "paid"


# ───────────────────────── customer verify ─────────────────────────
def verify(client, h, s, provider_payment_id, signature=None, order_id=None):
    return client.post(
        f"{API}/payments/{s['paymentId']}/verify", headers=h,
        json={"razorpayPaymentId": provider_payment_id, "razorpayOrderId": order_id or s["providerOrderId"],
              "razorpaySignature": signature or MockGateway.checkout_signature(s["providerOrderId"], provider_payment_id)},
    )


def test_verify_trusts_the_provider_not_the_browser(client, admin):
    _, h, order, s = fresh(client, admin)
    number = order["orderNumber"]
    pid = pay_id()
    assert verify(client, h, s, pid, signature="0" * 64).json()["error"]["code"] == "PAYMENT_SIGNATURE_INVALID"
    assert verify(client, h, s, pid, order_id="order_other_1").json()["error"]["code"] == "PAYMENT_MISMATCH"
    assert verify(client, h, s, pid).status_code == 502  # the provider has never heard of this payment
    MockGateway.simulate(s["providerOrderId"], "failed", payment_id=pid, amount_paise=s["amountPaise"], error_code="GATEWAY_ERROR")
    r = verify(client, h, s, pid)  # a correctly signed "success" callback, but the provider says failed
    assert r.status_code == 200 and r.json()["data"]["outcome"] == "failed" and r.json()["data"]["orderPaymentStatus"] == "pending"
    MockGateway.simulate(s["providerOrderId"], "authorized", payment_id=pid, amount_paise=s["amountPaise"])
    assert verify(client, h, s, pid).json()["data"]["outcome"] == "pending"
    MockGateway.simulate(s["providerOrderId"], "captured", payment_id=pid, amount_paise=s["amountPaise"])
    r = verify(client, h, s, pid)
    assert r.json()["data"]["outcome"] == "paid" and r.json()["data"]["orderPaymentStatus"] == "paid" and r.json()["data"]["status"] == "paid"
    assert verify(client, h, s, pid).json()["data"]["outcome"] == "already_paid"  # idempotent
    _, other, _ = customer(client)
    assert verify(client, other, s, pid).status_code == 404
    assert status_of(client, admin, number)["paymentStatus"] == "paid"


def test_verify_rejects_a_payment_that_belongs_to_another_order(client, admin):
    _, h, _, s1 = fresh(client, admin)
    _, _, _, s2 = fresh(client, admin)
    pid = pay_id()
    MockGateway.simulate(s2["providerOrderId"], "captured", payment_id=pid, amount_paise=s2["amountPaise"])
    r = client.post(f"{API}/payments/{s1['paymentId']}/verify", headers=h, json={
        "razorpayPaymentId": pid, "razorpayOrderId": s1["providerOrderId"], "razorpaySignature": MockGateway.checkout_signature(s1["providerOrderId"], pid)})
    assert r.status_code == 400 and r.json()["error"]["code"] == "PAYMENT_MISMATCH"


# ───────────────────────── cancel, reconcile, admin ─────────────────────────
def test_customer_can_give_up_but_not_while_a_payment_is_in_flight(client, admin, db):
    _, h, order, s = fresh(client, admin, qty=2)
    number = order["orderNumber"]
    webhook(client, "payment.authorized", entity(s, pay_id(), "authorized"))
    r = client.post(f"{API}/orders/{number}/payments/cancel", headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "PAYMENT_IN_PROGRESS"
    db.execute(text("UPDATE payments SET status = 'failed' WHERE order_id = :o"), {"o": order["id"]})
    db.commit()
    r = client.post(f"{API}/orders/{number}/payments/cancel", headers=h)
    assert r.status_code == 200 and r.json()["data"]["status"] == "cancelled" and r.json()["data"]["paymentStatus"] == "expired"
    assert client.post(f"{API}/orders/{number}/payments", headers=h).status_code == 409


def test_reconcile_catches_a_missed_webhook(client, admin, db):
    from clients.db_client import UnitOfWork
    from modules.payment.payment_service import PaymentService

    email, _, order, s = fresh(client, admin)
    MockGateway.simulate(s["providerOrderId"], "failed", amount_paise=s["amountPaise"], error_code="E1")
    MockGateway.simulate(s["providerOrderId"], "captured", amount_paise=s["amountPaise"])
    with UnitOfWork() as uow:
        assert PaymentService(uow).reconcile_open() == 0  # too recent: webhooks normally arrive within seconds
    db.execute(text("UPDATE payments SET created_at = now() - interval '10 minutes' WHERE order_id = :o"), {"o": order["id"]})
    db.commit()
    with UnitOfWork() as uow:
        assert PaymentService(uow).reconcile_open() == 1
    assert status_of(client, admin, order["orderNumber"])["paymentStatus"] == "paid" and len(mails(email, "order_confirmed")) == 1
    with UnitOfWork() as uow:
        assert PaymentService(uow).reconcile_open() == 0


def test_admin_can_reconcile_one_attempt_and_see_failures(client, admin):
    _, h, order, s = fresh(client, admin)
    number = order["orderNumber"]
    ep = f"{API}/admin/orders/{number}/payments/{s['paymentId']}/reconcile"
    r = client.post(ep, headers=admin)
    assert r.status_code == 200 and r.json()["data"]["outcome"] == "no_payment_yet"
    MockGateway.simulate(s["providerOrderId"], "failed", amount_paise=s["amountPaise"], error_code="E2")
    assert client.post(ep, headers=admin).json()["data"]["outcome"] == "failed"
    failed = client.get(f"{API}/admin/payments", params={"status": "failed", "q": number}, headers=admin).json()["data"]
    assert [(p["orderNumber"], p["failureCode"], p["customer"]["email"] is not None) for p in failed] == [(number, "E2", True)]
    assert client.get(f"{API}/admin/orders/{number}/payments", headers=admin).json()["data"][0]["attempt"] == 1
    MockGateway.simulate(s["providerOrderId"], "captured", amount_paise=s["amountPaise"])
    assert client.post(ep, headers=admin).json()["data"]["outcome"] == "paid"
    assert client.post(f"{API}/admin/orders/ZP-0/payments/{s['paymentId']}/reconcile", headers=admin).status_code == 404
    assert client.post(f"{API}/admin/orders/{number}/payments/pay_nope/reconcile", headers=admin).status_code == 404


def test_payment_permissions_and_audit(client, admin, db):
    _, h, order, s = fresh(client, admin)
    number = order["orderNumber"]
    assert client.get(f"{API}/admin/payments", headers=h).status_code == 403
    for who in ("inventory@aeroparthub.co", "support@aeroparthub.co"):
        _, staff = staff_login(client, who)
        assert client.get(f"{API}/admin/payments", headers=staff).status_code == 403
        assert client.post(f"{API}/admin/orders/{number}/payments/{s['paymentId']}/reconcile", headers=staff).status_code == 403
    _, manager = staff_login(client, "orders@aeroparthub.co")
    assert client.get(f"{API}/admin/payments", headers=manager).status_code == 200
    assert client.post(f"{API}/admin/orders/{number}/payments/{s['paymentId']}/reconcile", headers=manager).status_code == 200
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'payment.reconciled' AND entity_ref = :n"), {"n": number}).scalar_one() == 1


def test_storefront_config_lists_every_payment_method(client):
    assert set(client.get(f"{API}/storefront/config").json()["data"]["paymentMethods"]) == {"upi", "card", "netbanking", "wallet"}
