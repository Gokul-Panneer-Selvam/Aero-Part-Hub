"""Bulk price tiers (FR-076): admin sets "N+ units → P% off"; the cart applies the best tier automatically for business buyers."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from utils.security_util import AdminContext
from schemas.catalogue_schema import Product
from schemas.b2b_schema import PriceTier
from modules.b2b.b2b_repo import B2BRepo
from modules.audit.audit_service import AuditService
from modules.checkout.checkout_pricing_service import round_half_up
from modules.b2b.b2b_exceptions import InvalidTiers
from utils.exceptions import ProductNotFound
from modules.b2b.b2b_dto import ProductTiersOut
from modules.b2b.b2b_dto import AdminGetTiersOut
from modules.b2b.b2b_dto import AdminPutTiersOut

MAX_TIERS = 10


def tier_unit_paise(selling_paise: int, percent: Decimal | float) -> int:
    return round_half_up(Decimal(selling_paise) * (Decimal(100) - Decimal(str(percent))) / Decimal(100))


def is_business(session: Session, customer_id: str | None, *, gstin_given: bool = False) -> bool:
    """Tiers apply to a tagged Business Buyer, or to a checkout with a valid GSTIN, or to everyone when the owner chose that."""
    if AppConfig.get().bulk_pricing_audience == "everyone":
        return True
    if gstin_given:
        return True
    if customer_id:
        return B2BRepo(session).customer_account_type(customer_id) == "b2b"
    return False


def tiers_by_product(session: Session, product_ids: list[str]) -> dict[str, list[tuple[int, Decimal]]]:
    out: dict[str, list[tuple[int, Decimal]]] = {}
    if not product_ids:
        return out
    for t in B2BRepo(session).tiers_for_products(product_ids):
        out.setdefault(t.product_id, []).append((t.min_quantity, t.discount_percent))
    return out


def best_tier(tiers: list[tuple[int, Decimal]], quantity: int) -> tuple[int, Decimal] | None:
    hit = None
    for min_qty, pct in tiers:
        if quantity >= min_qty:
            hit = (min_qty, pct)
    return hit


def price_line(selling_paise: int, current_paise: int, tiers: list[tuple[int, Decimal]], quantity: int) -> tuple[int, dict[str, Any] | None]:
    """(unit price, applied tier). A running deal wins when it is cheaper than the tier: prices never stack."""
    t = best_tier(tiers, quantity)
    if t is None:
        return current_paise, None
    unit = tier_unit_paise(selling_paise, t[1])
    if unit >= current_paise:
        return current_paise, None
    return unit, {"minQuantity": t[0], "discountPercent": float(t[1]), "unitPaise": unit, "savedPerUnitPaise": current_paise - unit}


def _view(rows: list[PriceTier], selling: int) -> list[dict[str, Any]]:
    return [{"minQuantity": t.min_quantity, "discountPercent": float(t.discount_percent), "unitPaise": tier_unit_paise(selling, t.discount_percent)} for t in rows]


def _rows(session: Session, product_id: str) -> list[PriceTier]:
    return B2BRepo(session).tiers_for_product(product_id)


class PublicTierService:
    def __init__(self, session: Session) -> None:
        self.s = session

    def for_product(self, id_or_slug: str, customer_id: str | None) -> ProductTiersOut:
        p = B2BRepo(self.s).find_product(id_or_slug)
        if p is None or p.publication != "on_sale":
            raise ProductNotFound("This product is not available.")
        eligible = is_business(self.s, customer_id)
        audience = AppConfig.get().bulk_pricing_audience
        tiers = _view(_rows(self.s, p.id), p.selling_paise) if eligible else []
        return ProductTiersOut.of(ProductTiersOut.of({"productId": p.id, "audience": audience, "eligible": eligible, "tiers": tiers, "requestQuote": True,
                "note": None if eligible else "Volume pricing is for Business Buyers. Add your GSTIN at checkout, or request a bulk quote."}))


class AdminTierService:
    def __init__(self, ctx: AdminContext) -> None:
        self.ctx = ctx
        self.s = ctx.uow.session
        self.audit = AuditService(self.s)
        self.repo = B2BRepo(self.s)

    def _product(self, product_id: str) -> Product:
        p = self.repo.get_product(product_id)
        if p is None:
            raise ProductNotFound()
        return p

    def get(self, product_id: str) -> AdminGetTiersOut:
        p = self._product(product_id)
        return AdminGetTiersOut.of(AdminGetTiersOut.of({"productId": p.id, "sellingPaise": p.selling_paise, "tiers": _view(_rows(self.s, p.id), p.selling_paise)}))

    def replace(self, product_id: str, tiers: list[dict[str, Any]]) -> AdminPutTiersOut:
        p = self._product(product_id)
        errs = []
        if len(tiers) > MAX_TIERS:
            errs.append({"field": "tiers", "code": "TOO_MANY", "message": f"At most {MAX_TIERS} tiers."})
        qtys = [t["min_quantity"] for t in tiers]
        if len(set(qtys)) != len(qtys):
            errs.append({"field": "tiers", "code": "DUPLICATE", "message": "Each minimum quantity can appear once."})
        ordered = sorted(tiers, key=lambda t: t["min_quantity"])
        for a, b in zip(ordered, ordered[1:]):
            if Decimal(str(b["discount_percent"])) <= Decimal(str(a["discount_percent"])):
                errs.append({"field": "tiers", "code": "NOT_INCREASING", "message": f"{b['min_quantity']}+ units must get a bigger discount than {a['min_quantity']}+ units."})
                break
        if errs:
            raise InvalidTiers(details=errs)
        before = [{"minQuantity": t.min_quantity, "discountPercent": float(t.discount_percent)} for t in _rows(self.s, p.id)]
        self.repo.replace_tiers(p.id, [PriceTier(id=new_id("price_tier"), product_id=p.id, min_quantity=t["min_quantity"], discount_percent=Decimal(str(t["discount_percent"]))) for t in ordered])
        after = [{"minQuantity": t["min_quantity"], "discountPercent": float(t["discount_percent"])} for t in ordered]
        self.audit.record(self.ctx, module="catalogue", action="price_tiers.replaced", entity_type="product", entity_id=p.id, entity_ref=p.sku, before={"tiers": before}, after={"tiers": after})
        return AdminPutTiersOut.of(AdminPutTiersOut.of(self.get(p.id)))
