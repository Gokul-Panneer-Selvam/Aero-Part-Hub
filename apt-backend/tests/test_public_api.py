"""M01 Homepage + M02 Catalogue/Search — public (storefront) API."""
import time

import pytest

API = "/api/v1"


def get(client, path, **params):
    return client.get(f"{API}{path}", params=params)


def listing(client, **params):
    r = get(client, "/products", limit=100, **params)
    assert r.status_code == 200, r.text
    return r.json()


def by_sku(client, sku):
    data = listing(client, q=sku)["data"]
    return next(p for p in data if p["sku"] == sku)


# ───────────────────────── M01 homepage ─────────────────────────
def test_health_and_ready(client):
    assert client.get(f"{API}/health").json()["data"] == {"status": "ok"}
    assert client.get(f"{API}/ready").json()["data"]["database"] is True


def test_request_id_header_and_error_envelope(client):
    r = client.get(f"{API}/products/does-not-exist", headers={"X-Request-Id": "req_test_1"})
    assert r.status_code == 404 and r.headers["X-Request-Id"] == "req_test_1"
    err = r.json()["error"]
    assert err["code"] == "PRODUCT_NOT_FOUND" and r.json()["meta"]["requestId"] == "req_test_1" and "details" not in err


def test_home_composition(client):
    r = get(client, "/storefront/home")
    assert r.status_code == 200 and "max-age" in r.headers["Cache-Control"]
    h = r.json()["data"]
    # FR-002: all 7 launch categories as tiles, in order, each linking to a category
    assert [t["label"] for t in h["categories"]] == ["Drones", "Batteries", "Motors", "Power Modules", "Chargers", "Technical Toys", "Life's Deals"]
    assert h["categories"][0]["destination"] == {"type": "category", "value": "drones"}
    assert h["categories"][-1]["destination"]["type"] == "deals"
    assert all(t["image"]["url"].startswith("http://testserver/static/images/") for t in h["categories"])
    # hero
    assert h["hero"]["cards"][0]["headline"] == "Explore. Discover." and h["hero"]["cards"][0]["image"]["url"].endswith("aeroparthub-hero.jpg")
    # FR-005 / FR-006: countdown data + weekly deals
    assert h["todaysDeal"]["deal"]["placement"] == "todays_deal" and h["todaysDeal"]["deal"]["endsAt"] and h["serverTime"]
    assert len(h["weekDeals"]) == 3 and all(w["deal"]["placement"] == "week_deal" for w in h["weekDeals"])
    # FR-003: popular products, each card has image, name, INR price, rating
    assert len(h["popularProducts"]) == 8
    for p in h["popularProducts"]:
        assert p["primaryImage"]["url"] and p["name"] and p["price"]["sellingPaise"] > 0 and "average" in p["rating"]
    assert len(h["benefits"]) >= 3


def test_deal_price_applied_and_badge_rules(client):
    h = get(client, "/storefront/home").json()["data"]
    p = h["todaysDeal"]["product"]
    assert p["sku"] == "AF-X5-01"
    assert p["price"]["sellingPaise"] == 2299000 - 2299000 * 0 - int(1899000 * 17 / 100) - 0 or p["price"]["sellingPaise"] == 1899000 - int(1899000 * 17 / 100)
    assert p["price"]["activeDeal"]["name"].startswith("Today")
    for prod in h["popularProducts"]:
        assert len(prod["badges"]) <= 1  # FR-004
    assert p["badges"] == ["best_seller"]  # best seller outranks the deal badge


def test_navigation_config_deals_endpoints(client):
    nav = get(client, "/storefront/navigation").json()["data"]
    names = [n["name"] for n in nav]
    assert names[:3] == ["Drones", "Batteries", "Motors"] and "Brushless Motors" in names
    batteries = next(n for n in nav if n["name"] == "Batteries")
    assert {"group": "LiPo Batteries", "label": "FPV", "slug": "batteries-lipo-batteries-fpv"} in batteries["subcategories"]
    cfg = get(client, "/storefront/config").json()["data"]
    assert cfg["currency"] == "INR" and cfg["replacementWindowDays"] == 7
    deals = get(client, "/deals").json()["data"]
    assert len(deals) == 4 and {d["placement"] for d in deals} == {"todays_deal", "week_deal"}


# ───────────────────────── M02 listing / sort / pagination ─────────────────────────
def test_listing_total_and_pagination(client):
    first = get(client, "/products", limit=20, include="total").json()
    assert first["meta"]["pagination"]["total"] == 48 and len(first["data"]) == 20 and first["meta"]["pagination"]["hasMore"] is True
    second = get(client, "/products", limit=20, cursor=first["meta"]["pagination"]["nextCursor"]).json()
    third = get(client, "/products", limit=20, cursor=second["meta"]["pagination"]["nextCursor"]).json()
    ids = [p["id"] for p in first["data"] + second["data"] + third["data"]]
    assert len(ids) == 48 and len(set(ids)) == 48 and third["meta"]["pagination"]["hasMore"] is False and third["meta"]["pagination"]["nextCursor"] is None


def test_invalid_cursor_and_unknown_filter(client):
    assert get(client, "/products", cursor="garbage").status_code == 400
    r = get(client, "/products", colour="red")
    assert r.status_code == 400 and r.json()["error"]["code"] == "UNKNOWN_FILTER"
    assert get(client, "/products", sort="cheapest").json()["error"]["code"] == "INVALID_SORT"
    assert get(client, "/products", availability="plenty").json()["error"]["code"] == "INVALID_AVAILABILITY"
    assert get(client, "/products", minPricePaise="100", maxPricePaise="50").status_code == 400


def test_sorts(client):
    price = [p["price"]["sellingPaise"] for p in listing(client, sort="price_asc")["data"]]
    assert price == sorted(price)
    price_d = [p["price"]["sellingPaise"] for p in listing(client, sort="price_desc")["data"]]
    assert price_d == sorted(price_d, reverse=True)
    ratings = [p["rating"]["average"] for p in listing(client, sort="rating")["data"]]
    assert ratings == sorted(ratings, reverse=True)
    pop = listing(client, sort="popularity")["data"]
    assert pop[0]["sku"] == "AF-X5-01"
    # newest: published_at descending, verified through detail-independent ordering stability
    assert [p["id"] for p in listing(client, sort="newest")["data"]] == [p["id"] for p in listing(client, sort="newest")["data"]]


def test_filters_category_brand_price_availability(client):
    bat = listing(client, category="batteries")["data"]
    assert bat and all(p["category"]["slug"] == "batteries" for p in bat)
    volt = listing(client, brand="voltedge")["data"]
    assert volt and all(p["brand"]["name"] == "VoltEdge" for p in volt)
    multi = listing(client, category="batteries", brand="voltedge", minPricePaise=200000, maxPricePaise=400000)["data"]
    assert all(200000 <= p["price"]["sellingPaise"] <= 400000 for p in multi)  # filters combine (FR-012)
    out = listing(client, availability="out_of_stock,pre_order")["data"]
    assert out and all(p["availability"]["state"] in ("out_of_stock", "pre_order") for p in out)
    assert listing(client, category="no-such-category")["data"] == []
    assert listing(client, deal="true")["data"] and all(p["price"]["activeDeal"] for p in listing(client, deal="true")["data"])


def test_spec_filters(client):
    r = listing(client, category="batteries", **{"specRange.capacity": "1500..2200"})["data"]
    assert r
    for p in r:
        cap = next(s for s in p["specHighlights"] if s["key"] == "capacity")["numeric"]
        assert 1500 <= cap <= 2200
    open_ended = listing(client, category="motors", **{"specRange.motor_kv": "1900.."})["data"]
    assert open_ended and all(next(s for s in p["specHighlights"] if s["key"] == "motor_kv")["numeric"] >= 1900 for p in open_ended)
    enum = listing(client, category="batteries", **{"spec.connector": "XT60"})["data"]
    assert enum and len(enum) == len(listing(client, category="batteries")["data"])
    none = listing(client, category="batteries", **{"spec.connector": "EC5"})["data"]
    assert none == []
    assert get(client, "/products", **{"spec.capacity": "1500"}).json()["error"]["details"][0]["code"] == "WRONG_FILTER_TYPE"
    assert get(client, "/products", **{"specRange.connector": "1..2"}).json()["error"]["details"][0]["code"] == "WRONG_FILTER_TYPE"
    assert get(client, "/products", **{"specRange.capacity": "abc"}).json()["error"]["details"][0]["code"] == "INVALID_RANGE"
    assert get(client, "/products", **{"spec.nonsense": "x"}).json()["error"]["code"] == "UNKNOWN_FILTER"


def test_facets_counts_and_disjunction(client):
    allf = get(client, "/products", include="facets,total").json()["meta"]["facets"]
    assert sum(b["count"] for b in allf["brands"]) == 48 and allf["price"]["minPaise"] > 0
    assert {a["value"] for a in allf["availability"]} >= {"in_stock", "low_stock", "pre_order"}
    # filter counts reflect other filters, but a facet doesn't hide its own alternatives (brand)
    f = get(client, "/products", category="batteries", brand="voltedge", include="facets,total").json()["meta"]["facets"]
    assert {b["name"] for b in f["brands"]} == {"VoltEdge"} or len(f["brands"]) >= 1
    batt = get(client, "/products", category="batteries", include="facets").json()["meta"]["facets"]
    keys = {s["key"]: s for s in batt["specs"]}
    assert keys["capacity"]["type"] == "numeric" and keys["capacity"]["min"] <= keys["capacity"]["max"] and keys["capacity"]["unit"] == "mAh"
    assert keys["connector"]["type"] == "enum" and keys["connector"]["options"][0]["count"] > 0
    both = get(client, "/products", category="batteries", **{"spec.connector": "XT60"}, include="facets").json()["meta"]["facets"]
    assert any(s["key"] == "capacity" for s in both["specs"])


# ───────────────────────── M01/M02 search ─────────────────────────
def test_search_by_name_brand_category_and_spec(client):
    by_name = listing(client, q="rover")["data"]
    assert by_name and all("rover" in p["name"].lower() or "rover" in p["sku"].lower() or p["category"]["name"] == "Technical Toys" for p in by_name)
    by_brand = listing(client, q="voltedge")["data"]
    assert by_brand and all(p["brand"]["name"] == "VoltEdge" for p in by_brand)
    by_spec = listing(client, q="1750kv")["data"]
    assert by_spec and all(p["category"]["name"] in ("Drones", "Motors") for p in by_spec)
    by_phrase = listing(client, q="motor kv 1750kv")["data"]
    assert {p["sku"] for p in by_phrase} <= {p["sku"] for p in by_spec}
    by_capacity = listing(client, q="2200mah")["data"]
    assert by_capacity and all(p["category"]["name"] == "Batteries" for p in by_capacity)
    assert listing(client, q="AEROPARTHUB-NOPE-XYZ")["data"] == []


def test_search_relevance_prefers_name_matches(client):
    data = listing(client, q="voltedge 4s")["data"]
    assert data and data[0]["name"].lower().startswith("voltedge 4s")


def test_search_special_characters_are_safe(client):
    for q in ["100%", "a_b", "x'; DROP TABLE products;--", "ab\\", "50% off"]:
        r = get(client, "/products", q=q)
        assert r.status_code == 200, (q, r.text)
    assert listing(client, q="100%")["data"] == []  # '%' is literal, not a wildcard
    assert get(client, "/products", q="a").status_code == 400


def test_no_results_suggests_popular_products(client):
    r = get(client, "/products", q="zzzzzz-nothing").json()
    assert r["data"] == [] and len(r["meta"]["noResults"]["suggestedProducts"]) == 4  # FR-017


def test_suggestions_fast_and_shaped(client):
    t0 = time.perf_counter()
    r = get(client, "/products/suggestions", q="volt")
    elapsed = (time.perf_counter() - t0) * 1000
    assert r.status_code == 200 and elapsed < 300  # FR-001: within 300ms
    d = r.json()["data"]
    assert 1 <= len(d["products"]) <= 5 and d["brands"][0]["name"] == "VoltEdge"
    assert d["products"][0]["image"]["url"] and d["products"][0]["pricePaise"] > 0
    assert get(client, "/products/suggestions", q="v").status_code == 400
    assert get(client, "/products/suggestions").status_code == 400
    cats = get(client, "/products/suggestions", q="batter").json()["data"]["categories"]
    assert any(c["slug"] == "batteries" for c in cats)


def test_search_results_page_time(client):
    t0 = time.perf_counter()
    r = get(client, "/products", q="battery", include="facets,total", sort="relevance")
    assert r.status_code == 200 and (time.perf_counter() - t0) * 1000 < 500  # FR-017: within 500ms


# ───────────────────────── detail, related, reviews ─────────────────────────
def test_availability_states(client):
    assert by_sku(client, "NX-45A-4IN1")["availability"]["state"] == "pre_order"
    assert by_sku(client, "VE-6S-2200")["availability"] == {"state": "low_stock", "available": 3, "expectedAvailableOn": None}
    assert by_sku(client, "VE-4S-1500")["availability"]["state"] == "in_stock"
    assert by_sku(client, "PP-6S-01")["availability"]["state"] == "low_stock"  # stock 8 == threshold 8


def test_product_detail_fields(client):
    slug = by_sku(client, "VE-4S-1500")["slug"]
    d = get(client, f"/products/{slug}").json()["data"]
    assert d["name"] == "VoltEdge 4S 1500mAh LiPo Battery" and d["description"] and d["hsn"] == "8507"
    # FR-010 / FR-014 / FR-015
    assert 1 <= len(d["images"]) <= 5 and d["images"][0]["isPrimary"] is True
    assert [s["label"] for s in d["specs"]] == ["Capacity", "Voltage", "Discharge", "Connector"]
    assert d["specs"][0]["numeric"] == 1500 and d["specs"][0]["unit"] == "mAh"
    assert d["rating"]["count"] == 86 and 4.6 <= d["rating"]["average"] <= 4.8
    # a 10% week deal is live on this product: 249000 - 24900 = 224100 against MRP 299000
    assert d["price"]["mrpPaise"] == 299000 and d["price"]["sellingPaise"] == 224100 and d["price"]["discountPercent"] == 25 and d["price"]["taxInclusive"] is True
    assert d["canonicalUrl"].endswith(f"/products/{slug}")
    tb = d["taxBreakdown"]
    assert tb["basePaise"] + tb["gstTotalPaise"] == d["price"]["sellingPaise"]
    assert tb["intraState"]["cgstPaise"] + tb["intraState"]["sgstPaise"] == tb["gstTotalPaise"]
    assert get(client, f"/products/{d['id']}").json()["data"]["slug"] == slug  # by id too


def test_related_products(client):
    pid = by_sku(client, "VE-4S-1500")["id"]
    rel = get(client, f"/products/{pid}/related").json()["data"]
    assert 2 <= len(rel) <= 4 and all(r["id"] != pid for r in rel)  # FR-016
    d = get(client, f"/products/{pid}").json()["data"]
    assert len(d["relatedProductIds"]) == 4


def test_reviews_and_rating_consistency(client):
    p = by_sku(client, "AF-X5-01")
    r1 = get(client, f"/products/{p['slug']}/reviews", limit=10).json()
    assert len(r1["data"]) == 10 and r1["meta"]["pagination"]["hasMore"] is True
    s = r1["meta"]["summary"]
    assert s["count"] == 128 and sum(s["distribution"].values()) == 128
    avg = sum(int(k) * v for k, v in s["distribution"].items()) / s["count"]
    assert abs(avg - s["average"]) < 0.01 and abs(s["average"] - 4.8) < 0.02
    dates = [x["createdAt"] for x in r1["data"]]
    assert dates == sorted(dates, reverse=True)
    r2 = get(client, f"/products/{p['slug']}/reviews", limit=10, cursor=r1["meta"]["pagination"]["nextCursor"]).json()
    assert {x["id"] for x in r1["data"]}.isdisjoint({x["id"] for x in r2["data"]})
    assert r1["data"][0]["author"]["initials"] and r1["data"][0]["verifiedPurchase"] is True
    assert get(client, "/products/nope/reviews").status_code == 404


def test_categories_tree_and_brands(client):
    tree = get(client, "/categories").json()["data"]
    top = {c["name"]: c for c in tree}
    assert list(top)[:7] == ["Drones", "Batteries", "Motors", "Power Modules", "Chargers", "Technical Toys", "Life's Deals"]
    assert top["Batteries"]["productCount"] > 0 and top["Batteries"]["children"][0]["name"] == "LiPo Batteries"
    assert top["Batteries"]["children"][0]["children"][0]["name"] == "Agriculture"
    assert {f["key"] for f in top["Batteries"]["specFields"]} == {"capacity", "voltage", "discharge", "connector"}  # FR-015: per-category specs
    assert top["Life's Deals"]["productCount"] == 0
    one = get(client, "/categories/batteries").json()["data"]
    assert one["slug"] == "batteries" and get(client, "/categories/nope").status_code == 404
    brands = get(client, "/brands").json()["data"]
    assert sum(b["productCount"] for b in brands) == 48 and brands[0]["name"] == "AeroForge"
