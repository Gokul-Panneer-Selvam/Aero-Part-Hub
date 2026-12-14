"""Pure unit tests for the money maths and the shipping rate card (no database)."""
import random
from decimal import Decimal

import pytest

from modules.checkout.checkout_pricing_service import PriceLineIn, allocate, amount_discount, percentage_discount, price_cart, split_gst, split_tax
from clients.shipping_client import DEFAULT_SETTINGS, RateCardCarrier, ShippingSettingsService
from utils.exceptions import AppException


def test_allocate_sums_exactly_and_is_proportional():
    assert allocate(100, [1, 1, 1]) == [34, 33, 33]
    assert sum(allocate(1001, [333, 333, 334])) == 1001
    assert allocate(0, [5, 5]) == [0, 0] and allocate(50, [0, 0]) == [0, 0] and allocate(10, [0, 10]) == [0, 10]
    rnd = random.Random(1)
    for _ in range(300):
        w = [rnd.randint(0, 100000) for _ in range(rnd.randint(1, 8))]
        total = rnd.randint(0, sum(w))
        out = allocate(total, w)
        assert sum(out) == (total if sum(w) else 0) and all(o <= x + 1 for o, x in zip(out, w)) and all(o >= 0 for o in out)


def test_discount_helpers():
    assert percentage_discount(199999, 10) == 19999  # floors, never over-discounts
    assert percentage_discount(1000000, Decimal("12.5")) == 125000
    assert percentage_discount(1000000, 50, cap_paise=100000) == 100000
    assert amount_discount(30000, 50000) == 30000 and amount_discount(80000, Decimal("50000")) == 50000


@pytest.mark.parametrize(
    "net,rate,incl,expected",
    [
        (11800, 18, True, (10000, 1800, 11800)),
        (200000, 18, True, (169492, 30508, 200000)),  # 169491.53 rounds to 169492
        (10000, 18, False, (10000, 1800, 11800)),
        (999, 5, True, (951, 48, 999)),
        (0, 18, True, (0, 0, 0)),
        (12345, 0, True, (12345, 0, 12345)),
    ],
)
def test_split_tax(net, rate, incl, expected):
    assert split_tax(net, rate, incl) == expected


def test_split_gst_gives_the_odd_paisa_to_sgst():
    assert split_gst(30508, True) == (15254, 15254, 0)
    assert split_gst(915, True) == (457, 458, 0)
    assert split_gst(915, False) == (0, 0, 915)


def line(key, qty, unit, rate=18.0, eligible=True):
    return PriceLineIn(key, qty, unit, rate, eligible)


def test_known_cart_intra_state():
    p = price_cart([line("a", 1, 200000)], intra_state=True, shipping_paise=6000)
    assert (p.subtotal_paise, p.discount_paise, p.shipping_paise, p.total_paise) == (200000, 0, 6000, 206000)
    assert (p.taxable_paise, p.cgst_paise, p.sgst_paise, p.igst_paise, p.tax_paise) == (169492 + 5085, 15254 + 457, 15254 + 458, 0, 31423)
    assert p.taxable_paise + p.tax_paise == p.total_paise


def test_known_cart_inter_state_is_all_igst():
    p = price_cart([line("a", 1, 200000)], intra_state=False, shipping_paise=6000)
    assert p.cgst_paise == p.sgst_paise == 0 and p.igst_paise == 31423 and p.total_paise == 206000


def test_discount_is_spread_over_eligible_lines_only():
    p = price_cart([line("a", 1, 100000), line("b", 1, 100000, eligible=False), line("c", 2, 50000)], discount_paise=20000, intra_state=True)
    by = {l.key: l for l in p.lines}
    assert by["b"].discount_paise == 0 and by["a"].discount_paise + by["c"].discount_paise == 20000 and by["a"].discount_paise == by["c"].discount_paise == 10000
    assert p.discount_paise == 20000 and p.total_paise == 300000 - 20000
    assert price_cart([line("a", 1, 1000)], discount_paise=99999).discount_paise == 1000  # clamped to what is eligible
    assert price_cart([line("a", 1, 1000, eligible=False)], discount_paise=500).discount_paise == 0


def test_tax_exclusive_prices_add_gst_on_top():
    p = price_cart([line("a", 1, 10000)], inclusive=False, intra_state=True)
    assert (p.taxable_paise, p.tax_paise, p.total_paise) == (10000, 1800, 11800) and p.lines[0].line_paise == 11800


def test_free_shipping_adds_no_tax():
    p = price_cart([line("a", 1, 100000)], shipping_paise=0)
    assert p.shipping_paise == 0 and p.shipping_taxable_paise == 0 and p.total_paise == 100000


def test_random_carts_always_reconcile():
    """FR-038: 'total matches sum of components' for any cart, discount, rate mix and supply type."""
    rnd = random.Random(42)
    for i in range(1500):
        n = rnd.randint(1, 6)
        lines = [line(f"l{j}", rnd.randint(1, 9), rnd.randint(1, 5_000_000), rnd.choice([0, 5, 12, 18, 28]), rnd.random() > 0.3) for j in range(n)]
        gross = sum(l.quantity * l.unit_paise for l in lines)
        incl = rnd.random() > 0.2
        p = price_cart(lines, discount_paise=rnd.randint(0, gross), intra_state=rnd.random() > 0.5, inclusive=incl, shipping_paise=rnd.choice([0, 6000, 9000, 24001]))
        assert sum(l.discount_paise for l in p.lines) == p.discount_paise
        assert sum(l.line_paise for l in p.lines) + p.shipping_paise == p.total_paise
        assert p.cgst_paise + p.sgst_paise + p.igst_paise == p.tax_paise
        if p.intra_state:  # each line (and freight) gives its odd paisa to SGST, so SGST can lead CGST by at most one paisa per line
            assert 0 <= p.sgst_paise - p.cgst_paise <= len(lines) + 1 and p.igst_paise == 0
        else:
            assert p.cgst_paise == p.sgst_paise == 0
        if incl:
            assert p.taxable_paise + p.tax_paise == p.total_paise
        for l in p.lines:
            assert l.taxable_paise + l.cgst_paise + l.sgst_paise + l.igst_paise == (l.line_paise if incl else l.line_paise)
            assert l.gross_paise - l.discount_paise == (l.line_paise if incl else l.taxable_paise)


# ───────────── shipping rate card ─────────────
def carrier(**over):
    return RateCardCarrier({**DEFAULT_SETTINGS, **over})


def test_rate_card_slabs_and_overweight():
    c = carrier()
    q = lambda w, sub=0: c.quote(weight_grams=w, postal_code="560038", subtotal_paise=sub)
    assert [q(w).paise for w in (1, 500, 501, 1000, 2000, 5000)] == [6000, 6000, 9000, 9000, 14000, 24000]
    assert q(5001).paise == 24000 + 4000 and q(7500).paise == 24000 + 3 * 4000 and q(0).paise == 6000
    assert q(300).serviceable and (q(300).eta_min, q(300).eta_max) == (3, 7) and not q(300).free


def test_free_shipping_threshold_is_configurable():
    assert carrier().quote(weight_grams=900, postal_code="560038", subtotal_paise=500000).free
    assert not carrier().quote(weight_grams=900, postal_code="560038", subtotal_paise=499999).free
    assert not carrier(freeShippingThresholdPaise=0).quote(weight_grams=900, postal_code="560038", subtotal_paise=10**9).free  # 0 disables it
    assert carrier(freeShippingThresholdPaise=100000).quote(weight_grams=900, postal_code="560038", subtotal_paise=100000).paise == 0


def test_serviceability_rules():
    c = carrier(unserviceablePincodePrefixes=["7440", "19"])
    assert c.check_serviceability("560038").serviceable
    for pin, reason in (("12345", "INVALID_PINCODE"), ("abcdef", "INVALID_PINCODE"), ("074400", "INVALID_PINCODE"), ("744001", "NOT_SERVICEABLE"), ("190001", "NOT_SERVICEABLE")):
        r = c.check_serviceability(pin)
        assert not r.serviceable and r.reason == reason
    assert not c.quote(weight_grams=100, postal_code="190001", subtotal_paise=0).serviceable


def test_shipping_settings_validation():
    ok = ShippingSettingsService.validate({"freeShippingThresholdPaise": 0, "slabs": [{"upToGrams": 100, "paise": 0}], "etaDays": {"min": 1, "max": 1}})
    assert ok["freeShippingThresholdPaise"] == 0 and ok["extraPerKgPaise"] == 4000
    bad = [
        {"freeShippingThresholdPaise": -1}, {"freeShippingThresholdPaise": "x"}, {"slabs": []}, {"slabs": [{"upToGrams": 500, "paise": 1}, {"upToGrams": 400, "paise": 2}]},
        {"slabs": [{"upToGrams": 500, "paise": -1}]}, {"extraPerKgPaise": -5}, {"etaDays": {"min": 5, "max": 2}}, {"etaDays": {"min": 0, "max": 2}}, {"defaultWeightGrams": 0},
        {"unserviceablePincodePrefixes": ["abc"]}, {"unserviceablePincodePrefixes": "56"},
    ]
    for b in bad:
        with pytest.raises(AppException) as e:
            ShippingSettingsService.validate(b)
        assert e.value.status == 422 and e.value.code == "INVALID_SHIPPING_SETTINGS"
