"""Public (storefront) catalogue reads: listing, search, detail, categories, brands, navigation, reviews."""
from __future__ import annotations

import logging
from dataclasses import replace
from typing import Any

from sqlalchemy.orm import Session

from clients.bedrock_client import BedrockClientFactory
from clients.storage_client import asset_url
from config import AppConfig
from utils.pagination_util import clamp_limit, decode_cursor, page_info
from modules.catalogue import catalogue_repo as q
from modules.compliance.compliance_dgca_service import block_for as dgca_block
from modules.catalogue.catalogue_dto import AvailabilityOut, BrandOut, BrandRefOut, CategoryOut, CategoryRefOut, MediaRefOut, PriceOut, ProductDetailOut, ProductSummaryOut, RatingOut, ReviewOut, SpecFieldOut, SpecValueOut, TaxBreakdownOut, ActiveDealOut
from modules.catalogue.catalogue_exceptions import CategoryRecordNotFound, InvalidSort
from utils.exceptions import ProductNotFound
from modules.catalogue.catalogue_dto import CatalogueListProductsOut
from modules.catalogue.catalogue_dto import SuggestionsOut
from clients.storage_client import get_storage
from modules.catalogue.catalogue_dto import ProductReviewsOut, ReviewMediaOut


# ───────────── pure helpers (unit-tested) ─────────────
def price_out(row: dict, tax_inclusive: bool) -> PriceOut:
    price, mrp = int(row["price_paise"]), int(row["mrp_paise"])
    rate = float(row["gst_rate_percent"]) if row.get("gst_rate_percent") is not None else None
    deal = None
    if row.get("deal_id"):
        deal = ActiveDealOut(deal_id=row["deal_id"], name=row["deal_name"], ends_at=row["deal_ends_at"])
    discount = round((mrp - price) * 100 / mrp) if mrp > price and mrp > 0 else None
    return PriceOut(
        selling_paise=price,
        mrp_paise=mrp if mrp > price else None,
        discount_percent=discount,
        tax_inclusive=tax_inclusive,
        gst_rate_percent=rate,
        active_deal=deal,
    )


def badges_for(row: dict) -> list[str]:
    """FR-004: at most one badge per card. Priority: best seller > pre-order > deal."""
    if row["best_seller"]:
        return ["best_seller"]
    if row["availability_state"] == "pre_order":
        return ["pre_order"]
    if row.get("deal_id"):
        return ["deal"]
    return []


def tax_breakdown(price_paise: int, rate: float | None, inclusive: bool) -> TaxBreakdownOut | None:
    if rate is None:
        return None
    if inclusive:
        base = round(price_paise * 100 / (100 + rate))
        gst = price_paise - base
    else:
        base = price_paise
        gst = round(price_paise * rate / 100)
    cgst = gst // 2
    return TaxBreakdownOut(
        base_paise=base,
        gst_total_paise=gst,
        intra_state={"cgstPaise": cgst, "sgstPaise": gst - cgst},
        inter_state={"igstPaise": gst},
    )


def initials(name: str) -> str:
    parts = [p for p in name.replace(".", " ").split() if p]
    return "".join(p[0].upper() for p in parts[:2]) or "?"


# ───────────── service ─────────────
class CatalogueService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.cfg = AppConfig.get()

    # --- hydration ----------------------------------------------------------------------
    def _category_names(self) -> dict[str, dict]:
        return q.category_names(self.s)

    def _path_names(self, cats: dict[str, dict], category_id: str) -> list[str]:
        path = cats[category_id]["path"].strip("/").split("/")
        return [cats[c]["name"] for c in path if c in cats]

    def _images(self, ids: list[str], only_primary: bool) -> dict[str, list[MediaRefOut]]:
        if not ids:
            return {}
        rows = q.images_for(self.s, ids)
        out: dict[str, list[MediaRefOut]] = {}
        for r in rows:
            lst = out.setdefault(r.product_id, [])
            if only_primary and lst:
                continue
            lst.append(MediaRefOut(id=r.id, url=self._abs(r.url), alt=r.alt, is_primary=r.is_primary, sort_order=r.sort_order))
        return out

    def _specs(self, ids: list[str], limit: int | None) -> dict[str, list[SpecValueOut]]:
        if not ids:
            return {}
        rows = q.specs_for(self.s, ids)
        out: dict[str, list[SpecValueOut]] = {}
        for r in rows:
            lst = out.setdefault(r.product_id, [])
            if limit is not None and len(lst) >= limit:
                continue
            lst.append(SpecValueOut(key=r.spec_key, label=r.label, value=r.value_text, numeric=float(r.value_numeric) if r.value_numeric is not None else None, unit=r.unit))
        return out

    def _abs(self, url: str) -> str:
        return asset_url(url) or url  # object key -> CDN URL; legacy `static/...` path -> this API; full URL unchanged

    def summaries(self, rows: list[dict]) -> list[ProductSummaryOut]:
        ids = [r["id"] for r in rows]
        cats = self._category_names()
        images = self._images(ids, only_primary=True)
        specs = self._specs(ids, limit=3)
        out = []
        for r in rows:
            out.append(
                ProductSummaryOut(
                    id=r["id"], slug=r["slug"], sku=r["sku"], name=r["name"],
                    brand=BrandRefOut(id=r["brand_id"], name=r["brand_name"]),
                    category=CategoryRefOut(id=r["category_id"], name=r["category_name"], slug=r["category_slug"], path=self._path_names(cats, r["category_id"])),
                    primary_image=(images.get(r["id"]) or [None])[0],
                    price=price_out(r, self.cfg.tax_inclusive_prices),
                    rating=RatingOut(average=float(r["rating_avg"]), count=r["rating_count"]),
                    availability=AvailabilityOut(state=r["availability_state"], available=max(r["available"], 0), expected_available_on=r["pre_order_expected_on"] if r["availability_state"] == "pre_order" else None),
                    badges=badges_for(r),
                    spec_highlights=specs.get(r["id"], []),
                )
            )
        return out

    # --- listing / search ------------------------------------------------------------------
    def list_products(self, params: dict[str, list[str]]) -> CatalogueListProductsOut:
        filters = q.parse_filters(self.s, params)
        sort = (params.get("sort") or ["relevance"])[-1]
        if sort not in {"relevance", *q.SORT_NAMES}:
            raise InvalidSort(f"sort must be one of: relevance, {', '.join(q.SORT_NAMES)}.")
        limit = clamp_limit(int((params.get("limit") or ["25"])[-1]) if (params.get("limit") or [""])[-1].lstrip("-").isdigit() else None)
        offset = decode_cursor((params.get("cursor") or [None])[-1])
        include = {x.strip() for v in params.get("include", []) for x in v.split(",")}
        rows = q.list_products(self.s, filters, sort, limit, offset)
        active_filters = filters
        if not rows and offset == 0 and filters.q and self.cfg.knowledge_indexer.lower() == "pgvector":
            try:
                vec = BedrockClientFactory.create().embed(filters.q, dimensions=self.cfg.bedrock_embed_dimensions)
                sem_ids = q.semantic_product_ids(self.s, vec, limit=limit + 1, max_distance=self.cfg.bedrock_search_max_distance)
            except Exception:  # noqa: BLE001 - fall back cleanly to empty/popular results if Bedrock is unavailable
                logging.getLogger("aeroparthub.catalogue").warning("Semantic product search failed; falling back to keyword results", exc_info=True)
                sem_ids = []
            if sem_ids:
                active_filters = replace(filters, q=None, ids=sem_ids)
                rows = q.list_products(self.s, active_filters, sort, limit, offset)
                if sort == "relevance":
                    rank = {pid: i for i, pid in enumerate(sem_ids)}
                    rows.sort(key=lambda r: rank.get(r["id"], len(rank)))
        fetched = len(rows)
        total = q.count_products(self.s, active_filters) if "total" in include else None
        result: dict[str, Any] = {
            "data": self.summaries(rows[:limit]),
            "page": page_info(limit, offset, fetched, total),
        }
        if "facets" in include:
            result["facets"] = q.facets(self.s, active_filters)
        if not result["data"] and offset == 0 and filters.q:
            # FR-017: 'no results' state suggests popular products
            popular = q.list_products(self.s, q.ProductFilters(), "popularity", 4, 0)[:4]
            result["noResults"] = {"query": filters.q, "suggestedProducts": self.summaries(popular)}
        return CatalogueListProductsOut.of(result)

    def suggestions(self, text_q: str) -> SuggestionsOut:
        raw = q.suggest(self.s, text_q)
        ids = [p["id"] for p in raw["products"]]
        images = self._images(ids, only_primary=True)
        return SuggestionsOut.of({
            "products": [
                {
                    "id": p["id"], "slug": p["slug"], "name": p["name"], "brand": p["brand_name"], "category": p["category_name"],
                    "pricePaise": int(p["price_paise"]), "availability": p["availability_state"],
                    "image": (images.get(p["id"]) or [None])[0],
                }
                for p in raw["products"]
            ],
            "categories": raw["categories"],
            "brands": raw["brands"],
        })

    # --- detail ----------------------------------------------------------------------------
    def resolve_redirect(self, key: str) -> str | None:
        return q.slug_redirect(self.s, key)

    def detail(self, key: str) -> ProductDetailOut:
        row = q.fetch_row(self.s, key, public=True)
        if not row:
            raise ProductNotFound()
        return self.detail_from_row(row)

    def detail_or_redirect(self, key: str) -> ProductDetailOut | str:
        """The product, or the current slug when `key` is a retired one (the caller redirects to it). Unknown keys raise ProductNotFound."""
        row = q.fetch_row(self.s, key, public=True)
        if row:
            return self.detail_from_row(row)
        current = self.resolve_redirect(key)
        if current:
            return current
        raise ProductNotFound()

    def detail_from_row(self, row: dict) -> ProductDetailOut:
        summary = self.summaries([row])[0]
        pid = row["id"]
        images = self._images([pid], only_primary=False).get(pid, [])
        specs = self._specs([pid], limit=None).get(pid, [])
        extra = q.product_extra(self.s, pid)
        related = q.related_ids(self.s, pid)
        return ProductDetailOut(
            **summary.model_dump(),
            description=extra.description, use_case=extra.use_case, model_number=extra.model_number, mpn=extra.mpn,
            images=images, specs=specs, compliance_notes=extra.compliance_notes, dgca=dgca_block(self.s, row["category_path"], extra.compliance_notes), hsn=extra.hsn,
            replacement_window_days=extra.replacement_window_days,
            tax_breakdown=tax_breakdown(int(row["price_paise"]), float(row["gst_rate_percent"]) if row["gst_rate_percent"] is not None else None, self.cfg.tax_inclusive_prices),
            related_product_ids=related,
            canonical_url=f"{self.cfg.store_base_url.rstrip('/')}/products/{row['slug']}",
        )

    def related(self, key: str, target: int = 4) -> list[ProductSummaryOut]:
        row = q.fetch_row(self.s, key, public=True)
        if not row:
            raise ProductNotFound()
        explicit = q.related_ids(self.s, row["id"])
        rows = [r for r in q.rows_by_ids(self.s, explicit) if r["id"] != row["id"]][:target]
        if len(rows) < target:  # fill with popular products from the same category tree
            f = q.ProductFilters(categories=[row["category_slug"]])
            have = {r["id"] for r in rows} | {row["id"]}
            for cand in q.list_products(self.s, f, "popularity", target + 4, 0):
                if cand["id"] not in have and len(rows) < target:
                    rows.append(cand)
        return self.summaries(rows)

    def reviews(self, key: str, params: dict[str, list[str]]) -> ProductReviewsOut:
        row = q.fetch_row(self.s, key, public=True)
        if not row:
            raise ProductNotFound()
        limit = clamp_limit(int(params["limit"][-1]) if params.get("limit") and params["limit"][-1].isdigit() else None)
        offset = decode_cursor((params.get("cursor") or [None])[-1])
        rows = q.published_reviews(self.s, row["id"], limit, offset)
        media = q.review_media_by_review(self.s, [r.id for r in rows[:limit]])
        data = [
            ReviewOut(media=[ReviewMediaOut(id=m.id, kind=m.kind, content_type=m.content_type, url=get_storage().public_url(m.storage_key)) for m in media.get(r.id, [])], id=r.id, author={"displayName": r.author_name, "initials": initials(r.author_name)}, rating=r.rating, title=r.title, body=r.body, verified_purchase=r.verified_purchase, created_at=r.created_at)
            for r in rows[:limit]
        ]
        dist = q.rating_distribution(self.s, row["id"])
        return ProductReviewsOut.of({
            "data": data,
            "page": page_info(limit, offset, len(rows)),
            "summary": {"average": float(row["rating_avg"]), "count": row["rating_count"], "distribution": {str(i): dist.get(i, 0) for i in range(5, 0, -1)}},
        })

    # --- categories / brands / navigation ------------------------------------------------------
    def categories_tree(self, include_hidden: bool = False, with_counts: bool = True) -> list[CategoryOut]:
        rows = q.category_rows(self.s, include_hidden)
        counts = q.category_product_counts(self.s) if with_counts else {}
        fields: dict[str, list[SpecFieldOut]] = {
            cid: [SpecFieldOut(id=f.id, key=f.key, label=f.label, type=f.type, unit=f.unit, required=f.required, filterable=f.filterable, sort_order=f.sort_order) for f in fs]
            for cid, fs in q.spec_fields_by_category(self.s).items()
        }
        nodes = {
            r.id: CategoryOut(
                id=r.id, name=r.name, slug=r.slug, description=r.description, parent_id=r.parent_id, sort_order=r.sort_order, enabled=r.enabled,
                show_on_home=r.show_on_home, version=r.version if include_hidden else None,
                image=MediaRefOut(id=f"img_{r.id}", url=self._abs(r.image_url), alt=r.name) if r.image_url else None,
                spec_fields=fields.get(r.id, []), product_count=counts.get(r.id) if with_counts else None,
            )
            for r in rows
        }
        roots: list[CategoryOut] = []
        for r in rows:
            node = nodes[r.id]
            if r.parent_id and r.parent_id in nodes:
                nodes[r.parent_id].children.append(node)
            elif not r.parent_id:
                roots.append(node)
        return roots

    def category(self, key: str) -> CategoryOut:
        def find(nodes: list[CategoryOut]) -> CategoryOut | None:
            for n in nodes:
                if n.id == key or n.slug == key:
                    return n
                hit = find(n.children)
                if hit:
                    return hit
            return None

        hit = find(self.categories_tree())
        if not hit:
            raise CategoryRecordNotFound()
        return hit

    def brands(self, include_disabled: bool = False) -> list[BrandOut]:
        rows = q.brands_with_counts(self.s, include_disabled)
        return [BrandOut(id=r.id, name=r.name, slug=r.slug, enabled=r.enabled, product_count=r.n, updated_at=r.updated_at, version=r.version if include_disabled else None) for r in rows]

    def navigation(self) -> list[dict]:
        tree = self.categories_tree(with_counts=False)
        out = []
        for top in tree:
            subs = []
            for group in top.children:
                if group.children:
                    subs += [{"group": group.name, "label": leaf.name, "slug": leaf.slug} for leaf in group.children]
                else:
                    subs.append({"group": group.name, "label": group.name, "slug": group.slug})
            out.append({"name": top.name, "slug": top.slug, "image": top.image, "subcategories": subs})
        return out
