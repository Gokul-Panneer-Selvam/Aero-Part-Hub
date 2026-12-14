"""Admin side of M01/M02: categories, spec templates, brands, products, deals, storefront content, audit."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

API = "/api/v1"
NOW = datetime.now(timezone.utc)


def iso(dt):
    return dt.isoformat()


def apply_draft(client, H, type_, version):
    """Publishing needs an emailed OTP: request one, read it from the (in-memory) mailbox, apply."""
    from conftest import last_otp

    r = client.post(f"{API}/admin/storefront/drafts/{type_}/apply/request", headers=H)
    if r.status_code != 202:
        return r
    code = last_otp("owner@aeroparthub.co")
    return client.post(f"{API}/admin/storefront/drafts/{type_}/apply", json={"expectedDraftVersion": version, "challengeId": r.json()["data"]["challenge"]["challengeId"], "code": code}, headers=H)


@pytest.fixture()
def H(admin):
    return admin


def etag(resp):
    return resp.headers["ETag"]


def top_category(client, H, name):
    tree = client.get(f"{API}/admin/categories", headers=H).json()["data"]
    return next(c for c in tree if c["name"] == name)


def new_brand(client, H, name):
    r = client.post(f"{API}/admin/brands", json={"name": name}, headers=H)
    assert r.status_code == 201, r.text
    return r.json()["data"]


def ready_product(client, H, sku, brand_id, cat_id=None, **over):
    """A fully specified product, on sale, with stock."""
    cat_id = cat_id or top_category(client, H, "Batteries")["id"]
    body = dict(
        name=f"Test Pack {sku}", sku=sku, brandId=brand_id, categoryId=cat_id, sellingPaise=200000, mrpPaise=250000, costPaise=60000,
        gstRatePercent=18, hsn="8507", description="Test product", specs={"capacity": "3000mAh", "voltage": "11.1V · 3S", "connector": "XT90"},
        openingStock=12, stockThreshold=5, images=[{"url": "static/images/aeroparthub-battery-4s.webp", "alt": "pack"}],
    )
    start = over.pop("_start", True)
    body.update(over)
    r = client.post(f"{API}/admin/products", json=body, headers=H)
    assert r.status_code == 201, r.text
    p = r.json()["data"]
    if start:
        r2 = client.post(f"{API}/admin/products/{p['id']}/start-sale", headers=H)
        assert r2.status_code == 200, r2.text
        p = r2.json()["data"]
    return p


# ───────────────────────── auth / permissions ─────────────────────────
def test_admin_requires_staff_auth(client):
    for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer "}):
        r = client.get(f"{API}/admin/products", headers=headers)
        # no usable credential -> UNAUTHORIZED; a bearer value that is not a valid access token -> TOKEN_INVALID
        assert r.status_code == 401 and r.json()["error"]["code"] == ("TOKEN_INVALID" if headers.get("Authorization") == "Bearer wrong" else "UNAUTHORIZED")


def test_permission_denied_for_role_without_permission(app, client):
    from utils.permission_util import permissions_for
    from utils.security_util import StaffContext, get_staff

    support = StaffContext("stf_x", "Support", "s@aeroparthub.co", ["support"], permissions_for(["support"]))
    inventory = StaffContext("stf_y", "Inv", "i@aeroparthub.co", ["inventory_manager"], permissions_for(["inventory_manager"]))
    try:
        app.dependency_overrides[get_staff] = lambda: support
        r = client.get(f"{API}/admin/products")
        assert r.status_code == 403 and r.json()["error"]["details"][0]["message"] == "catalog.read"
        app.dependency_overrides[get_staff] = lambda: inventory
        assert client.get(f"{API}/admin/products").status_code == 200  # catalog.read
        r = client.post(f"{API}/admin/brands", json={"name": "Nope"})
        assert r.status_code == 403  # brand.write is Owner/Admin only
        assert client.put(f"{API}/admin/storefront/popular-products", json={"orderedProductIds": []}).status_code == 200  # storefront.draft.write
        assert client.post(f"{API}/admin/deals", json={}).status_code == 403  # marketing.write
    finally:
        app.dependency_overrides.pop(get_staff, None)


# ───────────────────────── categories ─────────────────────────
def test_category_lifecycle(client, H):
    r = client.post(f"{API}/admin/categories", json={"name": "Test Cat A"}, headers=H)
    assert r.status_code == 201 and etag(r) == '"1"'
    a = r.json()["data"]
    assert a["slug"] == "test-cat-a" and a["enabled"] is True
    assert client.post(f"{API}/admin/categories", json={"name": "test cat a"}, headers=H).json()["error"]["code"] == "CATEGORY_EXISTS"  # case-insensitive
    child = client.post(f"{API}/admin/categories", json={"name": "Child", "parentId": a["id"], "description": "Sub-category blurb"}, headers=H).json()["data"]
    assert child["parentId"] == a["id"] and child["description"] == "Sub-category blurb" and a["description"] == ""
    tree = {n["id"]: n for n in client.get(f"{API}/admin/categories", headers=H).json()["data"]}
    assert tree[a["id"]]["children"][0]["description"] == "Sub-category blurb"
    edited = client.patch(f"{API}/admin/categories/{child['id']}", json={"description": "New text"}, headers={**H, "If-Match": '"1"'})
    assert edited.status_code == 200 and edited.json()["data"]["description"] == "New text"
    assert client.patch(f"{API}/admin/categories/{child['id']}", json={"description": "x" * 501}, headers={**H, "If-Match": '"2"'}).status_code == 422

    # optimistic concurrency
    assert client.patch(f"{API}/admin/categories/{a['id']}", json={"name": "Test Cat A2"}, headers=H).status_code == 428
    assert client.patch(f"{API}/admin/categories/{a['id']}", json={"name": "X"}, headers={**H, "If-Match": '"9"'}).status_code == 412
    r = client.patch(f"{API}/admin/categories/{a['id']}", json={"name": "Test Cat A2"}, headers={**H, "If-Match": '"1"'})
    assert r.status_code == 200 and r.json()["data"]["name"] == "Test Cat A2" and r.json()["data"]["slug"] == "test-cat-a" and etag(r) == '"2"'  # slug stays stable

    # cannot move under own descendant
    r = client.patch(f"{API}/admin/categories/{a['id']}", json={"parentId": child["id"]}, headers={**H, "If-Match": '"2"'})
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_MOVE"

    # FR-009: appears in storefront navigation without a deploy
    assert any(c["slug"] == "test-cat-a" for c in client.get(f"{API}/categories").json()["data"])
    nav = client.get(f"{API}/storefront/navigation").json()["data"]
    assert any(n["slug"] == "test-cat-a" for n in nav)

    # not empty -> cannot delete
    assert client.delete(f"{API}/admin/categories/{a['id']}", headers=H).json()["error"]["code"] == "CATEGORY_NOT_EMPTY"
    assert client.delete(f"{API}/admin/categories/{child['id']}", headers=H).status_code == 204
    assert client.delete(f"{API}/admin/categories/{a['id']}", headers=H).status_code == 204
    assert not any(c["slug"] == "test-cat-a" for c in client.get(f"{API}/categories").json()["data"])
    assert client.delete(f"{API}/admin/categories/{a['id']}", headers=H).status_code == 404


def test_category_reorder_and_move(client, H):
    a = client.post(f"{API}/admin/categories", json={"name": "Reorder A"}, headers=H).json()["data"]
    b = client.post(f"{API}/admin/categories", json={"name": "Reorder B"}, headers=H).json()["data"]
    top = [c["id"] for c in client.get(f"{API}/admin/categories", headers=H).json()["data"]]
    swapped = [i for i in top if i not in (a["id"], b["id"])] + [b["id"], a["id"]]
    assert client.put(f"{API}/admin/categories/order", json={"parentId": None, "orderedIds": swapped}, headers=H).status_code == 204
    names = [c["name"] for c in client.get(f"{API}/categories").json()["data"]]
    assert names.index("Reorder B") < names.index("Reorder A")
    assert client.put(f"{API}/admin/categories/order", json={"parentId": None, "orderedIds": [a["id"]]}, headers=H).json()["error"]["code"] == "INVALID_ORDER"
    # move A under B: path/visibility recomputed
    cur = client.get(f"{API}/admin/categories", headers=H).json()["data"]
    ver = next(c for c in cur if c["id"] == a["id"])["version"]
    r = client.patch(f"{API}/admin/categories/{a['id']}", json={"parentId": b["id"]}, headers={**H, "If-Match": f'"{ver}"'})
    assert r.status_code == 200 and r.json()["data"]["parentId"] == b["id"]


def test_disabling_category_hides_its_products_and_descendants(client, H):
    brand = new_brand(client, H, "HideBrand")
    parent = client.post(f"{API}/admin/categories", json={"name": "Hide Parent"}, headers=H).json()["data"]
    kid = client.post(f"{API}/admin/categories", json={"name": "Hide Kid", "parentId": parent["id"]}, headers=H).json()["data"]
    p = ready_product(client, H, "HIDE-1", brand["id"], cat_id=kid["id"], specs={}, hsn="1234")
    assert client.get(f"{API}/products/{p['slug']}").status_code == 200
    r = client.patch(f"{API}/admin/categories/{parent['id']}", json={"enabled": False}, headers={**H, "If-Match": '"1"'})
    assert r.status_code == 200 and r.json()["data"]["enabled"] is False
    assert client.get(f"{API}/products/{p['slug']}").status_code == 404  # descendant hidden through disabled ancestor
    assert not any(x["id"] == p["id"] for x in client.get(f"{API}/products", params={"limit": 100}).json()["data"])
    assert not any(c["name"] == "Hide Parent" for c in client.get(f"{API}/categories").json()["data"])
    client.patch(f"{API}/admin/categories/{parent['id']}", json={"enabled": True}, headers={**H, "If-Match": '"2"'})
    assert client.get(f"{API}/products/{p['slug']}").status_code == 200


def test_category_spec_fields_template(client, H):
    cat = client.post(f"{API}/admin/categories", json={"name": "Spec Cat"}, headers=H).json()["data"]
    fields = [
        {"key": "power", "label": "Power", "type": "numeric", "unit": "W", "filterable": True, "required": True},
        {"key": "mode", "label": "Mode", "type": "enum", "filterable": True},
        {"key": "notes", "label": "Notes", "type": "text"},
    ]
    r = client.put(f"{API}/admin/categories/{cat['id']}/spec-fields", json=fields, headers={**H, "If-Match": '"1"'})
    assert r.status_code == 200 and [f["key"] for f in r.json()["data"]["specFields"]] == ["power", "mode", "notes"]
    assert client.put(f"{API}/admin/categories/{cat['id']}/spec-fields", json=fields, headers={**H, "If-Match": '"1"'}).status_code == 412
    bad = [{"key": "x", "label": "X", "type": "text", "filterable": True}]
    assert client.put(f"{API}/admin/categories/{cat['id']}/spec-fields", json=bad, headers={**H, "If-Match": '"2"'}).status_code == 422
    dup = [fields[0], fields[0]]
    assert client.put(f"{API}/admin/categories/{cat['id']}/spec-fields", json=dup, headers={**H, "If-Match": '"2"'}).json()["error"]["code"] == "DUPLICATE_SPEC_KEY"
    # FR-015: the template drives product specs
    brand = new_brand(client, H, "SpecBrand")
    body = dict(name="Spec Thing", sku="SPEC-1", brandId=brand["id"], categoryId=cat["id"], sellingPaise=1000, specs={"power": "250W", "mode": "Eco", "notes": "ok"})
    p = client.post(f"{API}/admin/products", json=body, headers=H)
    assert p.status_code == 201 and [s["label"] for s in p.json()["data"]["specs"]] == ["Power", "Mode", "Notes"] and p.json()["data"]["specs"][0]["numeric"] == 250
    assert client.post(f"{API}/admin/products", json={**body, "sku": "SPEC-2", "specs": {"power": "lots"}}, headers=H).json()["error"]["code"] == "INVALID_SPEC_VALUE"
    assert client.post(f"{API}/admin/products", json={**body, "sku": "SPEC-3", "specs": {"colour": "red"}}, headers=H).json()["error"]["code"] == "UNKNOWN_SPEC"
    # required spec missing blocks start-sale
    p2 = client.post(f"{API}/admin/products", json={**body, "sku": "SPEC-4", "specs": {}, "images": [{"url": "static/images/aeroparthub-rover-kit.webp"}], "hsn": "1", "gstRatePercent": 18, "description": "d"}, headers=H).json()["data"]
    r = client.post(f"{API}/admin/products/{p2['id']}/start-sale", headers=H)
    assert r.status_code == 422 and [d["field"] for d in r.json()["error"]["details"]] == ["specs.power"]


# ───────────────────────── brands ─────────────────────────
def test_brand_lifecycle(client, H):
    b = new_brand(client, H, "BrandLife")
    assert b["slug"] == "brandlife" and client.post(f"{API}/admin/brands", json={"name": "BRANDLIFE"}, headers=H).json()["error"]["code"] == "BRAND_EXISTS"
    assert any(x["name"] == "BrandLife" for x in client.get(f"{API}/brands").json()["data"])
    r = client.patch(f"{API}/admin/brands/{b['id']}", json={"enabled": False}, headers={**H, "If-Match": '"1"'})
    assert r.status_code == 200 and r.json()["data"]["enabled"] is False
    assert not any(x["name"] == "BrandLife" for x in client.get(f"{API}/brands").json()["data"])  # disabled brands are hidden
    assert any(x["name"] == "BrandLife" for x in client.get(f"{API}/admin/brands", headers=H).json()["data"])
    assert client.patch(f"{API}/admin/brands/{b['id']}", json={"name": "Z"}, headers=H).status_code == 428
    assert client.delete(f"{API}/admin/brands/{b['id']}", headers=H).status_code == 204
    # in use -> cannot delete
    used = new_brand(client, H, "BrandUsed")
    ready_product(client, H, "BU-1", used["id"])
    assert client.delete(f"{API}/admin/brands/{used['id']}", headers=H).json()["error"]["code"] == "BRAND_IN_USE"


def test_disabled_brand_hides_products(client, H):
    brand = new_brand(client, H, "BrandHide")
    p = ready_product(client, H, "BH-1", brand["id"])
    assert client.get(f"{API}/products/{p['slug']}").status_code == 200
    client.patch(f"{API}/admin/brands/{brand['id']}", json={"enabled": False}, headers={**H, "If-Match": '"1"'})
    assert client.get(f"{API}/products/{p['slug']}").status_code == 404


# ───────────────────────── products ─────────────────────────
def test_product_lifecycle_draft_to_sale_to_stopped(client, H, db):
    brand = new_brand(client, H, "LifeBrand")
    cat = top_category(client, H, "Batteries")
    body = dict(name="Lifecycle Pack 3S 3000mAh", sku="LIFE-1", brandId=brand["id"], categoryId=cat["id"], sellingPaise=150000, specs={"capacity": "3000mAh", "voltage": "11.1V · 3S"}, openingStock=12, stockThreshold=5)
    r = client.post(f"{API}/admin/products", json=body, headers=H)
    assert r.status_code == 201 and etag(r) == '"1"'
    p = r.json()["data"]
    assert p["publication"] == "draft" and p["price"]["sellingPaise"] == 150000 and p["price"]["mrpPaise"] is None  # MRP defaults to the selling price
    assert p["inventory"] == {"onHand": 12, "reserved": 0, "available": 12, "threshold": 5}
    assert p["readiness"]["canStartSale"] is False and {"images", "hsn", "gstRatePercent", "description"} <= set(p["readiness"]["missing"])
    # stock is created only through the ledger
    assert db.execute(text("SELECT count(*), sum(delta) FROM stock_ledger WHERE product_id = :p AND type = 'receipt'"), {"p": p["id"]}).one() == (1, 12)
    # drafts are invisible to the storefront
    assert client.get(f"{API}/products/{p['slug']}").status_code == 404
    assert not any(x["sku"] == "LIFE-1" for x in client.get(f"{API}/products", params={"q": "LIFE-1"}).json()["data"])
    # but visible to admin
    assert client.get(f"{API}/admin/products", params={"publication": "draft", "q": "life-1"}, headers=H).json()["data"][0]["sku"] == "LIFE-1"

    # not ready -> 422 listing what is missing
    r = client.post(f"{API}/admin/products/{p['id']}/start-sale", headers=H)
    assert r.status_code == 422 and r.json()["error"]["code"] == "NOT_READY"
    assert "images" in [d["field"] for d in r.json()["error"]["details"]]

    # make it ready
    assert client.post(f"{API}/admin/products/{p['id']}/images", json={"url": "static/images/aeroparthub-battery-4s.webp", "alt": "front"}, headers=H).status_code == 201
    r = client.patch(f"{API}/admin/products/{p['id']}", json={"hsn": "8507", "gstRatePercent": 18, "description": "A 3S pack"}, headers={**H, "If-Match": '"1"'})
    assert r.status_code == 200 and etag(r) == '"2"' and r.json()["data"]["readiness"]["canStartSale"] is True
    r = client.post(f"{API}/admin/products/{p['id']}/start-sale", headers=H)
    assert r.status_code == 200 and r.json()["data"]["publication"] == "on_sale"
    assert client.post(f"{API}/admin/products/{p['id']}/start-sale", headers=H).json()["error"]["code"] == "ALREADY_ON_SALE"

    # now public: detail, listing, spec search (FR-001) and category filter
    slug = r.json()["data"]["slug"]
    d = client.get(f"{API}/products/{slug}").json()["data"]
    assert d["availability"]["state"] == "in_stock" and d["availability"]["available"] == 12
    assert any(x["sku"] == "LIFE-1" for x in client.get(f"{API}/products", params={"q": "3000mah lifebrand"}).json()["data"])
    assert any(x["sku"] == "LIFE-1" for x in client.get(f"{API}/products", params={"brand": "lifebrand"}).json()["data"])

    # stop sale hides it everywhere public, keeps it for admin
    assert client.post(f"{API}/admin/products/{p['id']}/stop-sale", headers=H).json()["data"]["publication"] == "stopped"
    assert client.get(f"{API}/products/{slug}").status_code == 404
    assert client.post(f"{API}/admin/products/{p['id']}/stop-sale", headers=H).json()["error"]["code"] == "NOT_ON_SALE"
    assert client.delete(f"{API}/admin/products/{p['id']}", headers=H).json()["error"]["code"] == "PRODUCT_IN_USE"
    assert client.post(f"{API}/admin/products/{p['id']}/start-sale", headers=H).status_code == 200  # resume


def test_product_update_rules(client, H):
    brand = new_brand(client, H, "UpdBrand")
    p = ready_product(client, H, "UPD-1", brand["id"])
    pid, v = p["id"], p["version"]
    h = lambda ver: {**H, "If-Match": f'"{ver}"'}

    # stock can never be set on a product (ledger only); unknown fields are rejected
    r = client.patch(f"{API}/admin/products/{pid}", json={"stock": 99}, headers=h(v))
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_FAILED"
    assert client.post(f"{API}/admin/products", json={"name": "x" * 3, "sku": "ZZ-9", "brandId": brand["id"], "categoryId": p["category"]["id"], "sellingPaise": 1, "stock": 5}, headers=H).status_code == 422

    # price invariants: raising selling price lifts MRP; MRP below selling is rejected
    r = client.patch(f"{API}/admin/products/{pid}", json={"sellingPaise": 300000}, headers=h(v))
    assert r.status_code == 200 and r.json()["data"]["price"]["sellingPaise"] == 300000 and r.json()["data"]["price"]["mrpPaise"] is None  # mrp == selling => no strike-through
    v = r.json()["data"]["version"]
    r = client.patch(f"{API}/admin/products/{pid}", json={"mrpPaise": 100}, headers=h(v))
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_PRICE"

    # missing / stale If-Match
    assert client.patch(f"{API}/admin/products/{pid}", json={"name": "New Name Pack"}, headers=H).status_code == 428
    assert client.patch(f"{API}/admin/products/{pid}", json={"name": "New Name Pack"}, headers=h(v - 1)).status_code == 412

    # rename keeps the old URL alive with a 308 redirect (SEO) and updates search text
    old_slug = p["slug"]
    r = client.patch(f"{API}/admin/products/{pid}", json={"name": "Renamed Hyper Pack"}, headers=h(v))
    assert r.status_code == 200 and r.json()["data"]["slug"] == "renamed-hyper-pack"
    red = client.get(f"{API}/products/{old_slug}", follow_redirects=False)
    assert red.status_code == 308 and red.headers["location"].endswith("/products/renamed-hyper-pack")
    assert client.get(f"{API}/products/{old_slug}").json()["data"]["slug"] == "renamed-hyper-pack"  # followed
    assert any(x["id"] == pid for x in client.get(f"{API}/products", params={"q": "hyper"}).json()["data"])
    assert not any(x["id"] == pid for x in client.get(f"{API}/products", params={"q": "Test Pack"}).json()["data"])

    # SKU uniqueness is case-insensitive
    other = ready_product(client, H, "UPD-2", brand["id"])
    r = client.patch(f"{API}/admin/products/{other['id']}", json={"sku": "upd-1"}, headers=h(other["version"]))
    assert r.status_code == 409 and r.json()["error"]["code"] == "SKU_TAKEN"
    assert client.post(f"{API}/admin/products", json={"name": "Dup Sku", "sku": "UPD-1", "brandId": brand["id"], "categoryId": p["category"]["id"], "sellingPaise": 5}, headers=H).status_code == 409

    # best seller badge (FR-004) shows on card and detail, at most one badge
    v = client.get(f"{API}/admin/products/{pid}", headers=H).json()["data"]["version"]
    assert client.patch(f"{API}/admin/products/{pid}", json={"bestSeller": True}, headers=h(v)).json()["data"]["bestSeller"] is True
    card = next(x for x in client.get(f"{API}/products", params={"q": "hyper"}).json()["data"] if x["id"] == pid)
    assert card["badges"] == ["best_seller"]
    assert client.get(f"{API}/products/{pid}").json()["data"]["badges"] == ["best_seller"]


def test_product_images_rules(client, H):
    brand = new_brand(client, H, "ImgBrand")
    p = ready_product(client, H, "IMG-1", brand["id"], images=[{"url": f"static/images/aeroparthub-battery-4s.webp?i={i}"} for i in range(5)])
    assert len(p["images"]) == 5 and p["images"][0]["isPrimary"] is True
    r = client.post(f"{API}/admin/products/{p['id']}/images", json={"url": "static/images/aeroparthub-hero.jpg"}, headers=H)
    assert r.status_code == 422 and r.json()["error"]["code"] == "TOO_MANY_IMAGES"  # FR-014: 1-5 images
    ids = [i["id"] for i in p["images"]]
    r = client.put(f"{API}/admin/products/{p['id']}/images/order", json={"orderedMediaIds": list(reversed(ids))}, headers=H)
    assert r.status_code == 200 and r.json()["data"]["images"][0]["id"] == ids[-1] and r.json()["data"]["images"][0]["isPrimary"]
    assert client.put(f"{API}/admin/products/{p['id']}/images/order", json={"orderedMediaIds": ids[:2]}, headers=H).status_code == 422
    for mid in ids[:-1]:
        assert client.delete(f"{API}/admin/products/{p['id']}/images/{mid}", headers=H).status_code == 200
    r = client.delete(f"{API}/admin/products/{p['id']}/images/{ids[-1]}", headers=H)
    assert r.status_code == 409 and r.json()["error"]["code"] == "IMAGE_REQUIRED"  # on-sale products keep >= 1 image
    assert client.delete(f"{API}/admin/products/{p['id']}/images/med_nope", headers=H).status_code == 404


def test_delete_draft_product(client, H, db):
    brand = new_brand(client, H, "DelBrand")
    p = ready_product(client, H, "DEL-1", brand["id"], _start=False)
    assert client.delete(f"{API}/admin/products/{p['id']}", headers=H).status_code == 204
    assert client.get(f"{API}/admin/products/{p['id']}", headers=H).status_code == 404
    assert db.execute(text("SELECT count(*) FROM stock_ledger WHERE product_id = :p"), {"p": p["id"]}).scalar_one() == 0


def test_admin_list_filters(client, H):
    low = client.get(f"{API}/admin/products", params={"lowStock": "true", "limit": 100}, headers=H).json()
    assert any(x["sku"] == "VE-6S-2200" for x in low["data"]) and all(x["inventory"]["available"] <= x["inventory"]["threshold"] for x in low["data"])
    assert client.get(f"{API}/admin/products", params={"publication": "weird"}, headers=H).status_code == 400
    assert client.get(f"{API}/admin/products", params={"limit": 5, "publication": "on_sale"}, headers=H).json()["meta"]["pagination"]["total"] >= 48


def test_related_products_management(client, H):
    brand = new_brand(client, H, "RelBrand")
    a, b, c = (ready_product(client, H, f"REL-{i}", brand["id"]) for i in range(3))
    r = client.put(f"{API}/admin/products/{a['id']}/related", json={"productIds": [c["id"], b["id"]]}, headers=H)
    assert r.status_code == 200 and r.json()["data"]["relatedProductIds"] == [c["id"], b["id"]]
    rel = client.get(f"{API}/products/{a['id']}/related").json()["data"]
    assert [x["id"] for x in rel[:2]] == [c["id"], b["id"]] and 2 <= len(rel) <= 4  # explicit picks first (FR-016)
    assert client.put(f"{API}/admin/products/{a['id']}/related", json={"productIds": [a["id"]]}, headers=H).json()["error"]["code"] == "INVALID_RELATED"
    assert client.put(f"{API}/admin/products/{a['id']}/related", json={"productIds": ["prd_nope"]}, headers=H).status_code == 422
    assert client.put(f"{API}/admin/products/{a['id']}/related", json={"productIds": []}, headers=H).json()["data"]["relatedProductIds"] == []
    # nothing attached -> falls back to popular products of the same category (still 2-4)
    assert 2 <= len(client.get(f"{API}/products/{a['id']}/related").json()["data"]) <= 4


def test_popular_products_manual_override(client, H):
    home = lambda: client.get(f"{API}/storefront/home").json()["data"]["popularProducts"]
    assert home()[0]["sku"] == "AF-X5-01"
    target = next(p for p in client.get(f"{API}/products", params={"limit": 100}).json()["data"] if p["sku"] == "VE-6S-2200")
    other = next(p for p in client.get(f"{API}/products", params={"limit": 100}).json()["data"] if p["sku"] == "TL-2207-1750")
    r = client.put(f"{API}/admin/storefront/popular-products", json={"orderedProductIds": [target["id"], other["id"]]}, headers=H)
    assert r.status_code == 200
    assert [p["sku"] for p in home()[:2]] == ["VE-6S-2200", "TL-2207-1750"]  # FR-003: manual override beats sales ranking
    assert client.put(f"{API}/admin/storefront/popular-products", json={"orderedProductIds": ["prd_nope"]}, headers=H).status_code == 422
    assert client.put(f"{API}/admin/storefront/popular-products", json={"orderedProductIds": []}, headers=H).status_code == 200
    assert home()[0]["sku"] == "AF-X5-01"


# ───────────────────────── deals (FR-005 / FR-006) ─────────────────────────
def deal_body(product_id, **over):
    body = dict(name="Test Deal", placement="week_deal", productId=product_id, discountType="percentage", value=10, startsAt=iso(NOW - timedelta(hours=1)), endsAt=iso(NOW + timedelta(days=2)))
    body.update(over)
    return body


def test_deal_lifecycle_and_public_effect(client, H):
    brand = new_brand(client, H, "DealBrand")
    p = ready_product(client, H, "DEAL-1", brand["id"])  # selling 200000, cost 60000
    r = client.post(f"{API}/admin/deals", json=deal_body(p["id"], value=25), headers=H)
    assert r.status_code == 201 and r.json()["data"]["state"] == "active" and etag(r) == '"1"' and r.json()["data"]["sku"] == "DEAL-1"
    d = r.json()["data"]
    card = client.get(f"{API}/products/{p['slug']}").json()["data"]
    assert card["price"]["sellingPaise"] == 150000 and card["price"]["activeDeal"]["dealId"] == d["id"] and card["badges"] == ["deal"]
    assert any(w["product"]["sku"] == "DEAL-1" for w in client.get(f"{API}/storefront/home").json()["data"]["weekDeals"])
    assert any(x["id"] == d["id"] for x in client.get(f"{API}/deals").json()["data"])
    assert any(x["sku"] == "DEAL-1" for x in client.get(f"{API}/products", params={"deal": "true", "limit": 100}).json()["data"])
    # price filter/sort use the effective (deal) price
    assert any(x["sku"] == "DEAL-1" for x in client.get(f"{API}/products", params={"maxPricePaise": 150000, "q": "DEAL-1"}).json()["data"])

    # pause / resume (separate admin control, FR-006)
    off = client.post(f"{API}/admin/deals/{d['id']}/deactivate", headers=H).json()["data"]
    assert off["state"] == "inactive" and client.get(f"{API}/products/{p['slug']}").json()["data"]["price"]["sellingPaise"] == 200000
    assert client.post(f"{API}/admin/deals/{d['id']}/activate", headers=H).json()["data"]["state"] == "active"

    # edit with optimistic concurrency
    ver = client.get(f"{API}/admin/deals", headers=H).json()["data"]
    cur = next(x for x in ver if x["id"] == d["id"])["version"]
    assert client.patch(f"{API}/admin/deals/{d['id']}", json={"value": 30}, headers=H).status_code == 428
    r = client.patch(f"{API}/admin/deals/{d['id']}", json={"value": 30}, headers={**H, "If-Match": f'"{cur}"'})
    assert r.status_code == 200 and r.json()["data"]["value"] == 30
    # a started deal cannot be deleted; a future one can
    assert client.delete(f"{API}/admin/deals/{d['id']}", headers=H).json()["error"]["code"] == "DEAL_IN_USE"
    fut = client.post(f"{API}/admin/deals", json=deal_body(p["id"], startsAt=iso(NOW + timedelta(days=5)), endsAt=iso(NOW + timedelta(days=6))), headers=H).json()["data"]
    assert fut["state"] == "scheduled" and client.delete(f"{API}/admin/deals/{fut['id']}", headers=H).status_code == 204


def test_deal_validation_rules(client, H):
    brand = new_brand(client, H, "DealRules")
    p = ready_product(client, H, "DRULE-1", brand["id"])
    draft = ready_product(client, H, "DRULE-2", brand["id"], _start=False)
    code = lambda r: r.json()["error"]["code"]
    assert code(client.post(f"{API}/admin/deals", json=deal_body(p["id"], value=100), headers=H)) == "INVALID_DISCOUNT"
    assert code(client.post(f"{API}/admin/deals", json=deal_body(p["id"], discountType="amount", value=200000), headers=H)) == "INVALID_DISCOUNT"
    assert code(client.post(f"{API}/admin/deals", json=deal_body(p["id"], endsAt=iso(NOW - timedelta(hours=2))), headers=H)) == "INVALID_WINDOW"
    assert code(client.post(f"{API}/admin/deals", json=deal_body(draft["id"]), headers=H)) == "PRODUCT_NOT_ON_SALE"
    assert code(client.post(f"{API}/admin/deals", json=deal_body("prd_nope"), headers=H)) == "PRODUCT_NOT_FOUND"
    assert client.post(f"{API}/admin/deals", json=deal_body(p["id"], value=0), headers=H).status_code == 422
    assert client.post(f"{API}/admin/deals", json=deal_body(p["id"], placement="banner"), headers=H).status_code == 422
    # below cost needs an explicit confirmation
    assert code(client.post(f"{API}/admin/deals", json=deal_body(p["id"], value=80), headers=H)) == "BELOW_COST"
    assert client.post(f"{API}/admin/deals", json=deal_body(p["id"], value=80, force=True), headers=H).status_code == 201
    # amount discounts are in paise
    q = ready_product(client, H, "DRULE-3", brand["id"])
    r = client.post(f"{API}/admin/deals", json=deal_body(q["id"], discountType="amount", value=50000), headers=H)
    assert r.status_code == 201 and client.get(f"{API}/products/{q['slug']}").json()["data"]["price"]["sellingPaise"] == 150000


def test_only_one_active_todays_deal(client, H):
    brand = new_brand(client, H, "TodayBrand")
    p = ready_product(client, H, "TODAY-1", brand["id"])
    # the seed already has an active Today's Deal covering now -> overlap rejected
    r = client.post(f"{API}/admin/deals", json=deal_body(p["id"], placement="todays_deal"), headers=H)
    assert r.status_code == 409 and r.json()["error"]["code"] == "PLACEMENT_TAKEN"
    # a non-overlapping future window is fine
    ok = client.post(f"{API}/admin/deals", json=deal_body(p["id"], placement="todays_deal", startsAt=iso(NOW + timedelta(days=30)), endsAt=iso(NOW + timedelta(days=31))), headers=H)
    assert ok.status_code == 201
    # pause the seeded one; now an overlapping new deal is allowed, and the old one cannot be resumed while it overlaps
    seeded = next(d for d in client.get(f"{API}/admin/deals", params={"state": "active"}, headers=H).json()["data"] if d["placement"] == "todays_deal")
    client.post(f"{API}/admin/deals/{seeded['id']}/deactivate", headers=H)
    assert client.get(f"{API}/storefront/home").json()["data"]["todaysDeal"] is None
    new = client.post(f"{API}/admin/deals", json=deal_body(p["id"], placement="todays_deal"), headers=H)
    assert new.status_code == 201
    assert client.get(f"{API}/storefront/home").json()["data"]["todaysDeal"]["product"]["sku"] == "TODAY-1"
    assert client.post(f"{API}/admin/deals/{seeded['id']}/activate", headers=H).status_code == 409


def test_deal_expires_automatically(client, H, db):
    brand = new_brand(client, H, "ExpBrand")
    p = ready_product(client, H, "EXP-1", brand["id"])
    d = client.post(f"{API}/admin/deals", json=deal_body(p["id"]), headers=H).json()["data"]
    assert client.get(f"{API}/products/{p['slug']}").json()["data"]["price"]["sellingPaise"] == 180000
    db.execute(text("UPDATE deals SET ends_at = now() - interval '1 minute' WHERE id = :i"), {"i": d["id"]})
    db.commit()
    assert client.get(f"{API}/products/{p['slug']}").json()["data"]["price"]["sellingPaise"] == 200000  # no job needed: expiry is evaluated at read time
    assert next(x for x in client.get(f"{API}/admin/deals", headers=H).json()["data"] if x["id"] == d["id"])["state"] == "expired"
    assert not any(x["id"] == d["id"] for x in client.get(f"{API}/deals").json()["data"])


# ───────────────────────── storefront content (FR-002) ─────────────────────────
def test_hero_draft_apply_flow(client, H):
    draft = client.get(f"{API}/admin/storefront/drafts/hero", headers=H).json()["data"]
    assert draft["activeVersion"] == 1 and draft["differsFromActive"] is False and draft["version"] == 2
    card = dict(draft["content"]["cards"][0], headline="Winter Sale", destination={"type": "category", "value": "batteries"})
    # validation
    too_many = {"sectionTemplate": "classic", "cards": [card] * 6}
    assert client.put(f"{API}/admin/storefront/drafts/hero", json={"content": too_many}, headers=H).json()["error"]["details"][0]["code"] == "MAX_5"
    bad_dest = {"sectionTemplate": "classic", "cards": [dict(card, destination={"type": "category", "value": "nope"})]}
    assert client.put(f"{API}/admin/storefront/drafts/hero", json={"content": bad_dest}, headers=H).status_code == 422
    assert client.put(f"{API}/admin/storefront/drafts/hero", json={"content": {"cards": [dict(card, headline="")]}}, headers=H).status_code == 422
    saved = client.put(f"{API}/admin/storefront/drafts/hero", json={"content": {"sectionTemplate": "classic", "cards": [card]}}, headers=H).json()["data"]
    assert saved["differsFromActive"] is True
    # drafts do not leak to the storefront
    assert client.get(f"{API}/storefront/home").json()["data"]["hero"]["cards"][0]["headline"] == "Explore. Discover."
    assert apply_draft(client, H, "hero", 99).json()["error"]["code"] == "DRAFT_CHANGED"
    assert client.post(f"{API}/admin/storefront/drafts/hero/apply", json={"expectedDraftVersion": saved["version"]}, headers=H).status_code == 422  # OTP required
    r = apply_draft(client, H, "hero", saved["version"])
    assert r.status_code == 200 and r.json()["data"]["activeVersion"] == saved["version"]
    assert client.get(f"{API}/storefront/home").json()["data"]["hero"]["cards"][0]["headline"] == "Winter Sale"
    states = [v["state"] for v in client.get(f"{API}/admin/storefront/versions/hero", headers=H).json()["data"]]
    assert states == ["active", "archived"]
    assert client.post(f"{API}/admin/storefront/drafts/hero/apply/request", headers=H).json()["error"]["code"] == "NO_DRAFT"
    assert client.get(f"{API}/admin/storefront/drafts/unknown", headers=H).status_code == 404


def test_home_category_tiles_draft_apply_and_discard(client, H):
    drones = top_category(client, H, "Drones")
    motors = top_category(client, H, "Motors")
    draft = client.get(f"{API}/admin/storefront/drafts/home_categories", headers=H).json()["data"]
    assert draft["content"] == []
    tiles = [{"categoryId": motors["id"], "label": "Fast Motors", "sortOrder": 0}, {"categoryId": drones["id"], "sortOrder": 1}]
    dup = tiles + [tiles[0]]
    assert client.put(f"{API}/admin/storefront/drafts/home_categories", json={"content": dup}, headers=H).status_code == 422
    assert client.put(f"{API}/admin/storefront/drafts/home_categories", json={"content": [{"categoryId": "cat_nope"}]}, headers=H).status_code == 422
    saved = client.put(f"{API}/admin/storefront/drafts/home_categories", json={"content": tiles}, headers=H).json()["data"]
    # until applied the storefront still shows the default 7 launch tiles
    assert len(client.get(f"{API}/storefront/home").json()["data"]["categories"]) == 7
    assert apply_draft(client, H, "home_categories", saved["version"]).status_code == 200
    cats = client.get(f"{API}/storefront/home").json()["data"]["categories"]
    assert [(c["label"], c["destination"]["value"]) for c in cats] == [("Fast Motors", "motors"), ("Drones", "drones")]
    # discard a later draft
    client.put(f"{API}/admin/storefront/drafts/home_categories", json={"content": [tiles[1]]}, headers=H)
    assert client.delete(f"{API}/admin/storefront/drafts/home_categories", headers=H).status_code == 204
    assert client.get(f"{API}/admin/storefront/drafts/home_categories", headers=H).json()["data"]["differsFromActive"] is False
    # a tile whose category is later hidden disappears from the storefront instead of breaking it
    client.patch(f"{API}/admin/categories/{motors['id']}", json={"enabled": False}, headers={**H, "If-Match": f'"{motors["version"]}"'})
    assert [c["label"] for c in client.get(f"{API}/storefront/home").json()["data"]["categories"]] == ["Drones"]


# ───────────────────────── audit ─────────────────────────
def test_every_admin_mutation_is_audited(client, H, db):
    before = db.execute(text("SELECT count(*) FROM audit_events")).scalar_one()
    brand = new_brand(client, H, "AuditBrand")
    p = ready_product(client, H, "AUD-1", brand["id"])
    client.patch(f"{API}/admin/products/{p['id']}", json={"name": "Audited Pack"}, headers={**H, "If-Match": f'"{p["version"]}"'})
    db.expire_all()
    actions = [r[0] for r in db.execute(text("SELECT action FROM audit_events WHERE entity_ref IN ('AuditBrand','AUD-1') ORDER BY at, id"))]
    assert actions == ["brand.created", "product.created", "product.sale_started", "product.updated"]
    row = db.execute(text("SELECT actor_id, actor_roles, module, outcome, before, after, request_id FROM audit_events WHERE action = 'product.updated' AND entity_ref = 'AUD-1'")).one()
    assert row.actor_id.startswith("stf_") and row.actor_id != "stf_dev" and row.actor_roles == "owner_admin" and row.module == "catalogue" and row.outcome == "success"
    assert row.before["name"] == "Test Pack AUD-1" and row.after["name"] == "Audited Pack" and row.request_id
    # failed (rolled-back) requests leave no audit row
    n = db.execute(text("SELECT count(*) FROM audit_events")).scalar_one()
    client.post(f"{API}/admin/products", json={"name": "Dup", "sku": "AUD-1", "brandId": brand["id"], "categoryId": p["category"]["id"], "sellingPaise": 5}, headers=H)
    db.expire_all()
    assert db.execute(text("SELECT count(*) FROM audit_events")).scalar_one() == n
    assert n > before
