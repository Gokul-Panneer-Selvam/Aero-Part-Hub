"""End-to-end smoke test against a RUNNING server (default http://localhost:8000): guest cart -> sign up -> merge -> preview -> order.

    python scripts/smoke_checkout.py [base_url]

Needs EMAIL_PROVIDER=console. The sign-up code is read from the server log when SERVER_LOG points at it; otherwise you are asked
to paste it (or pass it in the OTP environment variable).
"""
from __future__ import annotations

import os
import sys
import uuid

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/") + "/api/v1"
M = {"X-Client": "mobile"}


def show(title: str, r: httpx.Response) -> dict:
    ok = r.status_code < 400
    print(f"{'OK ' if ok else 'ERR'} {r.status_code} {title}")
    if not ok:
        print("   ", r.text[:300])
    return r.json() if r.content else {}


def code_from_log() -> str | None:
    import re
    import time

    path = os.environ.get("SERVER_LOG")
    if not path:
        return None
    time.sleep(1.5)  # the email is sent right after the response
    found = re.findall(r"verification code: (\d{6})", open(path, encoding="utf-8", errors="ignore").read())
    return found[-1] if found else None


def main() -> None:
    c = httpx.Client(timeout=20)
    products = c.get(f"{BASE}/products", params={"q": "PP-6S-01", "limit": 1}).json()["data"]
    pid = products[0]["id"]
    print("product:", products[0]["name"], products[0]["price"]["sellingPaise"], "paise")
    guest = show("guest add to cart", c.post(f"{BASE}/cart/items", json={"productId": pid, "quantity": 2}, headers=M))
    token = guest["cartToken"]
    show("serviceability 560038", c.post(f"{BASE}/checkout/serviceability", json={"postalCode": "560038"}))

    email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
    ch = show("start sign-up", c.post(f"{BASE}/auth/register", json={"email": email}))["challenge"]
    code = os.environ.get("OTP") or code_from_log() or input(f"Code emailed to {email} (see the server log): ").strip()
    reg = show("verify code", c.post(f"{BASE}/auth/otp/verify", json={"challengeId": ch["challengeId"], "code": code}))
    sess = show("complete profile", c.post(f"{BASE}/auth/register/complete", json={"registrationToken": reg["registrationToken"], "fullName": "Smoke Tester", "password": "Str0ng!Pass"}, headers=M))
    h = {"Authorization": f"Bearer {sess['token']}"}
    cart = show("merge guest cart", c.post(f"{BASE}/cart/merge", headers={**h, "X-Cart-Token": token}))
    print("   cart total:", cart["totals"])
    addr = show("save address", c.post(f"{BASE}/me/addresses", json={"recipient": "Smoke Tester", "phone": "9876543210", "line1": "1 Test Street", "city": "Bengaluru", "state": "Karnataka", "postalCode": "560038"}, headers=h))
    show("apply BUILD10", c.post(f"{BASE}/cart/coupon", json={"code": "BUILD10"}, headers=h))
    pv = show("checkout preview", c.post(f"{BASE}/checkout/preview", json={"shippingAddressId": addr["id"]}, headers=h))
    print("   subtotal", pv["subtotalPaise"], "discount", pv["discountPaise"], "shipping", pv["shippingPaise"], "tax", pv["taxPaise"], "TOTAL", pv["totalPaise"], pv["gstBreakup"])
    order = show("place order", c.post(f"{BASE}/orders", json={"shippingAddressId": addr["id"], "previewToken": pv["previewToken"]}, headers={**h, "Idempotency-Key": uuid.uuid4().hex}))
    o = order["order"]
    print("   order", o["orderNumber"], o["status"], o["paymentStatus"], "total", o["totalPaise"], "pay before", o["paymentDeadline"])


if __name__ == "__main__":
    main()
