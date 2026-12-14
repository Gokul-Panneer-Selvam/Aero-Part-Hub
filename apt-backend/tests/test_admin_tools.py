"""M09 — customer management, abandoned-cart statistics and product bulk upload (FR-061, FR-062, FR-064)."""
import csv
import io
import zipfile
from datetime import date, timedelta

import pytest
from conftest import staff_login
from helpers import API, add_address, add_to_cart, make_product, new_brand, place, preview, uid, download
from sqlalchemy import text
from test_inventory import deliver
from test_orders import customer, mails, new_order, pay
from test_quotes_abandoned import flag_one

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200
JPG = b"\xff\xd8\xff\xe0" + b"1" * 200


def support(client):
    return staff_login(client, "support@aeroparthub.co")[1]


# ───────────────────────── customers (FR-062) ─────────────────────────
def spender(client, admin, db, paid_qty=1, cancel=False, unpaid=False):
    p = make_product(client, admin, price=100000, stock=50)
    email, h, order, _ = new_order(client, admin, qty=paid_qty, products=[p])
    if not unpaid:
        pay(order["orderNumber"])
    if cancel:
        client.post(f"{API}/admin/orders/{order['orderNumber']}/cancel", json={"reason": "duplicate order"}, headers=admin)
    cid = db.execute(text("SELECT id FROM customers WHERE email = :e"), {"e": email}).scalar_one()
    return email, cid, order


def test_directory_shows_spend_and_orders_and_counts_only_real_sales(client, admin, db):
    big_email, big_id, big = spender(client, admin, db, paid_qty=3)
    small_email, small_id, small = spender(client, admin, db)
    cancel_email, cancel_id, _ = spender(client, admin, db, cancel=True)
    unpaid_email, unpaid_id, _ = spender(client, admin, db, unpaid=True)
    rows = {r["id"]: r for r in client.get(f"{API}/admin/customers", params={"limit": 100}, headers=admin).json()["data"]}
    assert (rows[big_id]["orderCount"], rows[big_id]["lifetimeSpendPaise"]) == (1, big["totalPaise"]) and rows[small_id]["lifetimeSpendPaise"] == small["totalPaise"]
    for cid in (cancel_id, unpaid_id):
        assert (rows[cid]["orderCount"], rows[cid]["lifetimeSpendPaise"], rows[cid]["lastOrderAt"]) == (0, 0, None)
    assert rows[big_id]["lastOrderAt"] and rows[big_id]["lastActiveAt"] and rows[big_id]["accountType"] == "b2c" and rows[big_id]["email"] == big_email
    by_spend = [r["id"] for r in client.get(f"{API}/admin/customers", params={"sort": "spend", "limit": 100}, headers=admin).json()["data"]]
    assert by_spend.index(big_id) < by_spend.index(small_id) < by_spend.index(cancel_id)
    assert client.get(f"{API}/admin/customers", params={"sort": "orders", "limit": 1}, headers=admin).json()["data"][0]["orderCount"] >= 1
    assert client.get(f"{API}/admin/customers", params={"sort": "bogus"}, headers=admin).status_code == 422


def test_directory_search_and_filters(client, admin, db):
    email, cid, order = spender(client, admin, db)
    find = lambda **p: [r["id"] for r in client.get(f"{API}/admin/customers", params={"limit": 100, **p}, headers=admin).json()["data"]]
    assert find(q=email) == [cid] and find(q=email.upper()) == [cid] and find(q="no-such-person-xyz") == []
    assert cid in find(q="Test User")
    assert find(q="%") == [] and find(q="_") == []
    assert cid in find(minSpendPaise=order["totalPaise"]) and cid not in find(minSpendPaise=order["totalPaise"] + 1)
    assert cid in find(joinedFrom=date.today().isoformat()) and find(joinedFrom=(date.today() + timedelta(days=2)).isoformat()) == [] and cid in find(joinedTo=(date.today() + timedelta(days=1)).isoformat())
    assert find(joinedTo="2020-01-01") == [] and cid not in find(type="b2b") and cid in find(type="b2c")
    page = client.get(f"{API}/admin/customers", params={"limit": 2}, headers=admin).json()
    assert len(page["data"]) == 2 and page["meta"]["pagination"]["hasMore"] is True
    nxt = client.get(f"{API}/admin/customers", params={"limit": 2, "cursor": page["meta"]["pagination"]["nextCursor"]}, headers=admin).json()["data"]
    assert {r["id"] for r in nxt}.isdisjoint({r["id"] for r in page["data"]})


def test_profile_has_lifetime_value_and_every_view_is_audited(client, admin, db):
    email, cid, order = spender(client, admin, db, paid_qty=2)
    p = client.get(f"{API}/admin/customers/{cid}", headers=admin).json()["data"]
    assert p["email"] == email and p["lifetimeSpendPaise"] == order["totalPaise"] and p["orderCount"] == 1 and p["firstOrderAt"] == p["lastOrderAt"] and p["joinedAt"] and "gstin" in p
    assert client.get(f"{API}/admin/customers/usr_nope", headers=admin).status_code == 404
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'customer.viewed' AND entity_id = :c"), {"c": cid}).scalar_one() == 1


def test_customer_orders_newest_first_and_only_theirs(client, admin, db):
    p = make_product(client, admin, price=100000, stock=50)
    email, h, a = customer(client)
    numbers = []
    for _ in range(3):
        add_to_cart(client, h, p["id"])
        numbers.append(place(client, h, a, preview(client, h, a).json()["data"]).json()["data"]["order"]["orderNumber"])
    other_email, _, other, _ = new_order(client, admin)
    cid = db.execute(text("SELECT id FROM customers WHERE email = :e"), {"e": email}).scalar_one()
    page = client.get(f"{API}/admin/customers/{cid}/orders", params={"limit": 2}, headers=admin).json()
    assert [o["orderNumber"] for o in page["data"]] == numbers[::-1][:2] and page["meta"]["pagination"]["hasMore"] is True
    rest = client.get(f"{API}/admin/customers/{cid}/orders", params={"limit": 2, "cursor": page["meta"]["pagination"]["nextCursor"]}, headers=admin).json()["data"]
    assert [o["orderNumber"] for o in rest] == [numbers[0]] and other["orderNumber"] not in numbers
    assert client.get(f"{API}/admin/customers/usr_nope/orders", headers=admin).status_code == 404


def test_customer_export_is_audited_and_owner_only(client, admin, db):
    email, cid, order = spender(client, admin, db)
    r = download(client, client.get(f"{API}/admin/customers/export", params={"q": email}, headers=admin))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and "attachment" in r.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert len(rows) == 1 and rows[0]["Email"] == email and int(rows[0]["Lifetime spend (paise)"]) == order["totalPaise"] and rows[0]["Customer ID"] == cid
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'customers.exported'")).scalar_one() >= 1
    _, shopper, _ = customer(client)
    for path in ("customers", "customers/export", f"customers/{cid}", f"customers/{cid}/orders"):
        assert client.get(f"{API}/admin/{path}", headers=shopper).status_code == 403
        assert client.get(f"{API}/admin/{path}").status_code == 401
        for who in ("support@aeroparthub.co", "inventory@aeroparthub.co", "orders@aeroparthub.co"):
            assert client.get(f"{API}/admin/{path}", headers=staff_login(client, who)[1]).status_code == 403, (path, who)


# ───────────────────────── abandoned carts (FR-061) ─────────────────────────
def test_abandoned_cart_statistics(client, admin, db):
    day = date.today().isoformat()
    window = {"from": (date.today() - timedelta(days=1)).isoformat(), "to": (date.today() + timedelta(days=1)).isoformat()}
    base = client.get(f"{API}/admin/carts/abandoned/stats", params=window, headers=admin).json()["data"]
    e, h, cid, p, ab = flag_one(client, admin, db, 300000, 2)
    sent = client.post(f"{API}/admin/carts/abandoned/{ab['id']}/offer", json={"discountType": "percentage", "value": 10}, headers={**admin, "Idempotency-Key": uid("o") + "-key"})
    assert sent.status_code == 201
    deliver()
    s = client.get(f"{API}/admin/carts/abandoned/stats", params=window, headers=admin).json()["data"]
    assert s["abandonedCarts"] == base["abandonedCarts"] + 1 and s["abandonedValuePaise"] >= base["abandonedValuePaise"] + 600000
    assert s["offersSent"] == base["offersSent"] + 1 and s["offersRedeemed"] == base["offersRedeemed"] and s["emailsOpened"] is None and "not tracked" in s["emailsOpenedNote"]
    left = {x["productId"]: x for x in s["productsLeftBehind"]}
    assert left[p["id"]]["units"] == 2 and left[p["id"]]["carts"] == 1 and left[p["id"]]["name"] == p["name"]
    total = s["abandonedCarts"] + s["ordersPlaced"]
    assert s["abandonmentRatePercent"] == round(s["abandonedCarts"] * 100 / total, 1)
    # redeeming the offer at checkout is a conversion
    token = mails(e, "cart_offer")[-1].text.split("offer=")[1].split()[0]
    client.post(f"{API}/cart/offer", json={"token": token}, headers=h)
    a = add_address(client, h)["id"]
    assert place(client, h, a, preview(client, h, a).json()["data"]).status_code == 201
    r = client.get(f"{API}/admin/carts/abandoned/stats", params=window, headers=admin).json()["data"]
    assert r["offersRedeemed"] == s["offersRedeemed"] + 1 and r["recoveredCarts"] == s["recoveredCarts"] + 1 and r["recoveredValuePaise"] > s["recoveredValuePaise"]
    assert r["offerConversionRatePercent"] == round(r["offersRedeemed"] * 100 / r["offersSent"], 1) and p["id"] not in {x["productId"] for x in r["productsLeftBehind"]}
    quiet = client.get(f"{API}/admin/carts/abandoned/stats", params={"from": "2020-01-01", "to": "2020-01-02"}, headers=admin).json()["data"]
    assert quiet["abandonedCarts"] == 0 and quiet["abandonmentRatePercent"] is None and quiet["offerConversionRatePercent"] is None and quiet["productsLeftBehind"] == []
    assert client.get(f"{API}/admin/carts/abandoned/stats", params={"from": "2026-01-02", "to": "2026-01-01"}, headers=admin).status_code == 422
    assert client.get(f"{API}/admin/carts/abandoned/stats", headers=support(client)).status_code == 403
    assert day


# ───────────────────────── bulk upload (FR-064) ─────────────────────────
def columns():
    from modules.catalogue.catalogue_import_service import COLUMNS

    return COLUMNS


def good_row(brand_row, **over):
    sku = over.pop("sku", uid("BULK").upper())
    row = {"name": f"Bulk Battery {sku}", "sku": sku, "brand": brand_row["name"], "category": "Batteries", "sellingPaise": "249000", "mrpPaise": "299000", "costPaise": "150000", "gstRatePercent": "18", "hsn": "8507",
           "description": "A bulk imported pack", "weightGrams": "180", "stock": "20", "stockThreshold": "5", "preOrder": "false", "specs": "capacity=1500mAh|voltage=11.1V · 3S|connector=XT60", "images": f"{sku}-1.png|{sku}-2.jpg"}
    row.update(over)
    return row


def make_csv(rows, header=None):
    out = io.StringIO()
    writer = csv.writer(out)
    header = header or columns()
    writer.writerow(header)
    for r in rows:
        writer.writerow([r.get(c, "") for c in header])
    return out.getvalue().encode("utf-8")


def make_zip(files: dict):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def post_csv(client, admin, data, expect=201):
    r = client.post(f"{API}/admin/products/import/preview", content=data, headers={**admin, "Content-Type": "text/csv"})
    assert r.status_code == expect, r.text
    return r.json()["data"] if r.status_code < 400 else r.json()


def post_zip(client, admin, import_id, data, expect=200):
    r = client.post(f"{API}/admin/products/import/{import_id}/images", content=data, headers={**admin, "Content-Type": "application/zip"})
    assert r.status_code == expect, r.text
    return r.json()["data"] if r.status_code < 400 else r.json()


def commit(client, admin, import_id, expect=200):
    r = client.post(f"{API}/admin/products/import/{import_id}/commit", headers=admin)
    assert r.status_code == expect, r.text
    return r.json()["data"] if r.status_code < 400 else r.json()


@pytest.fixture()
def uploads(tmp_path, monkeypatch):
    from config import AppConfig

    monkeypatch.setattr(AppConfig.get(), "upload_dir", str(tmp_path))
    return tmp_path


def test_template_lists_the_columns_and_is_for_catalogue_editors(client, admin):
    r = download(client, client.get(f"{API}/admin/products/import/template", headers=admin))
    rows = list(csv.reader(io.StringIO(r.text)))
    assert r.headers["content-type"].startswith("text/csv") and rows[0] == columns() and len(rows) == 2 and rows[1][1] == "EXAMPLE-001"
    for who in ("inventory@aeroparthub.co", "orders@aeroparthub.co", "support@aeroparthub.co"):
        staff = staff_login(client, who)[1]
        assert client.get(f"{API}/admin/products/import/template", headers=staff).status_code == 403
        assert client.post(f"{API}/admin/products/import/preview", content=b"x", headers=staff).status_code == 403
    assert client.get(f"{API}/admin/products/import/template").status_code == 401


def test_preview_reports_every_problem_per_row_and_creates_nothing(client, admin, db):
    brand = new_brand(client, admin)
    existing = make_product(client, admin)
    dup = uid("DUP").upper()
    rows = [
        good_row(brand),  # line 2: fine
        good_row(brand, brand="No Such Brand"),  # 3
        good_row(brand, category="Nonexistent"),  # 4
        good_row(brand, sellingPaise="abc"),  # 5
        good_row(brand, sku=existing["sku"]),  # 6: already in the catalogue
        good_row(brand, sku=dup), good_row(brand, sku=dup),  # 7 ok, 8 repeated in the file
        good_row(brand, mrpPaise="100"),  # 9: MRP below the selling price
        good_row(brand, images="bad name.png"),  # 10
        good_row(brand, images="|".join(f"x{i}.png" for i in range(6))),  # 11
        good_row(brand, specs="nonsense=1"),  # 12: not a spec of the category
        good_row(brand, specs="capacity"),  # 13: not key=value
        good_row(brand, preOrder="maybe"),  # 14
        good_row(brand, expectedOn="31/12/2026"),  # 15
        good_row(brand, name="x"),  # 16: name too short
    ]
    before = db.execute(text("SELECT count(*) FROM products")).scalar_one()
    r = post_csv(client, admin, make_csv(rows))
    status = {x["line"]: x for x in r["rows"]}
    assert r["counts"] == {"rows": 15, "valid": 2, "invalid": 13} and [l for l, x in status.items() if x["status"] == "ok"] == [2, 7]
    expect = {3: "brand", 4: "category", 5: "sellingPaise", 6: "sku", 8: "sku", 9: "mrpPaise", 10: "images", 11: "images", 12: "specs", 13: "specs", 14: "preOrder", 15: "expectedOn", 16: "name"}
    for line, field in expect.items():
        assert any(e["field"].startswith(field) for e in status[line]["errors"]), (line, status[line]["errors"])
    assert all(e["message"] for x in r["rows"] for e in x["errors"])
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM products")).scalar_one() == before  # a preview never creates anything
    assert client.get(f"{API}/admin/products/import/{r['importId']}", headers=admin).json()["data"]["counts"] == r["counts"]


def test_preview_rejects_unusable_files(client, admin, monkeypatch):
    from config import AppConfig

    brand = new_brand(client, admin)
    assert post_csv(client, admin, make_csv([good_row(brand)], ["name", "sku"]), 422)["error"]["code"] == "MISSING_COLUMNS"
    assert post_csv(client, admin, b"\xff\xfe\x00bad", 422)["error"]["code"] in ("INVALID_FILE", "MISSING_COLUMNS")
    assert post_csv(client, admin, make_csv([]), 422)["error"]["code"] == "EMPTY_FILE"
    extra = make_csv([good_row(brand)], [*columns(), "colour"])
    assert [w["column"] for w in post_csv(client, admin, extra)["warnings"] if w["type"] == "unknown_column"] == ["colour"]
    monkeypatch.setattr(AppConfig.get(), "import_max_rows", 2)
    assert post_csv(client, admin, make_csv([good_row(brand) for _ in range(3)]), 422)["error"]["code"] == "TOO_MANY_ROWS"
    monkeypatch.setattr(AppConfig.get(), "import_max_csv_bytes", 50)
    assert post_csv(client, admin, make_csv([good_row(brand)]), 413)["error"]["code"] == "FILE_TOO_LARGE"
    assert client.post(f"{API}/admin/products/import/imp_nope/commit", headers=admin).status_code == 404


def test_images_are_matched_by_filename_and_oddities_become_warnings(client, admin, uploads):
    brand = new_brand(client, admin)
    a, b = good_row(brand), good_row(brand, images="")
    r = post_csv(client, admin, make_csv([a, b]))
    sku = a["sku"]
    z = make_zip({f"photos/{sku}-1.png": PNG, f"{sku}-2.jpg": JPG, "extra.png": PNG, "evil name.png": PNG, "notimage.png": b"just text", "../../escape.png": PNG, "__MACOSX/x.png": PNG, ".hidden.png": PNG})
    out = post_zip(client, admin, r["importId"], z)
    kinds = {(w["type"], w.get("file")) for w in out["warnings"]}
    assert out["matchedImages"] == 2 and out["imagesUploaded"] == 4 and ("unmatched_image", "extra.png") in kinds and ("unmatched_image", "escape.png") in kinds
    assert ("unsafe_filename", "evil name.png") in kinds and ("not_an_image", "notimage.png") in kinds and not any(w["type"] == "missing_image" for w in out["warnings"])
    folder = uploads / "products" / "imports" / r["importId"]
    assert sorted(p.name for p in folder.iterdir()) == sorted([f"{sku}-1.png", f"{sku}-2.jpg", "extra.png", "escape.png"])
    assert not (uploads / "escape.png").exists() and not (uploads.parent / "escape.png").exists()  # nothing written outside the import folder
    again = post_zip(client, admin, r["importId"], make_zip({f"{sku}-1.png": PNG}))
    assert any(w["type"] == "missing_image" and w["file"] == f"{sku}-2.jpg" and w["line"] == 2 for w in again["warnings"]) and sorted(p.name for p in folder.iterdir()) == [f"{sku}-1.png"]  # a new zip replaces the old


def test_zip_rules(client, admin, uploads, monkeypatch):
    from config import AppConfig

    brand = new_brand(client, admin)
    r = post_csv(client, admin, make_csv([good_row(brand)]))
    assert post_zip(client, admin, r["importId"], b"not a zip", 422)["error"]["code"] == "INVALID_FILE"
    monkeypatch.setattr(AppConfig.get(), "import_zip_max_bytes", 1000)
    assert post_zip(client, admin, r["importId"], make_zip({"a.png": PNG * 20}), 413)["error"]["code"] == "FILE_TOO_LARGE"
    big = io.BytesIO()
    with zipfile.ZipFile(big, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("bomb.png", PNG + b"\0" * 5000)
    assert len(big.getvalue()) < 1000 and post_zip(client, admin, r["importId"], big.getvalue(), 422)["error"]["code"] == "ZIP_TOO_LARGE"  # small to send, huge unpacked
    monkeypatch.setattr(AppConfig.get(), "import_zip_max_bytes", 100 * 1024 * 1024)
    monkeypatch.setattr(AppConfig.get(), "import_image_max_bytes", 100)
    out = post_zip(client, admin, r["importId"], make_zip({"fat.png": PNG}))
    assert ("image_too_large", "fat.png") in {(w["type"], w.get("file")) for w in out["warnings"]}
    assert post_zip(client, admin, "imp_nope", make_zip({"a.png": PNG}), 404)["error"]["code"] == "IMPORT_NOT_FOUND"


def test_commit_creates_draft_products_with_their_images_and_stock(client, admin, uploads, db):
    brand = new_brand(client, admin)
    good, noimg = good_row(brand), good_row(brand, images="")
    broken = good_row(brand, brand="No Such Brand")
    r = post_csv(client, admin, make_csv([good, broken, noimg]))
    post_zip(client, admin, r["importId"], make_zip({f"{good['sku']}-1.png": PNG}))  # the second named image is missing
    res = commit(client, admin, r["importId"])
    result = res["result"]
    assert (result["created"], result["failed"], result["skipped"]) == (2, 0, 1) and res["status"] == "committed"
    by_line = {x["line"]: x for x in result["rows"]}
    assert by_line[3]["status"] == "skipped" and by_line[3]["errors"][0]["field"] == "brand" and by_line[2]["status"] == "created" and by_line[4]["status"] == "created"
    product = client.get(f"{API}/admin/products/{by_line[2]['productId']}", headers=admin).json()["data"]
    assert product["publication"] == "draft" and product["sku"] == good["sku"] and product["inventory"]["onHand"] == 20 and product["inventory"]["threshold"] == 5 and product["weightGrams"] == 180
    assert [i["url"].endswith(f"/uploads/products/imports/{r['importId']}/{good['sku']}-1.png") for i in product["images"]] == [True]  # only the image that arrived
    assert {s["label"] for s in product["specs"]} >= {"Capacity", "Voltage", "Connector"}
    assert client.get(f"{API}/products/{product['id']}").status_code == 404  # a draft is not public
    assert client.post(f"{API}/admin/products/{product['id']}/start-sale", headers=admin).status_code == 200  # imported products can go on sale
    assert client.post(f"{API}/admin/products/{by_line[4]['productId']}/start-sale", headers=admin).status_code == 422  # no image yet: not ready
    again = commit(client, admin, r["importId"])
    assert again["result"] == result  # repeating changes nothing
    assert post_zip(client, admin, r["importId"], make_zip({"a.png": PNG}), 409)["error"]["code"] == "IMPORT_COMMITTED"
    assert db.execute(text("SELECT count(*) FROM products WHERE sku = :s"), {"s": good["sku"]}).scalar_one() == 1
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'product.import_committed' AND entity_id = :i"), {"i": r["importId"]}).scalar_one() == 1
    assert db.execute(text("SELECT count(*) FROM audit_events WHERE action = 'product.created' AND entity_ref = :s"), {"s": good["sku"]}).scalar_one() == 1


def test_a_row_that_fails_at_commit_does_not_stop_the_others(client, admin):
    brand = new_brand(client, admin)
    a, b = good_row(brand), good_row(brand)
    r = post_csv(client, admin, make_csv([a, b]))
    make_product(client, admin, sku=b["sku"])  # someone creates the same SKU after the check
    result = commit(client, admin, r["importId"])["result"]
    assert (result["created"], result["failed"]) == (1, 1)
    failed = next(x for x in result["rows"] if x["status"] == "failed")
    assert failed["sku"] == b["sku"] and failed["errors"][0]["message"]
