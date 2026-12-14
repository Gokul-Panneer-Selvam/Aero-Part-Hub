"""Pure unit tests (no database)."""
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from utils.exceptions import AppException
from utils.pagination_util import decode_cursor, encode_cursor, clamp_limit
from utils.permission_util import ALL_PERMISSIONS, permissions_for
from modules.catalogue.catalogue_admin_service import parse_if_match
from modules.catalogue.catalogue_service import badges_for, initials, price_out, tax_breakdown
from modules.catalogue.catalogue_specs_util import build_search_text, parse_numeric
from utils.id_util import new_id, slugify


@pytest.mark.parametrize("raw,expected", [("1500mAh", 1500), ("1,750KV", 1750), ("45A continuous", 45), ("249g", 249), ("31.4g", Decimal("31.4")), ("1–6S", 1), ("Beginner", None), ("", None)])
def test_parse_numeric(raw, expected):
    assert parse_numeric(raw) == expected


def test_search_text_contains_specs_and_brand():
    t = build_search_text(name="X", brand="VoltEdge", sku="VE-1", model_number="", mpn="", category_names=["Batteries"], specs=[("Motor KV", "1750KV")])
    assert "voltedge" in t and "batteries" in t and "motor kv 1750kv" in t


def test_cursor_roundtrip_and_invalid():
    assert decode_cursor(encode_cursor(75)) == 75
    assert decode_cursor(None) == 0
    for bad in ["abc", "e30", encode_cursor(1) + "x"]:
        with pytest.raises(AppException):
            decode_cursor(bad)
    assert clamp_limit(None) == 25 and clamp_limit(0) == 1 and clamp_limit(1000) == 100


def test_if_match_parsing():
    assert parse_if_match('"3"') == 3 and parse_if_match('W/"12"') == 12 and parse_if_match("7") == 7
    with pytest.raises(AppException) as e:
        parse_if_match(None)
    assert e.value.status == 428
    with pytest.raises(AppException) as e:
        parse_if_match("abc")
    assert e.value.status == 400


def test_tax_breakdown_inclusive_adds_up():
    t = tax_breakdown(249000, 18.0, True)
    assert t.base_paise + t.gst_total_paise == 249000
    assert t.intra_state["cgstPaise"] + t.intra_state["sgstPaise"] == t.gst_total_paise
    assert t.inter_state["igstPaise"] == t.gst_total_paise
    assert tax_breakdown(100, None, True) is None


def test_tax_breakdown_exclusive():
    t = tax_breakdown(100000, 18.0, False)
    assert t.base_paise == 100000 and t.gst_total_paise == 18000


def _row(**kw):
    base = dict(price_paise=1000, mrp_paise=1000, gst_rate_percent=Decimal("18"), deal_id=None, deal_name=None, deal_ends_at=None, best_seller=False, availability_state="in_stock")
    base.update(kw)
    return base


def test_price_out_discount_and_deal():
    p = price_out(_row(price_paise=1700, mrp_paise=2000), True)
    assert p.mrp_paise == 2000 and p.discount_percent == 15 and p.active_deal is None
    p = price_out(_row(deal_id="dl_1", deal_name="D", deal_ends_at=datetime.now(timezone.utc)), True)
    assert p.mrp_paise is None and p.active_deal.deal_id == "dl_1"


def test_badges_at_most_one_with_priority():
    assert badges_for(_row(best_seller=True, availability_state="pre_order", deal_id="d")) == ["best_seller"]
    assert badges_for(_row(availability_state="pre_order", deal_id="d")) == ["pre_order"]
    assert badges_for(_row(deal_id="d")) == ["deal"]
    assert badges_for(_row()) == []


def test_permissions_matrix():
    assert permissions_for(["owner_admin"]) == ALL_PERMISSIONS
    inv = permissions_for(["inventory_manager"])
    assert "catalog.read" in inv and "catalog.write" not in inv and "storefront.apply" in inv
    assert "catalog.read" not in permissions_for(["support"]) and "tickets.resolve" in permissions_for(["support"])
    assert permissions_for(["inventory_manager", "order_manager"]) >= {"catalog.read", "orders.manage"}  # union
    assert permissions_for(["nobody"]) == frozenset()  # default deny


def test_ids_and_slugs():
    assert new_id("product").startswith("prd_") and new_id("category").startswith("cat_")
    assert new_id("product") != new_id("product")
    assert slugify("VoltEdge 4S 1500mAh LiPo Battery") == "voltedge-4s-1500mah-lipo-battery"
    assert slugify("  Café & Co.  ") == "cafe-co"
    assert initials("Arjun M.") == "AM"
