"""Catalogue domain: categories, brands, spec templates, products and everything hanging off a product."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from modules.catalogue.catalogue_specs_util import build_search_text, parse_numeric
from schemas import catalogue_schema as cs
from schemas.b2b_schema import PriceTier
from utils.id_util import slugify

from seed.generator import images
from seed.generator.catalogue_fixtures import CATALOGUE, CATEGORY_RANGES, SERIES, SUBCATEGORY_RANGES, Family, brand_names
from seed.generator.config import IMAGE_PREFIX, SeedConfig, sid

# The first products of every dataset are the deliberate edge cases; all later ones are ordinary.
ROLES = (
    "out_of_stock", "one_left", "low_stock", "large_stock", "discontinued", "draft", "no_reviews", "many_reviews", "high_value",
    "special_chars", "long_name", "missing_optional", "pre_order", "bulk_tiers", "single_image", "deal",
)
EMPTY_CATEGORY = "Upcoming Releases"


@dataclass
class Sub:
    key: str
    id: str
    name: str
    path: str
    family: Family
    top_name: str


@dataclass
class ProductRec:
    index: int
    id: str
    sku: str
    slug: str
    name: str
    brand_name: str
    brand_id: str
    sub: Sub
    specs: list[tuple]  # (key, label, value, unit, type)
    description: str
    use_case: str
    price: int
    mrp: int
    weight: int | None
    dims: tuple[int, int, int] | None
    publication: str
    role: str
    pre_order: bool
    expected_on: object
    available: int  # units free to sell once the dataset is loaded
    threshold: int
    image_keys: list[str]
    created_at: datetime

    @property
    def gst(self) -> int:
        return self.sub.family.gst

    @property
    def hsn(self) -> str:
        return self.sub.family.hsn

    @property
    def primary_image(self) -> str | None:
        return f"{IMAGE_PREFIX}/{self.image_keys[0]}" if self.image_keys else None


@dataclass
class Catalogue:
    category_rows: list[dict] = field(default_factory=list)
    spec_field_rows: list[dict] = field(default_factory=list)
    brand_rows: list[dict] = field(default_factory=list)
    media_rows: list[dict] = field(default_factory=list)
    image_files: dict = field(default_factory=dict)
    subs: list[Sub] = field(default_factory=list)
    top_ids: dict[str, str] = field(default_factory=dict)  # top category name -> id
    products: list[ProductRec] = field(default_factory=list)
    reused_categories: int = 0
    reused_brands: int = 0


def _field_id(sub: Sub, key: str) -> str:
    return sid("spec_field", sub.key, key)


def build(cfg: SeedConfig, existing) -> Catalogue:
    """`existing` describes the rows already in the database that belong to someone else (see runner.Existing). A category or brand
    with the same name is reused as it is and never modified."""
    out = Catalogue()
    p = cfg.profile
    created = cfg.window_start - timedelta(days=100)

    tops = [(f"{name}{suffix}", families) for suffix in CATEGORY_RANGES for name, families in CATALOGUE][: p.categories]
    slugs = set(existing.category_slugs)

    def category(key: str, name: str, parent: tuple[str, str] | None, sort: int, description: str, home: bool = False, image: str | None = None) -> tuple[str, str]:
        found = existing.categories.get((parent[0] if parent else "", name.lower()))
        if found:
            out.reused_categories += 1
            return found
        cid = sid("category", key)
        path = f"{parent[1] if parent else '/'}{cid}/"
        slug = slugify(name)
        while slug in slugs:
            slug = f"{slug}-sample"
        slugs.add(slug)
        out.category_rows.append({"id": cid, "parent_id": parent[0] if parent else None, "name": name, "slug": slug, "image_url": image, "path": path, "sort_order": sort, "enabled": True,
                                  "visible": True, "show_on_home": home, "description": description, "created_at": created, "updated_at": created})
        return cid, path

    parents = []
    for i, (name, families) in enumerate(tops):
        photo = next((f.photo for f in families if f.photo), None)
        ident = category(f"top:{name}", name, None, 100 + i, f"Sample {name.lower()} for testing.", home=i < 6, image=f"{IMAGE_PREFIX}/{photo}" if photo else None)
        parents.append(ident)
        out.top_ids[name] = ident[0]

    wanted: list[tuple[int, Family, str]] = []
    for suffix in SUBCATEGORY_RANGES:
        for k in range(max(len(f) for _, f in tops)):
            wanted += [(t, fams[k], suffix) for t, (_, fams) in enumerate(tops) if k < len(fams)]
    for n, (t, family, suffix) in enumerate(wanted[: p.subcategories]):
        key = f"{family.key}:{t}:{suffix}"
        cid, path = category(f"sub:{key}", f"{family.name}{suffix}", parents[t], n, f"Sample {family.name.lower()} for testing.")
        out.subs.append(Sub(key, cid, f"{family.name}{suffix}", path, family, tops[t][0]))
    category("empty", EMPTY_CATEGORY, parents[0], 999, "Deliberately empty, for testing empty states.")

    owned = {row["id"] for row in out.category_rows}
    for sub in out.subs:
        if sub.id not in owned:  # a reused category keeps its own spec template
            continue
        for order, (key, label, _value, unit, kind) in enumerate(sub.family.make(cfg.rng(f"template:{sub.family.key}"))[1]):
            out.spec_field_rows.append({"id": _field_id(sub, key), "category_id": sub.id, "key": key, "label": label, "type": kind, "unit": unit, "required": False, "filterable": kind != "text", "sort_order": order})

    brands: list[tuple[str, str]] = []
    brand_slugs = set(existing.brand_slugs)
    for name in brand_names(p.brands):
        found = existing.brands.get(name.lower())
        if found:
            out.reused_brands += 1
            brands.append((found, name))
            continue
        bid, slug = sid("brand", name), slugify(name)
        while slug in brand_slugs:
            slug = f"{slug}-sample"
        brand_slugs.add(slug)
        brands.append((bid, name))
        out.brand_rows.append({"id": bid, "name": name, "slug": slug, "enabled": True, "created_at": created, "updated_at": created})

    for sub in out.subs:  # photos are also the category pictures
        if images.has_photo(sub.family):
            out.image_files[sub.family.photo] = images.photo_file(sub.family.photo)

    names: set[str] = set()
    colours: dict[str, int] = {}  # per family, so neighbouring products differ
    drawn: set[tuple] = set()  # (family, colour, label): no two products share a picture while a colour is left
    for i in range(p.products):
        rec = _product(cfg, i, out.subs, brands, names)
        family = rec.sub.family
        if rec.role != "draft":  # a product on sale needs an image (the catalogue's publishing rule), so only the draft has none
            n = colours.get(family.key, family.key.__len__())
            colours[family.key] = n + 1
            label, total = images.label_for(family.key, rec.specs), len(images.COLOURS)
            colour = next((c % total for c in range(n, n + total) if (family.key, c % total, label) not in drawn), n % total)
            drawn.add((family.key, colour, label))
            keys = images.drawing_keys(family.key, colour, label)
            for view, key in enumerate(keys):
                out.image_files.setdefault(key, images.drawing_file(family.key, colour, label, view))
            if images.has_photo(family):
                keys = [*keys, family.photo]
            rec.image_keys = keys[:1] if rec.role in ("single_image", "missing_optional") else keys
        out.products.append(rec)

    used = {key for rec in out.products for key in rec.image_keys}
    out.image_files = {key: spec for key, spec in out.image_files.items() if key in used or key in {sub.family.photo for sub in out.subs}}
    for key, (_render, content_type, width, height) in out.image_files.items():
        out.media_rows.append({"id": sid("media", key), "purpose": "product_image", "url": f"{IMAGE_PREFIX}/{key}", "alt": "Illustrative sample image", "content_type": content_type,
                               "width": width, "height": height, "created_at": created})
    return out


def _product(cfg: SeedConfig, i: int, subs: list[Sub], brands: list[tuple[str, str]], names: set[str]) -> ProductRec:
    r = cfg.rng(f"product:{i}")
    role = ROLES[i] if i < len(ROLES) else "normal"
    sub = subs[i % len(subs)]
    if role == "high_value":
        sub = next((s for s in subs if s.family.key == "agri"), next(s for s in subs if s.family.key == "camdrone"))
    descriptor, specs, rupees, weight, dims, use = sub.family.make(r)
    if role == "high_value" and sub.family.key != "agri":
        rupees = 149999
    brand_id, brand = brands[(i * 7 + i // max(len(brands), 1)) % len(brands)]
    name = f"{brand} {r.choice(SERIES)} {descriptor}"
    if role == "special_chars":
        name = f"{brand} “Mark-II” & Co. {descriptor} (±5% / Ø, µ-series)"
    elif role == "long_name":
        name = f"{name} with Extended Accessory Bundle, Spare Hardware, Printed Quick-Start Guide and Reusable Storage Pouch for Workshop and Field Use"
    name = name[:190]
    base, version = name, 1
    while name in names:
        version += 1
        name = f"{base} V{version}"
    names.add(name)
    sku = f"SD-{sub.family.key.upper()}-{i + 1:05d}"
    price = int(rupees) * 100
    mrp = int(rupees * r.uniform(1.06, 1.35)) * 100 if r.random() < 0.6 else price
    highlights = ", ".join(f"{label.lower()} {value}{' ' + unit if unit else ''}" for _k, label, value, unit, kind in specs[:3])
    description = f"{descriptor} for {use.lower()}.\n\nKey figures: {highlights}. This is a synthetic sample product; its specifications are illustrative and describe no real commercial item."
    available = r.randint(150, 900) if sub.family.key in ("resistor", "capacitor", "inductor", "diode", "transistor", "ic", "connector") else r.randint(12, 180)
    available, threshold = {"out_of_stock": (0, 5), "one_left": (1, 5), "low_stock": (3, 10), "large_stock": (5000, 50), "pre_order": (0, 0)}.get(role, (available, r.randint(3, 10)))
    if role == "normal":
        stock = r.random()
        if stock < 0.05:
            available = 0
        elif stock < 0.10:
            available = r.randint(1, threshold)
    weight_value, dims_value = weight, dims
    if role == "missing_optional":
        use, weight_value, dims_value = "", None, None
    pre = role == "pre_order"
    return ProductRec(
        index=i, id=sid("product", i), sku=sku, slug=slugify(f"{name[:80]}-{sku}"), name=name, brand_name=brand, brand_id=brand_id, sub=sub, specs=specs, description=description, use_case=use,
        price=price, mrp=max(mrp, price), weight=weight_value, dims=dims_value, publication={"discontinued": "stopped", "draft": "draft"}.get(role, "on_sale"), role=role, pre_order=pre,
        expected_on=cfg.reference_date + timedelta(days=45) if pre else None, available=available, threshold=threshold, image_keys=[],
        created_at=cfg.window_start - timedelta(days=60) + timedelta(minutes=i % 40000),
    )


def spec_snapshot(rec: ProductRec) -> list[dict]:
    out = []
    for key, label, value, unit, _kind in rec.specs:
        number = parse_numeric(value)
        out.append({"key": key, "label": label, "value": value, "numeric": float(number) if number is not None else None, "unit": unit})
    return out


def product_rows(cfg: SeedConfig, cat: Catalogue, rec: ProductRec, rating: tuple[int, int], units_30d: int, on_hand: int, reserved: int):
    """Everything belonging to one product, as (table class, row). `rating` is (sum of published ratings, how many)."""
    total, count = rating
    minimal = rec.role == "missing_optional"
    drone = rec.sub.family.icon == "drone"
    yield cs.Product, {
        "id": rec.id, "sku": rec.sku, "slug": rec.slug, "name": rec.name, "brand_id": rec.brand_id, "category_id": rec.sub.id,
        "model_number": "" if minimal else rec.sku.replace("SD-", "M-"), "mpn": "" if minimal else f"{rec.sku}-A", "description": rec.description, "use_case": rec.use_case,
        "selling_paise": rec.price, "mrp_paise": rec.mrp, "cost_paise": None if minimal else rec.price * 68 // 100, "gst_rate_percent": Decimal(rec.gst), "hsn": rec.hsn,
        "publication": rec.publication, "best_seller": rec.role == "many_reviews" or (rec.index % 23 == 11), "pre_order": rec.pre_order, "pre_order_expected_on": rec.expected_on,
        "replacement_window_days": 7, "weight_grams": rec.weight, "length_cm": rec.dims[0] if rec.dims else None, "width_cm": rec.dims[1] if rec.dims else None, "height_cm": rec.dims[2] if rec.dims else None,
        "compliance_notes": "Check drone registration and airspace rules before flying." if drone else "",
        "rating_avg": (Decimal(total) / count).quantize(Decimal("0.01"), rounding="ROUND_HALF_UP") if count else Decimal(0), "rating_count": count,
        "search_text": build_search_text(name=rec.name, brand=rec.brand_name, sku=rec.sku, model_number=rec.sku.replace("SD-", "M-"), mpn=f"{rec.sku}-A",
                                         category_names=[rec.sub.top_name, rec.sub.name], specs=[(s[1], s[2]) for s in rec.specs]),
        "published_at": None if rec.publication == "draft" else rec.created_at, "created_at": rec.created_at, "updated_at": rec.created_at,
    }
    owned_fields = {f["id"] for f in cat.spec_field_rows if f["category_id"] == rec.sub.id}
    for order, spec in enumerate(rec.specs):
        key, label, value, unit, _kind = spec
        number = parse_numeric(value)
        yield cs.ProductSpec, {"product_id": rec.id, "spec_key": key, "spec_field_id": _field_id(rec.sub, key) if _field_id(rec.sub, key) in owned_fields else None,
                               "label": label, "value_text": value, "value_numeric": number, "unit": unit, "sort_order": order}
    for order, key in enumerate(rec.image_keys):
        yield cs.ProductImage, {"product_id": rec.id, "media_id": sid("media", key), "alt": f"{rec.name} (illustrative, view {order + 1})"[:200], "is_primary": order == 0, "sort_order": order}
    yield cs.InventoryLevel, {"product_id": rec.id, "on_hand": on_hand, "reserved": reserved, "threshold": rec.threshold, "updated_at": cfg.now}
    yield cs.ProductSalesStat, {"product_id": rec.id, "units_30d": units_30d, "updated_at": cfg.now}
    if rec.role == "bulk_tiers":
        for quantity, percent in ((10, 5), (25, 10)):
            yield PriceTier, {"id": sid("price_tier", rec.index, quantity), "product_id": rec.id, "min_quantity": quantity, "discount_percent": Decimal(percent), "updated_at": rec.created_at}


def related_rows(cat: Catalogue):
    """Neighbours in the same sub-category. Call after every product has been added: the links point forwards as well as back."""
    step = len(cat.subs)
    for rec in cat.products:
        peers = [j for j in (rec.index + step, rec.index - step, rec.index + 2 * step) if 0 <= j < len(cat.products) and cat.products[j].publication == "on_sale"]
        for order, j in enumerate(peers):
            yield cs.ProductRelated, {"product_id": rec.id, "related_product_id": cat.products[j].id, "sort_order": order}


def deal_rows(cfg: SeedConfig, cat: Catalogue, staff_id: str):
    """One expired, one running and one future deal. All start at or after the dataset's "now" or end before its history begins,
    so no generated order should have been charged a deal price."""
    saleable = [p for p in cat.products if p.publication == "on_sale" and not p.pre_order]
    target = next((p for p in saleable if p.role == "deal"), saleable[-1])
    windows = (
        ("expired", cfg.window_start - timedelta(days=20), cfg.window_start - timedelta(days=13), 10, saleable[1]),
        ("running", cfg.now, cfg.now + timedelta(days=14), 15, target),
        ("upcoming", cfg.now + timedelta(days=30), cfg.now + timedelta(days=37), 20, saleable[2]),
    )
    for name, starts, ends, percent, product in windows:
        yield cs.Deal, {"id": sid("deal", name), "name": f"Sample {name} deal", "placement": "other", "product_id": product.id, "discount_type": "percentage", "value": Decimal(percent),
                        "starts_at": starts, "ends_at": ends, "active": True, "ever_active": name != "upcoming", "created_by": staff_id, "created_at": starts - timedelta(days=1), "updated_at": starts - timedelta(days=1)}
