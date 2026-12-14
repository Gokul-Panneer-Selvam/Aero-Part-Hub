"""Shared builders for the commerce tests (M04+)."""
from __future__ import annotations

from uuid import uuid4

API = "/api/v1"
ADDRESS = {"recipient": "Arjun Mehta", "phone": "9876543210", "line1": "34/2, Indiranagar 2nd Stage", "city": "Bengaluru", "state": "Karnataka", "postalCode": "560038"}
MAHARASHTRA = {**ADDRESS, "line1": "12 Marine Drive", "city": "Mumbai", "state": "Maharashtra", "postalCode": "400020"}


def uid(prefix="t"):
    return f"{prefix}-{uuid4().hex[:8]}"


def new_brand(client, H, name=None):
    r = client.post(f"{API}/admin/brands", json={"name": name or uid("Brand")}, headers=H)
    assert r.status_code == 201, r.text
    return r.json()["data"]


def batteries_id(client, H):
    return next(c for c in client.get(f"{API}/admin/categories", headers=H).json()["data"] if c["name"] == "Batteries")["id"]


def make_product(client, H, *, stock=20, price=200000, mrp=None, weight=300, gst=18, brand_id=None, start=True, pre_order=False, expected=None, **over):
    """A fully specified, on-sale Batteries product (200000 paise = ₹2,000 incl. 18% GST by default)."""
    sku = over.pop("sku", uid("SKU").upper())
    body = dict(
        name=f"Cart Test {sku}", sku=sku, brandId=brand_id or new_brand(client, H)["id"], categoryId=batteries_id(client, H), sellingPaise=price, mrpPaise=mrp or price, costPaise=int(price * 0.5),
        gstRatePercent=gst, hsn="8507", description="Test product", specs={"capacity": "3000mAh", "voltage": "11.1V · 3S", "connector": "XT90"},
        openingStock=stock, stockThreshold=2, weightGrams=weight, preOrder=pre_order, images=[{"url": "static/images/aeroparthub-battery-4s.webp"}],
    )
    if expected:
        body["preOrderExpectedOn"] = expected
    body.update(over)
    r = client.post(f"{API}/admin/products", json=body, headers=H)
    assert r.status_code == 201, r.text
    p = r.json()["data"]
    if start:
        r = client.post(f"{API}/admin/products/{p['id']}/start-sale", headers=H)
        assert r.status_code == 200, r.text
        p = r.json()["data"]
    return p


def seeded_id(client, sku):
    for p in client.get(f"{API}/products", params={"q": sku, "limit": 100}).json()["data"]:
        if p["sku"] == sku:
            return p["id"]
    raise AssertionError(f"seed product {sku} not found")


def add_address(client, h, address=None, **over):
    r = client.post(f"{API}/me/addresses", json={**(address or ADDRESS), **over}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()["data"]


def add_to_cart(client, h, product_id, qty=1, extra_headers=None):
    r = client.post(f"{API}/cart/items", json={"productId": product_id, "quantity": qty}, headers={**h, **(extra_headers or {})})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def preview(client, h, address_id, **body):
    return client.post(f"{API}/checkout/preview", json={"shippingAddressId": address_id, **body}, headers=h)


def place(client, h, address_id, pv, key=None, **body):
    return client.post(
        f"{API}/orders", json={"shippingAddressId": address_id, "previewToken": pv["previewToken"], **body}, headers={**h, "Idempotency-Key": key or uid("idem") + "-key"},
    )


def stock_of(db, product_id):
    from sqlalchemy import text

    db.expire_all()
    r = db.execute(text("SELECT on_hand, reserved FROM inventory_levels WHERE product_id = :p"), {"p": product_id}).one()
    return r.on_hand, r.reserved


def download(client, response):
    """File endpoints answer with a signed link; this opens it and returns the file's response."""
    if response.status_code >= 400 or not response.headers.get("content-type", "").startswith("application/json"):
        return response
    body = response.json()
    link = body.get("data") if isinstance(body, dict) else None
    if not (isinstance(link, dict) and {"url", "filename", "contentType", "sizeBytes", "expiresAt"} <= link.keys()):
        return response  # this endpoint answered inline
    return client.get(link["url"])
