"""Server-side money maths (FR-038). Pure functions, integer paise only, no I/O — so they are exhaustively unit-tested.

Rules
- Unit prices already include any active deal. Prices are GST-inclusive unless configured otherwise (open decision).
- An order-level discount (coupon / offer) is spread over the eligible lines by largest remainder, so lines always add up.
- GST is computed per line on the discounted amount; intra-state supplies split into CGST + SGST (odd paisa goes to SGST),
  inter-state supplies are IGST. Freight is quoted GST-inclusive and taxed at its own rate.
- Invariant: total == sum(line payable) + shipping, and taxable + CGST + SGST + IGST == total (inclusive pricing).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal


def round_half_up(x: Decimal) -> int:
    return int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def allocate(total: int, weights: list[int]) -> list[int]:
    """Split `total` across `weights` proportionally using the largest-remainder method (sums exactly to total)."""
    s = sum(weights)
    if total <= 0 or s <= 0:
        return [0] * len(weights)
    shares = [total * w // s for w in weights]
    rems = sorted(range(len(weights)), key=lambda i: (-(total * weights[i] % s), i))
    for i in rems[: total - sum(shares)]:
        shares[i] += 1
    return shares


def percentage_discount(eligible_paise: int, percent: Decimal | float, cap_paise: int | None = None) -> int:
    d = int(Decimal(eligible_paise) * Decimal(str(percent)) // 100)
    return min(d, cap_paise) if cap_paise is not None else d


def amount_discount(eligible_paise: int, amount_paise: Decimal | float | int) -> int:
    return min(int(Decimal(str(amount_paise))), eligible_paise)


def split_tax(net_paise: int, rate_percent: float, inclusive: bool) -> tuple[int, int, int]:
    """Returns (taxable, tax, payable) for a net amount."""
    rate = Decimal(str(rate_percent))
    if inclusive:
        taxable = round_half_up(Decimal(net_paise) * 100 / (100 + rate))
        return taxable, net_paise - taxable, net_paise
    tax = round_half_up(Decimal(net_paise) * rate / 100)
    return net_paise, tax, net_paise + tax


def split_gst(tax_paise: int, intra_state: bool) -> tuple[int, int, int]:
    """(cgst, sgst, igst)"""
    if intra_state:
        cgst = tax_paise // 2
        return cgst, tax_paise - cgst, 0
    return 0, 0, tax_paise


@dataclass(frozen=True)
class PriceLineIn:
    key: str
    quantity: int
    unit_paise: int
    gst_rate_percent: float
    eligible_for_discount: bool = True


@dataclass
class PricedLine:
    key: str
    quantity: int
    unit_paise: int
    gst_rate_percent: float
    gross_paise: int  # unit * quantity, before the order-level discount
    discount_paise: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    line_paise: int  # payable for the line (discounted; + tax when prices are tax-exclusive)


@dataclass
class PricedCart:
    lines: list[PricedLine]
    subtotal_paise: int
    discount_paise: int
    shipping_paise: int
    shipping_taxable_paise: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    tax_paise: int
    total_paise: int
    intra_state: bool
    inclusive: bool = True
    breakup: dict = field(default_factory=dict)


def price_cart(
    lines: list[PriceLineIn],
    *,
    discount_paise: int = 0,
    intra_state: bool = True,
    inclusive: bool = True,
    shipping_paise: int = 0,
    shipping_gst_percent: float = 18.0,
) -> PricedCart:
    gross = [l.unit_paise * l.quantity for l in lines]
    eligible_weights = [g if l.eligible_for_discount else 0 for l, g in zip(lines, gross)]
    discount = max(0, min(discount_paise, sum(eligible_weights)))
    shares = allocate(discount, eligible_weights)
    out: list[PricedLine] = []
    for l, g, share in zip(lines, gross, shares):
        net = g - share
        taxable, tax, payable = split_tax(net, l.gst_rate_percent, inclusive)
        cgst, sgst, igst = split_gst(tax, intra_state)
        out.append(PricedLine(l.key, l.quantity, l.unit_paise, l.gst_rate_percent, g, share, taxable, cgst, sgst, igst, payable))
    ship_taxable, ship_tax, _ = split_tax(shipping_paise, shipping_gst_percent, True) if shipping_paise else (0, 0, 0)
    sc, ss, si = split_gst(ship_tax, intra_state)
    taxable = sum(l.taxable_paise for l in out) + ship_taxable
    cgst, sgst, igst = sum(l.cgst_paise for l in out) + sc, sum(l.sgst_paise for l in out) + ss, sum(l.igst_paise for l in out) + si
    total = sum(l.line_paise for l in out) + shipping_paise
    return PricedCart(
        lines=out, subtotal_paise=sum(gross), discount_paise=discount, shipping_paise=shipping_paise, shipping_taxable_paise=ship_taxable,
        taxable_paise=taxable, cgst_paise=cgst, sgst_paise=sgst, igst_paise=igst, tax_paise=cgst + sgst + igst, total_paise=total, intra_state=intra_state, inclusive=inclusive,
        breakup={"taxablePaise": taxable, "cgstPaise": cgst, "sgstPaise": sgst, "igstPaise": igst},
    )
