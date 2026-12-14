"""Homepage content (M01): hero, category tiles, today's/weekly deals, popular products, benefits, config."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from modules.catalogue import catalogue_repo as q
from modules.catalogue.catalogue_service import CatalogueService
from modules.catalogue.catalogue_dto import DealPublicOut
from modules.storefront.storefront_repo import StorefrontRepo
from modules.catalogue.catalogue_dto import StorefrontHomeOut
from modules.catalogue.catalogue_dto import StorefrontConfigOut

DEFAULT_BENEFITS = [
    {"icon": "truck", "title": "Fast Dispatch", "text": "Orders ship through DTDC with tracking shared at dispatch."},
    {"icon": "shield", "title": "Secure Payments", "text": "UPI, cards and netbanking via Razorpay."},
    {"icon": "refresh", "title": "Replacement Support", "text": "Eligible items can be reviewed for replacement within the window."},
    {"icon": "headset", "title": "Product Guidance", "text": "Ask our assistant or support team for help choosing parts."},
]


class StorefrontService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = StorefrontRepo(session)
        self.cfg = AppConfig.get()
        self.catalogue = CatalogueService(session)

    def _abs(self, url: str | None) -> str | None:
        if not url:
            return None
        return url if url.startswith(("http://", "https://")) else self.cfg.public_base_url.rstrip("/") + "/" + url.lstrip("/")

    # --- versioned content -------------------------------------------------------------------
    def active_content(self, type_: str) -> tuple[int, Any] | None:
        row = self.repo.active_version(type_)
        return (row.version, row.content) if row else None

    def _hero(self) -> tuple[int, dict]:
        found = self.active_content("hero")
        version, content = found if found else (0, {"sectionTemplate": "classic", "cards": []})
        cards = []
        for i, c in enumerate(sorted((c for c in content.get("cards", []) if c.get("enabled", True)), key=lambda c: c.get("sortOrder", 0))):
            card = dict(c)
            image = card.get("image")
            card["image"] = {"id": f"hero_{i}", "url": self._abs(image if "/" in str(image) else f"static/images/{image}"), "alt": card.get("headline", "")} if image else None
            card.setdefault("id", f"hrc_{i}")
            cards.append(card)
        return version, {"sectionTemplate": content.get("sectionTemplate", "classic"), "cards": cards}

    def _tiles(self) -> list[dict]:
        found = self.active_content("home_categories")
        if found:
            tiles = [t for t in found[1] if t.get("enabled", True)]
            tiles.sort(key=lambda t: t.get("sortOrder", 0))
            slugs = self.repo.visible_categories()
            out = []
            for t in tiles:
                cat = slugs.get(t.get("categoryId"))
                if not cat:
                    continue  # category was disabled/deleted after the tile was published
                out.append({
                    "id": t.get("id", t["categoryId"]), "categoryId": cat.id, "label": t.get("label") or cat.name,
                    "image": {"id": f"img_{cat.id}", "url": self._abs(t.get("imageUrl") or cat.image_url), "alt": cat.name},
                    "destination": {"type": "category", "value": cat.slug}, "enabled": True, "sortOrder": t.get("sortOrder", 0),
                })
            return out
        rows = self.repo.home_categories()
        return [
            {
                "id": f"hct_{r.id}", "categoryId": r.id, "label": r.name,
                "image": {"id": f"img_{r.id}", "url": self._abs(r.image_url), "alt": r.name} if r.image_url else None,
                "destination": {"type": "deals" if r.slug == "lifes-deals" else "category", "value": r.slug},
                "enabled": True, "sortOrder": r.sort_order,
            }
            for r in rows
        ]

    # --- deals ---------------------------------------------------------------------------------
    def _deal_blocks(self, placement: str) -> list[dict]:
        deals = self.repo.active_deals(datetime.now(timezone.utc), placement)
        rows = {r["id"]: r for r in q.rows_by_ids(self.s, [d.product_id for d in deals])}
        products = {p.id: p for p in self.catalogue.summaries(list(rows.values()))}
        out = []
        for d in deals:
            if d.product_id in products:
                out.append({
                    "deal": DealPublicOut(id=d.id, name=d.name, placement=d.placement, discount_type=d.discount_type, value=float(d.value), ends_at=d.ends_at),
                    "product": products[d.product_id],
                })
        return out

    def active_deals(self) -> list[DealPublicOut]:
        return [
            DealPublicOut(id=d.id, name=d.name, placement=d.placement, discount_type=d.discount_type, value=float(d.value), ends_at=d.ends_at)
            for d in self.repo.active_deals(datetime.now(timezone.utc))
        ]

    def popular(self, limit: int = 8):
        rows = q.list_products(self.s, q.ProductFilters(), "popularity", limit, 0)[:limit]
        return self.catalogue.summaries(rows)

    # --- composite -------------------------------------------------------------------------------
    def home(self) -> StorefrontHomeOut:
        version, hero = self._hero()
        todays = self._deal_blocks("todays_deal")
        benefits = self.repo.setting("benefits")
        return StorefrontHomeOut.of({
            "version": version,
            "serverTime": datetime.now(timezone.utc),
            "hero": hero,
            "categories": self._tiles(),
            "todaysDeal": todays[0] if todays else None,
            "weekDeals": self._deal_blocks("week_deal"),
            "popularProducts": self.popular(8),
            "benefits": benefits or DEFAULT_BENEFITS,
        })

    def config(self) -> StorefrontConfigOut:
        c = self.cfg
        return StorefrontConfigOut.of({
            "freeShippingThresholdPaise": c.free_shipping_threshold_paise,
            "replacementWindowDays": c.replacement_window_days,
            "supportEmail": c.support_email, "salesEmail": c.sales_email, "supportPhone": c.support_phone,
            "taxInclusivePrices": c.tax_inclusive_prices,
            "paymentMethods": ["upi", "card", "netbanking", "wallet"],
            "currency": "INR",
        })
