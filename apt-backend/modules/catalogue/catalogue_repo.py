"""Product listing, search and facets (ORM).

Everything is built on one `priced` CTE (`priced_cte`) that derives the effective price (best active deal), availability and
popularity once, so filters, sorting and facets all reference the same columns. All user values are bound parameters.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import BigInteger, CTE, Float, and_, case, cast, delete, exists, func, literal, or_, select, true, update
from sqlalchemy.orm import Session, aliased

from schemas.commerce_schema import Order, OrderLine
from schemas.inventory_schema import ProductImport
from schemas.catalogue_schema import Brand, Category, CategorySpecField, Deal, InventoryLevel, MediaAsset, Product, ProductImage, ReviewMedia, ProductRelated, ProductSalesStat, ProductSlugHistory, ProductSpec, Review, StockLedger
from schemas.support_schema import KnowledgeItem
from modules.catalogue.catalogue_exceptions import InvalidAvailability, InvalidPriceRange, QueryTooShort, UnknownFilter


def priced_cte(public: bool = True) -> CTE:
    """Products with brand/category, stock, best active deal and the derived `price_paise`, `availability_state`, `popularity_score`.

    `public=True` keeps only on-sale products whose brand is enabled and category visible; `public=False` is the admin view of everything."""
    deal_discount = case(
        (Deal.discount_type == "percentage", cast(func.floor(Product.selling_paise * Deal.value / 100), BigInteger)),
        else_=func.least(cast(Deal.value, BigInteger), Product.selling_paise),
    ).label("discount_paise")
    best_deal = (
        select(Deal.id.label("id"), Deal.name.label("name"), Deal.ends_at.label("ends_at"), deal_discount)
        .where(Deal.product_id == Product.id, Deal.active, func.now().between(Deal.starts_at, Deal.ends_at))
        .correlate(Product).order_by(deal_discount.desc(), Deal.ends_at.asc()).limit(1).lateral("d")
    )
    brand_on = and_(Brand.id == Product.brand_id, Brand.enabled) if public else Brand.id == Product.brand_id
    category_on = and_(Category.id == Product.category_id, Category.visible) if public else Category.id == Product.category_id
    inner = (
        select(
            Product.id, Product.slug, Product.sku, Product.name, Product.brand_id, Brand.name.label("brand_name"), Brand.slug.label("brand_slug"),
            Product.category_id, Category.name.label("category_name"), Category.slug.label("category_slug"), Category.path.label("category_path"),
            Product.selling_paise, Product.mrp_paise, Product.gst_rate_percent, Product.best_seller, Product.pre_order, Product.pre_order_expected_on,
            Product.published_at, Product.rating_avg, Product.rating_count, Product.search_text, Product.popular_rank_override, Product.publication,
            func.coalesce(ProductSalesStat.units_30d, 0).label("units_30d"),
            (func.coalesce(InventoryLevel.on_hand, 0) - func.coalesce(InventoryLevel.reserved, 0)).label("available"),
            func.coalesce(InventoryLevel.threshold, 0).label("threshold"),
            best_deal.c.id.label("deal_id"), best_deal.c.name.label("deal_name"), best_deal.c.ends_at.label("deal_ends_at"),
            func.coalesce(best_deal.c.discount_paise, 0).label("deal_discount_paise"),
        )
        .select_from(Product).join(Brand, brand_on).join(Category, category_on)
        .outerjoin(InventoryLevel, InventoryLevel.product_id == Product.id).outerjoin(ProductSalesStat, ProductSalesStat.product_id == Product.id)
        .outerjoin(best_deal, true())
    )
    if public:
        inner = inner.where(Product.publication == "on_sale")
    x = inner.subquery("x")
    return select(
        x,
        func.greatest(x.c.selling_paise - x.c.deal_discount_paise, 0).label("price_paise"),
        case((and_(x.c.pre_order, x.c.available <= 0), "pre_order"), (x.c.available <= 0, "out_of_stock"), (x.c.available <= x.c.threshold, "low_stock"), else_="in_stock").label("availability_state"),
        case((x.c.popular_rank_override.is_not(None), 1000000000 - x.c.popular_rank_override), else_=x.c.units_30d).label("popularity_score"),
    ).cte("priced")


def _sort_orders(c) -> dict[str, tuple]:
    return {
        "popularity": (c.popularity_score.desc(), c.id.asc()),
        "price_asc": (c.price_paise.asc(), c.id.asc()),
        "price_desc": (c.price_paise.desc(), c.id.asc()),
        "newest": (c.published_at.desc().nulls_last(), c.id.asc()),
        "rating": (c.rating_avg.desc(), c.rating_count.desc(), c.id.asc()),
    }


SORT_NAMES = ("popularity", "price_asc", "price_desc", "newest", "rating")


def _relevance_order(c, q: dict[str, str]) -> tuple:
    name, brand = func.lower(c.name), func.lower(c.brand_name)
    rank = case(
        (name == q["exact"], 0), (name.like(q["prefix"], escape="\\"), 1), (name.like(q["contains"], escape="\\"), 2), (brand.like(q["contains"], escape="\\"), 3), else_=4,
    )
    return (rank.asc(), c.popularity_score.desc(), c.id.asc())


KNOWN_PARAMS = {
    "q", "category", "subcategory", "brand", "availability", "minPricePaise", "maxPricePaise", "deal",
    "sort", "include", "limit", "cursor",
}
VALID_AVAILABILITY = {"in_stock", "low_stock", "out_of_stock", "pre_order"}


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@dataclass
class ProductFilters:
    q: str | None = None
    categories: list[str] = field(default_factory=list)
    subcategories: list[str] = field(default_factory=list)
    brands: list[str] = field(default_factory=list)
    availability: list[str] = field(default_factory=list)
    min_price: int | None = None
    max_price: int | None = None
    deal_only: bool = False
    spec_enum: dict[str, list[str]] = field(default_factory=dict)
    spec_range: dict[str, tuple[float | None, float | None]] = field(default_factory=dict)
    ids: list[str] | None = None


class FilterSet:
    """Named conditions on the `priced` CTE, so a facet can leave out its own filter (disjunctive facets)."""

    def __init__(self, priced: CTE) -> None:
        self.priced = priced
        self.preds: dict[str, Any] = {}
        self.relevance: dict[str, str] | None = None  # set when a text query is present

    def where(self, exclude: set[str] | None = None) -> list:
        return [clause for name, clause in self.preds.items() if not exclude or not any(name == e or name.startswith(e + ":") for e in exclude)]

    def order(self, sort: str) -> tuple:
        c = self.priced.c
        if sort == "relevance":
            return _relevance_order(c, self.relevance) if self.relevance else _sort_orders(c)["popularity"]
        return _sort_orders(c)[sort]


def resolve_category_prefixes(session: Session, slugs: list[str]) -> list[str]:
    if not slugs:
        return []
    rows = session.execute(select(Category.slug, Category.path).where(or_(Category.slug.in_(slugs), Category.id.in_(slugs)))).all()
    # Accept ids too (they appear in path); unknown values simply match nothing.
    prefixes = [r.path for r in rows]
    if not prefixes and slugs:
        prefixes = ["/__none__/"]
    return prefixes


def load_spec_catalog(session: Session) -> dict[str, dict]:
    rows = session.execute(
        select(CategorySpecField.key, func.min(CategorySpecField.type).label("type"), func.bool_or(CategorySpecField.filterable).label("filterable")).group_by(CategorySpecField.key)
    ).all()
    return {r.key: {"type": r.type, "filterable": r.filterable} for r in rows}


def build_filters(session: Session, f: ProductFilters, public: bool = True) -> FilterSet:
    priced = priced_cte(public)
    c = priced.c
    fs = FilterSet(priced)
    if f.ids is not None:
        fs.preds["ids"] = c.id.in_(f.ids)
    if f.q:
        tokens = [t for t in re.split(r"\s+", f.q.strip().lower()) if t][:8]
        for i, tok in enumerate(tokens):
            fs.preds[f"q:{i}"] = c.search_text.ilike(f"%{_escape_like(tok)}%", escape="\\")
        whole = _escape_like(f.q.strip().lower())
        fs.relevance = {"exact": f.q.strip().lower(), "prefix": f"{whole}%", "contains": f"%{whole}%"}
    for name, slugs in (("category", f.categories), ("subcategory", f.subcategories)):
        if slugs:
            fs.preds[name] = or_(*[c.category_path.like(pre + "%") for pre in resolve_category_prefixes(session, slugs)])
    if f.brands:
        fs.preds["brand"] = or_(c.brand_id.in_(f.brands), c.brand_slug.in_(f.brands))
    if f.availability:
        fs.preds["availability"] = c.availability_state.in_(f.availability)
    if f.min_price is not None:
        fs.preds["price:min"] = c.price_paise >= f.min_price
    if f.max_price is not None:
        fs.preds["price:max"] = c.price_paise <= f.max_price
    if f.deal_only:
        fs.preds["deal"] = c.deal_id.is_not(None)
    for key, values in f.spec_enum.items():
        fs.preds[f"spec:{key}"] = exists().where(ProductSpec.product_id == c.id, ProductSpec.spec_key == key, ProductSpec.value_text.in_(values))
    for key, (lo, hi) in f.spec_range.items():
        conds = [ProductSpec.product_id == c.id, ProductSpec.spec_key == key]
        if lo is not None:
            conds.append(ProductSpec.value_numeric >= lo)
        if hi is not None:
            conds.append(ProductSpec.value_numeric <= hi)
        fs.preds[f"spec:r{key}"] = exists().where(*conds)
    return fs


def parse_filters(session: Session, params: dict[str, list[str]]) -> ProductFilters:
    """Strict parsing of query params: unknown keys -> 400 unknown_filter."""
    catalog = load_spec_catalog(session)
    f = ProductFilters()
    details: list[dict] = []
    for key, values in params.items():
        if key in KNOWN_PARAMS:
            continue
        if key.startswith("spec.") or key.startswith("specRange."):
            kind, _, spec_key = key.partition(".")
            info = catalog.get(spec_key)
            if not info or not info["filterable"]:
                details.append({"field": key, "code": "UNKNOWN_FILTER", "message": f"'{spec_key}' is not a filterable spec."})
                continue
            if kind == "spec":
                if info["type"] != "enum":
                    details.append({"field": key, "code": "WRONG_FILTER_TYPE", "message": f"'{spec_key}' is numeric; use specRange.{spec_key}=min..max."})
                    continue
                f.spec_enum[spec_key] = [v for v in values if v]
            else:
                if info["type"] != "numeric":
                    details.append({"field": key, "code": "WRONG_FILTER_TYPE", "message": f"'{spec_key}' is not numeric; use spec.{spec_key}=value."})
                    continue
                m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)?\s*\.\.\s*(-?\d+(?:\.\d+)?)?\s*", values[-1])
                if not m or (m.group(1) is None and m.group(2) is None):
                    details.append({"field": key, "code": "INVALID_RANGE", "message": "Use min..max, e.g. 1500..3000."})
                    continue
                f.spec_range[spec_key] = (float(m.group(1)) if m.group(1) else None, float(m.group(2)) if m.group(2) else None)
        else:
            details.append({"field": key, "code": "UNKNOWN_FILTER", "message": f"Unknown query parameter '{key}'."})
    if details:
        raise UnknownFilter(details=details)

    def csv(name: str) -> list[str]:
        out: list[str] = []
        for v in params.get(name, []):
            out += [x.strip() for x in v.split(",") if x.strip()]
        return out

    q = (params.get("q") or [""])[-1].strip()
    if q:
        if len(q) < 2:
            raise QueryTooShort(details=[{"field": "q", "code": "MIN_LENGTH", "message": "At least 2 characters."}])
        f.q = q[:100]
    f.categories, f.subcategories, f.brands = csv("category"), csv("subcategory"), csv("brand")
    f.availability = csv("availability")
    bad = [a for a in f.availability if a not in VALID_AVAILABILITY]
    if bad:
        raise InvalidAvailability(f"Invalid availability value(s): {', '.join(bad)}.")
    for name, attr in (("minPricePaise", "min_price"), ("maxPricePaise", "max_price")):
        if params.get(name):
            try:
                v = int(params[name][-1])
                if v < 0:
                    raise ValueError
            except ValueError:
                raise InvalidPriceRange(f"{name} must be a non-negative integer.", details=[{"field": name, "code": "INVALID", "message": "Integer paise >= 0."}])
            setattr(f, attr, v)
    if f.min_price is not None and f.max_price is not None and f.min_price > f.max_price:
        raise InvalidPriceRange()
    f.deal_only = (params.get("deal") or ["false"])[-1].lower() in ("1", "true", "yes")
    return f


def list_products(session: Session, f: ProductFilters, sort: str, limit: int, offset: int) -> list[dict]:
    fs = build_filters(session, f)
    stmt = select(fs.priced).where(*fs.where()).order_by(*fs.order(sort)).limit(limit + 1).offset(offset)
    return [dict(r._mapping) for r in session.execute(stmt)]


def count_products(session: Session, f: ProductFilters) -> int:
    fs = build_filters(session, f)
    return session.execute(select(func.count()).select_from(fs.priced).where(*fs.where())).scalar_one()


def semantic_product_ids(session: Session, embedding: list[float], limit: int = 25, max_distance: float = 0.55) -> list[str]:
    """Return product IDs ordered by pgvector cosine similarity within `max_distance`."""
    distance = KnowledgeItem.embedding.op("<=>", return_type=Float)(embedding)
    stmt = (
        select(KnowledgeItem.product_id)
        .where(KnowledgeItem.embedding.is_not(None), distance <= max_distance)
        .order_by(distance.asc())
        .limit(limit)
    )
    return list(session.execute(stmt).scalars())


def admin_product_ids(session: Session, f: ProductFilters, *, publication: str | None, low_stock: bool, limit: int, offset: int) -> tuple[list[str], int]:
    """Ids for the staff product list (every publication state), newest id first or by relevance; plus the total."""
    fs = build_filters(session, f, public=False)
    c = fs.priced.c
    if publication:
        fs.preds["publication"] = c.publication == publication
    if low_stock:
        fs.preds["low"] = c.availability_state.in_(["low_stock", "out_of_stock"])
    order = _relevance_order(c, fs.relevance) if f.q and fs.relevance else (c.id.desc(),)
    ids = list(session.execute(select(c.id).where(*fs.where()).order_by(*order).limit(limit + 1).offset(offset)).scalars())
    total = session.execute(select(func.count()).select_from(fs.priced).where(*fs.where())).scalar_one()
    return ids, total


def facets(session: Session, f: ProductFilters) -> dict:
    fs = build_filters(session, f)
    c = fs.priced.c

    def grouped(columns: list, group: list, order: list, exclude: set[str]):
        n = func.count().label("n")
        return session.execute(select(*columns, n).select_from(fs.priced).where(*fs.where(exclude)).group_by(*group).order_by(*[n.desc() if o == "n" else o for o in order])).all()

    brands = [{"id": r.brand_id, "name": r.brand_name, "count": r.n} for r in grouped([c.brand_id, c.brand_name], [c.brand_id, c.brand_name], ["n", c.brand_name], {"brand"})]
    categories = [
        {"id": r.category_id, "value": r.category_name, "slug": r.category_slug, "count": r.n}
        for r in grouped([c.category_id, c.category_name, c.category_slug], [c.category_id, c.category_name, c.category_slug], ["n", c.category_name], {"category", "subcategory"})
    ]
    availability = [{"value": r.availability_state, "count": r.n} for r in grouped([c.availability_state], [c.availability_state], [c.availability_state], {"availability"})]
    price = session.execute(select(func.min(c.price_paise).label("lo"), func.max(c.price_paise).label("hi")).select_from(fs.priced).where(*fs.where({"price"}))).one()
    spec_from = fs.priced.join(ProductSpec, ProductSpec.product_id == c.id)
    numeric = session.execute(
        select(ProductSpec.spec_key.label("key"), func.max(ProductSpec.label).label("label"), func.max(ProductSpec.unit).label("unit"),
               func.min(ProductSpec.value_numeric).label("lo"), func.max(ProductSpec.value_numeric).label("hi"))
        .select_from(spec_from.join(CategorySpecField, and_(CategorySpecField.id == ProductSpec.spec_field_id, CategorySpecField.filterable, CategorySpecField.type == "numeric", ProductSpec.value_numeric.is_not(None))))
        .where(*fs.where({"spec"})).group_by(ProductSpec.spec_key).order_by(ProductSpec.spec_key)
    ).all()
    n = func.count().label("n")
    enums = session.execute(
        select(ProductSpec.spec_key.label("key"), func.max(ProductSpec.label).label("label"), ProductSpec.value_text.label("value"), n)
        .select_from(spec_from.join(CategorySpecField, and_(CategorySpecField.id == ProductSpec.spec_field_id, CategorySpecField.filterable, CategorySpecField.type == "enum")))
        .where(*fs.where({"spec"})).group_by(ProductSpec.spec_key, ProductSpec.value_text).order_by(ProductSpec.spec_key, n.desc(), ProductSpec.value_text)
    ).all()
    specs: list[dict] = [{"key": r.key, "label": r.label, "type": "numeric", "unit": r.unit, "min": float(r.lo), "max": float(r.hi)} for r in numeric]
    by_key: dict[str, dict] = {}
    for r in enums:
        entry = by_key.setdefault(r.key, {"key": r.key, "label": r.label, "type": "enum", "options": []})
        entry["options"].append({"value": r.value, "count": r.n})
    specs += list(by_key.values())
    return {
        "categories": categories,
        "brands": brands,
        "availability": availability,
        "price": {"minPaise": price.lo or 0, "maxPaise": price.hi or 0},
        "specs": specs,
    }


def fetch_row(session: Session, key: str, public: bool = True) -> dict | None:
    priced = priced_cte(public)
    row = session.execute(select(priced).where(or_(priced.c.id == key, priced.c.slug == key))).first()
    return dict(row._mapping) if row else None


def rows_by_ids(session: Session, ids: list[str], public: bool = True) -> list[dict]:
    if not ids:
        return []
    priced = priced_cte(public)
    rows = session.execute(select(priced).where(priced.c.id.in_(ids))).all()
    order = {pid: i for i, pid in enumerate(ids)}
    return sorted((dict(r._mapping) for r in rows), key=lambda r: order[r["id"]])


def suggest(session: Session, q: str, limit_products: int = 5) -> dict:
    tokens = [t for t in re.split(r"\s+", q.strip().lower()) if t][:6]
    fs = build_filters(session, ProductFilters(q=q.strip().lower()))
    c = fs.priced.c
    rows = session.execute(
        select(c.id, c.slug, c.name, c.brand_name, c.category_name, c.price_paise, c.availability_state).where(*fs.where()).order_by(*_relevance_order(c, fs.relevance)).limit(limit_products)
    ).all()
    like = f"%{_escape_like(q.strip().lower())}%"
    cats = session.execute(select(Category.name, Category.slug).where(Category.visible, func.lower(Category.name).like(like, escape="\\")).order_by(Category.name).limit(3)).all()
    brands = session.execute(select(Brand.id, Brand.name, Brand.slug).where(Brand.enabled, func.lower(Brand.name).like(like, escape="\\")).order_by(Brand.name).limit(3)).all()
    return {
        "products": [dict(r._mapping) for r in rows],
        "categories": [dict(r._mapping) for r in cats],
        "brands": [dict(r._mapping) for r in brands],
        "tokens": tokens,
    }


# ───────────── hydration and detail reads ─────────────
def category_names(session: Session) -> dict[str, dict]:
    return {c.id: {"name": c.name, "slug": c.slug, "path": c.path} for c in session.execute(select(Category.id, Category.name, Category.slug, Category.path)).all()}


def images_for(session: Session, ids: list[str]) -> list[Any]:
    """Image rows (product_id, id, url, alt, is_primary, sort_order), primary first, for the given products."""
    stmt = (
        select(ProductImage.product_id, MediaAsset.id, MediaAsset.url, ProductImage.alt, ProductImage.is_primary, ProductImage.sort_order).join(MediaAsset, MediaAsset.id == ProductImage.media_id)
        .where(ProductImage.product_id.in_(ids)).order_by(ProductImage.product_id, ProductImage.is_primary.desc(), ProductImage.sort_order, MediaAsset.id)
    )
    return list(session.execute(stmt).all())


def specs_for(session: Session, ids: list[str]) -> list[ProductSpec]:
    return list(session.execute(select(ProductSpec).where(ProductSpec.product_id.in_(ids)).order_by(ProductSpec.product_id, ProductSpec.sort_order, ProductSpec.spec_key)).scalars())


def slug_redirect(session: Session, old_slug: str) -> str | None:
    stmt = select(Product.slug).join(ProductSlugHistory, ProductSlugHistory.product_id == Product.id).where(ProductSlugHistory.slug == old_slug, Product.publication == "on_sale")
    return session.execute(stmt).scalars().first()


def product_extra(session: Session, product_id: str) -> Any:
    return session.execute(
        select(Product.description, Product.use_case, Product.model_number, Product.mpn, Product.compliance_notes, Product.hsn, Product.replacement_window_days).where(Product.id == product_id)
    ).one()


def related_ids(session: Session, product_id: str) -> list[str]:
    return list(session.execute(select(ProductRelated.related_product_id).where(ProductRelated.product_id == product_id).order_by(ProductRelated.sort_order)).scalars())


def published_reviews(session: Session, product_id: str, limit: int, offset: int) -> list[Any]:
    when = func.coalesce(Review.published_at, Review.created_at)
    stmt = (
        select(Review.id, Review.author_name, Review.rating, Review.title, Review.body, Review.verified_purchase, when.label("created_at"))
        .where(Review.product_id == product_id, Review.status == "published").order_by(when.desc(), Review.id).limit(limit + 1).offset(offset)
    )
    return list(session.execute(stmt).all())


def review_media_by_review(session: Session, review_ids: list[str]) -> dict[str, list[Any]]:
    if not review_ids:
        return {}
    out: dict[str, list[Any]] = {}
    for m in session.execute(select(ReviewMedia).where(ReviewMedia.review_id.in_(review_ids)).order_by(ReviewMedia.created_at, ReviewMedia.id)).scalars():
        out.setdefault(m.review_id, []).append(m)
    return out


def rating_distribution(session: Session, product_id: str) -> dict[int, int]:
    stmt = select(Review.rating, func.count().label("n")).where(Review.product_id == product_id, Review.status == "published").group_by(Review.rating)
    return {int(r.rating): r.n for r in session.execute(stmt)}


def category_rows(session: Session, include_hidden: bool) -> list[Category]:
    stmt = select(Category).order_by(Category.sort_order, Category.name)
    if not include_hidden:
        stmt = stmt.where(Category.visible)
    return list(session.execute(stmt).scalars())


def category_product_counts(session: Session) -> dict[str, int]:
    """On-sale products per category, counting the whole subtree below it."""
    sub = aliased(Category)
    stmt = (
        select(Category.id, func.count(Product.id).label("n")).select_from(Category).outerjoin(sub, sub.path.startswith(Category.path, autoescape=False))
        .outerjoin(Product, and_(Product.category_id == sub.id, Product.publication == "on_sale")).group_by(Category.id)
    )
    return {r.id: r.n for r in session.execute(stmt)}


def spec_fields_by_category(session: Session) -> dict[str, list[CategorySpecField]]:
    out: dict[str, list[CategorySpecField]] = {}
    for f in session.execute(select(CategorySpecField).order_by(CategorySpecField.category_id, CategorySpecField.sort_order, CategorySpecField.key)).scalars():
        out.setdefault(f.category_id, []).append(f)
    return out


def brands_with_counts(session: Session, include_disabled: bool) -> list[Any]:
    n = func.count(Product.id).filter(Product.publication == "on_sale").label("n")
    stmt = select(Brand.id, Brand.name, Brand.slug, Brand.enabled, Brand.version, Brand.updated_at, n).outerjoin(Product, Product.brand_id == Brand.id)
    if not include_disabled:
        stmt = stmt.where(Brand.enabled)
    return list(session.execute(stmt.group_by(Brand.id).order_by(Brand.name)).all())


# ───────────── bulk import ─────────────
def enabled_brands(session: Session) -> list[Brand]:
    return list(session.execute(select(Brand).where(Brand.enabled)).scalars())


def all_categories(session: Session) -> list[Category]:
    return list(session.execute(select(Category)).scalars())


def add_import(session: Session, row: ProductImport) -> None:
    session.add(row)
    session.flush()


def get_import(session: Session, import_id: str, lock: bool = False) -> ProductImport | None:
    stmt = select(ProductImport).where(ProductImport.id == import_id)
    return session.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()


# ───────────── admin writes ─────────────
class CatalogueRepo:
    """Row-level reads and writes behind the admin catalogue service (products, categories, specs, images, brands)."""

    def __init__(self, session: Session) -> None:
        self.s = session

    def flush(self) -> None:
        self.s.flush()

    def add(self, row: object) -> None:
        self.s.add(row)

    def add_flush(self, row: object) -> None:
        self.s.add(row)
        self.s.flush()

    def delete(self, row: object) -> None:
        self.s.delete(row)

    def refresh(self, row: object) -> None:
        self.s.refresh(row)

    # ── lookups ──
    def slug_owner(self, model: type, slug: str) -> str | None:
        return self.s.execute(select(model.id).where(model.slug == slug)).scalar()

    def get_category(self, category_id: str) -> Category | None:
        return self.s.get(Category, category_id)

    def get_brand(self, brand_id: str) -> Brand | None:
        return self.s.get(Brand, brand_id)

    def get_product(self, product_id: str) -> Product | None:
        return self.s.get(Product, product_id)

    def get_inventory(self, product_id: str) -> InventoryLevel | None:
        return self.s.get(InventoryLevel, product_id)

    def get_media(self, media_id: str) -> MediaAsset | None:
        return self.s.get(MediaAsset, media_id)

    def sku_taken(self, sku: str, exclude_id: str | None = None) -> bool:
        stmt = select(Product.id).where(func.lower(Product.sku) == sku.lower())
        if exclude_id:
            stmt = stmt.where(Product.id != exclude_id)
        return self.s.execute(stmt).first() is not None

    def products_of_brand(self, brand_id: str) -> list[Product]:
        return list(self.s.execute(select(Product).where(Product.brand_id == brand_id)).scalars())

    def count_products_of_brand(self, brand_id: str) -> int:
        return self.s.execute(select(func.count()).select_from(Product).where(Product.brand_id == brand_id)).scalar_one()

    def count_products_in_category(self, category_id: str) -> int:
        return self.s.execute(select(func.count()).select_from(Product).where(Product.category_id == category_id)).scalar_one()

    def has_deals(self, product_id: str) -> bool:
        return self.s.execute(select(Deal.id).where(Deal.product_id == product_id).limit(1)).first() is not None

    def existing_product_ids(self, ids: list[str], on_sale_only: bool = False) -> set[str]:
        if not ids:
            return set()
        stmt = select(Product.id).where(Product.id.in_(ids))
        if on_sale_only:
            stmt = stmt.where(Product.publication == "on_sale")
        return set(self.s.execute(stmt).scalars())

    # ── specs ──
    def spec_fields_for_path(self, path: str) -> list[CategorySpecField]:
        """Spec fields defined on the category at `path` and on its ancestors (a category path is '/a/b/c/')."""
        stmt = (
            select(CategorySpecField).join(Category, Category.id == CategorySpecField.category_id).where(literal(path).like(Category.path.concat("%")))
            .order_by(CategorySpecField.sort_order, CategorySpecField.key)
        )
        return list(self.s.execute(stmt).scalars())

    def category_names_by_id(self, ids: list[str]) -> dict[str, str]:
        return dict(self.s.execute(select(Category.id, Category.name).where(Category.id.in_(ids))).all())

    def delete_specs(self, product_id: str, keep_keys: set[str] | None = None) -> None:
        stmt = delete(ProductSpec).where(ProductSpec.product_id == product_id)
        if keep_keys is not None:
            stmt = stmt.where(ProductSpec.spec_key.notin_(keep_keys))
        self.s.execute(stmt)

    def product_specs(self, product_id: str) -> list[ProductSpec]:
        return list(self.s.execute(select(ProductSpec).where(ProductSpec.product_id == product_id)).scalars())

    def spec_keys(self, product_id: str) -> set[str]:
        return set(self.s.execute(select(ProductSpec.spec_key).where(ProductSpec.product_id == product_id)).scalars())

    def count_spec_values(self, spec_field_id: str) -> int:
        return self.s.execute(select(func.count()).select_from(ProductSpec).where(ProductSpec.spec_field_id == spec_field_id)).scalar_one()

    def spec_fields_of(self, category_id: str) -> dict[str, CategorySpecField]:
        return {f.key: f for f in self.s.execute(select(CategorySpecField).where(CategorySpecField.category_id == category_id)).scalars()}

    def flag_subtree_for_review(self, path: str) -> None:
        self.s.execute(update(Product).where(Product.category_id.in_(select(Category.id).where(Category.path.like(path + "%")))).values(needs_review=True))

    # ── images ──
    def image_count(self, product_id: str, primary_only: bool = False) -> int:
        stmt = select(func.count()).select_from(ProductImage).where(ProductImage.product_id == product_id)
        if primary_only:
            stmt = stmt.where(ProductImage.is_primary)
        return self.s.execute(stmt).scalar_one()

    def clear_primary_image(self, product_id: str) -> None:
        self.s.execute(update(ProductImage).where(ProductImage.product_id == product_id).values(is_primary=False))

    def image_media_ids(self, product_id: str) -> list[str]:
        return list(self.s.execute(select(ProductImage.media_id).where(ProductImage.product_id == product_id)).scalars())

    def set_image_position(self, product_id: str, media_id: str, position: int) -> None:
        self.s.execute(update(ProductImage).where(ProductImage.product_id == product_id, ProductImage.media_id == media_id).values(sort_order=position, is_primary=(position == 0)))

    def remove_image(self, product_id: str, media_id: str) -> int:
        return self.s.execute(delete(ProductImage).where(ProductImage.product_id == product_id, ProductImage.media_id == media_id)).rowcount

    def first_image(self, product_id: str) -> ProductImage | None:
        return self.s.execute(select(ProductImage).where(ProductImage.product_id == product_id).order_by(ProductImage.sort_order)).scalars().first()

    # ── related products, slug history, ledger ──
    def replace_related(self, product_id: str, ids: list[str]) -> None:
        self.s.execute(delete(ProductRelated).where(ProductRelated.product_id == product_id))
        for i, rid in enumerate(ids):
            self.s.add(ProductRelated(product_id=product_id, related_product_id=rid, sort_order=i))

    def retire_slug(self, old_slug: str, product_id: str, new_slug: str) -> None:
        """Keep the old slug as a redirect to this product; the new slug is no longer a redirect."""
        self.s.merge(ProductSlugHistory(slug=old_slug, product_id=product_id))
        self.s.execute(delete(ProductSlugHistory).where(ProductSlugHistory.slug == new_slug))

    def delete_ledger(self, product_id: str) -> None:
        self.s.execute(delete(StockLedger).where(StockLedger.product_id == product_id))

    # ── popular override ──
    def set_popular_order(self, ordered_ids: list[str]) -> None:
        self.s.execute(update(Product).where(Product.popular_rank_override.is_not(None)).values(popular_rank_override=None))
        for rank, pid in enumerate(ordered_ids, start=1):
            self.s.execute(update(Product).where(Product.id == pid).values(popular_rank_override=rank))

    # ── categories ──
    def subtree(self, path: str) -> list[Category]:
        return list(self.s.execute(select(Category).where(Category.path.like(path + "%")).order_by(Category.path)).scalars())

    def max_sort_order(self, parent_id: str | None) -> int | None:
        return self.s.execute(select(func.max(Category.sort_order)).where(Category.parent_id == parent_id)).scalar()

    def count_children(self, category_id: str) -> int:
        return self.s.execute(select(func.count()).select_from(Category).where(Category.parent_id == category_id)).scalar_one()

    def sibling_ids(self, parent_id: str | None) -> list[str]:
        return list(self.s.execute(select(Category.id).where(Category.parent_id == parent_id)).scalars())

    def bump_sort_order(self, category_id: str, position: int) -> None:
        self.s.execute(update(Category).where(Category.id == category_id).values(sort_order=position, version=Category.version + 1))


def save_row(session, row):
    """Add a new row and flush so its defaults/ids are available."""
    session.add(row)
    session.flush()
    return row


def get_row(session, model, row_id):
    return session.get(model, row_id)


def count_unattached_media(session, customer_id):
    return session.execute(select(func.count()).select_from(ReviewMedia).where(ReviewMedia.customer_id == customer_id, ReviewMedia.review_id.is_(None))).scalar_one()


def delivered_lines(session, customer_id, product_id):
    """The customer's delivered order lines of a product, oldest first."""
    return session.execute(
        select(OrderLine).join(Order, Order.id == OrderLine.order_id)
        .where(Order.customer_id == customer_id, Order.status.in_(("delivered", "replaced")), OrderLine.product_id == product_id).order_by(Order.delivered_at, OrderLine.id)
    ).scalars().all()


def reviewed_line_ids(session, customer_id, product_id):
    return set(session.execute(select(Review.order_line_id).where(Review.customer_id == customer_id, Review.product_id == product_id)).scalars())


def unattached_media(session, customer_id, ids):
    return list(session.execute(select(ReviewMedia).where(ReviewMedia.id.in_(ids), ReviewMedia.customer_id == customer_id, ReviewMedia.review_id.is_(None))).scalars())


def rating_stats(session, product_id):
    return session.execute(select(func.round(func.avg(Review.rating), 2), func.count()).where(Review.product_id == product_id, Review.status == "published")).one()
