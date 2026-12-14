"""Seed the catalogue/homepage data.   python -m seed.seed_run [--reset]"""
from __future__ import annotations

import argparse
import math
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import insert, select, text
from sqlalchemy.orm import Session

from clients.db_client import Database
from utils.id_util import new_id, slugify
from schemas.catalogue_schema import Brand, Category, CategorySpecField, Deal, InventoryLevel, MediaAsset, Product, ProductImage, ProductRelated, ProductSalesStat, ProductSpec, Review, SiteSetting, StockLedger, StorefrontVersion
from modules.catalogue.catalogue_specs_util import build_search_text, parse_numeric
from seed import seed_data as data

TABLES = [
    "audit_events", "reviews", "deals", "product_related", "product_slug_history", "product_images", "product_specs", "product_sales_stats",
    "stock_ledger", "inventory_levels", "products", "coupons", "category_spec_fields", "categories", "brands", "media_assets", "storefront_versions", "site_settings",
]


DEV_STAFF = [
    ("Kavya Nair", "owner@aeroparthub.co", ["owner_admin"]),
    ("Dev Shah", "inventory@aeroparthub.co", ["inventory_manager"]),
    ("Isha Rao", "orders@aeroparthub.co", ["order_manager"]),
    ("Rohan Iyer", "support@aeroparthub.co", ["support"]),
    ("Meera Pillai", "ops@aeroparthub.co", ["inventory_manager", "order_manager"]),
]
DEV_STAFF_PASSWORD = "AeroPartHub@123"  # development/test only — never seeded when APP_ENV=production


def seed_staff(session: Session) -> int:
    """Sample staff, one per role plus a multi-role member, so the admin console can be tried end to end."""
    from config import AppConfig
    from schemas.auth_schema import StaffMember, StaffRole
    from utils.password_util import get_hasher

    if AppConfig.get().is_production:
        return 0
    created = 0
    pw = get_hasher().hash(DEV_STAFF_PASSWORD)
    for name, email, roles in DEV_STAFF:
        if session.execute(select(StaffMember.id).where(StaffMember.email == email)).first():
            continue
        st = StaffMember(id=new_id("staff"), full_name=name, email=email, password_hash=pw, state="active", password_set_at=datetime.now(timezone.utc), invited_at=datetime.now(timezone.utc))
        session.add(st)
        session.flush()
        for r in roles:
            session.add(StaffRole(staff_id=st.id, role=r))
        created += 1
    return created


def js_round(x: float) -> int:
    return int(math.floor(x + 0.5))


VOLTAGE = {2: "7.4V · 2S", 3: "11.1V · 3S", 4: "14.8V · 4S", 6: "22.2V · 6S"}


def adapt_specs(typ: str, variant: str, specs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Generated variants copy a template's specs; make the numbers agree with the variant's name so filters/search are truthful."""
    import re

    out = dict(specs)
    if typ == "battery":
        m = re.match(r"(\d)S (\d+)mAh", variant)
        if m:
            out["Capacity"], out["Voltage"] = f"{m.group(2)}mAh", VOLTAGE.get(int(m.group(1)), out["Voltage"])
    elif typ == "motor":
        m = re.match(r"(\d{4}) (\d+)KV", variant)
        if m:
            out["Stator"], out["Motor KV"] = m.group(1), f"{m.group(2)}KV"
    elif typ == "module":
        m = re.match(r"(\d+)A", variant)
        if m:
            out["Current"] = f"{m.group(1)}A continuous"
    elif typ == "charger":
        m = re.match(r"(\d+)S", variant)
        if m:
            out["Cell count"] = f"1–{m.group(1)}S"
    return list(out.items())


def build_products() -> list[dict]:
    items: list[dict] = []
    for i, b in enumerate(data.BASE_PRODUCTS):
        pid, name, brand, typ, price, orig, rating, reviews, stock, thr, sku, desc, specs, flags = b
        items.append(dict(
            key=pid, name=name, brand=brand, type=typ, price=price, original=orig, rating=rating, reviews=reviews, stock=stock, threshold=thr,
            sku=sku, model=sku, description=desc, specs=specs, best_seller=flags.get("bestSeller", False), pre_order=flags.get("preOrder", False),
            published=date(2026, 1, 5 + i * 3), units=40000 - i * 500,
        ))
    base = list(items)
    today = date.today()
    for index in range(40):
        t = base[index % len(base)]
        variant_no = index // len(base) + 1
        variant = data.NAME_VARIANTS[t["type"]][index % 8]
        factor = 0.84 + ((index * 17) % 33) / 100
        price = max(490, js_round(t["price"] * factor / 10) * 10)
        original = js_round(price * 1.14) if (t["original"] or index % 4 == 0) else None
        sku = f"{t['sku']}-M{index + 1:03d}"
        published = date(2026, (index % 12) + 1, (index * 3 % 27) + 1)
        if published > today:
            published = published.replace(year=2025)
        items.append(dict(
            key=101 + index, name=f"{t['brand']} {variant}" + (f" · Mk {variant_no}" if variant_no > 1 else ""), brand=t["brand"], type=t["type"],
            price=price, original=original, rating=round(4.3 + (index % 7) / 10, 1), reviews=t["reviews"] + (index + 1) * 11,
            stock=(t["stock"] + index * 7) % 43, threshold=5 + index % 8, sku=sku, model=sku, description=t["description"], specs=adapt_specs(t["type"], variant, t["specs"]),
            best_seller=index % 10 == 0, pre_order=bool(t["pre_order"]) and index % 3 == 0, published=published, units=35000 - index * 317,
        ))
    return items


def ratings_for(avg: float, n: int, rnd: random.Random) -> list[int]:
    lo = math.floor(avg)
    k = js_round((avg - lo) * n)
    vals = [lo + 1] * k + [lo] * (n - k)
    fours = [i for i, v in enumerate(vals) if v == 4]
    for j in range(0, len(fours) - 1, 8):  # add some 3-star variety while preserving the sum
        vals[fours[j]] -= 1
        vals[fours[j + 1]] += 1
    rnd.shuffle(vals)
    return vals


def seed(session: Session, reset: bool = False) -> dict:
    if reset:
        session.execute(text("TRUNCATE " + ", ".join(TABLES) + " RESTART IDENTITY CASCADE"))
    elif session.execute(select(Category.id).limit(1)).first():
        return {"skipped": True, "staff": seed_staff(session)}
    now = datetime.now(timezone.utc)

    # ── categories (launch + blueprint) ──
    cats: dict[str, Category] = {}
    order = 0

    def add_cat(name: str, parent: Category | None, slug: str | None = None, image: str | None = None, home: bool = False, sort: int = 0) -> Category:
        cid = new_id("category")
        c = Category(id=cid, parent_id=parent.id if parent else None, name=name, slug=slug or slugify(name if not parent else f"{parent.name} {name}"),
                     image_url=f"static/images/{image}" if image else None, path=(parent.path if parent else "/") + cid + "/", sort_order=sort,
                     enabled=True, visible=True, show_on_home=home, version=1)
        session.add(c)
        session.flush()
        return c

    for name, slug, typ in data.LAUNCH_CATEGORIES:
        order += 1
        cats[name] = add_cat(name, None, slug=slug, image=f"aeroparthub-categories-{typ}.png", home=True, sort=order)
    used_slugs = {c.slug for c in cats.values()}
    for name, typ, children, specs in data.BLUEPRINTS:
        if name in cats:
            top = cats[name]
        else:
            order += 1
            top = cats[name] = add_cat(name, None, image=f"aeroparthub-categories-{typ}.png", sort=order)
        groups: dict[str, Category] = {}
        for gi, (group, label) in enumerate(children):
            g = groups.get(group)
            if not g:
                gslug = slugify(f"{top.slug} {group}")
                g = groups[group] = add_cat(group, top, slug=gslug, sort=len(groups))
            leaf_slug = slugify(f"{g.slug} {label}")
            add_cat(label, g, slug=leaf_slug, sort=gi)
        for si, spec in enumerate(specs):
            session.add(CategorySpecField(id=new_id("spec_field"), category_id=top.id, key=slugify(spec).replace("-", "_"), label=spec, type="text", sort_order=si))
    fields: dict[tuple[str, str], CategorySpecField] = {}
    for cname, tpl in data.SPEC_TEMPLATES.items():
        for si, (key, label, typ, unit, filt, req) in enumerate(tpl):
            f = CategorySpecField(id=new_id("spec_field"), category_id=cats[cname].id, key=key, label=label, type=typ, unit=unit, filterable=filt, required=req, sort_order=si)
            session.add(f)
            fields[(cname, label)] = f
    session.flush()

    # ── brands, media ──
    items = build_products()
    brands: dict[str, Brand] = {}
    for b in dict.fromkeys(i["brand"] for i in items):
        brands[b] = Brand(id=new_id("brand"), name=b, slug=slugify(b), enabled=True, version=1)
        session.add(brands[b])
    media: dict[str, MediaAsset] = {}

    def get_media(url: str, alt: str) -> MediaAsset:
        if url not in media:
            media[url] = MediaAsset(id=new_id("media"), purpose="product_image", url=url, alt=alt)
            session.add(media[url])
        return media[url]

    session.flush()

    # ── products ──
    products: dict[int, Product] = {}
    by_type: dict[str, list[int]] = {}
    review_rows: list[dict] = []
    for it in items:
        cname = data.TYPE_CATEGORY[it["type"]]
        cat = cats[cname]
        p = Product(
            id=new_id("product"), sku=it["sku"], slug=slugify(it["name"]), name=it["name"], brand_id=brands[it["brand"]].id, category_id=cat.id,
            model_number=it["model"], mpn=it["sku"], description=it["description"], selling_paise=it["price"] * 100,
            mrp_paise=(it["original"] or it["price"]) * 100, cost_paise=int(it["price"] * 100 * 0.7), gst_rate_percent=Decimal("18.00"),
            hsn=data.TYPE_HSN[it["type"]], weight_grams=data.TYPE_WEIGHT[it["type"]], publication="on_sale", best_seller=it["best_seller"], pre_order=it["pre_order"],
            pre_order_expected_on=(date.today() + timedelta(days=21)) if it["pre_order"] else None, replacement_window_days=7,
            compliance_notes="Check current DGCA guidance before flying." if it["type"] == "drone" else "",
            published_at=datetime.combine(it["published"], datetime.min.time(), tzinfo=timezone.utc), version=1,
        )
        # make slugs unique (names are unique already, but guard anyway)
        if any(x.slug == p.slug for x in products.values()):
            p.slug = f"{p.slug}-{it['key']}"
        session.add(p)
        session.flush()
        products[it["key"]] = p
        by_type.setdefault(it["type"], []).append(it["key"])

        pairs: list[tuple[str, str]] = []
        for si, (label, value) in enumerate(it["specs"]):
            f = fields[(cname, label)]
            numeric = parse_numeric(value) if f.type == "numeric" else None
            session.add(ProductSpec(product_id=p.id, spec_key=f.key, spec_field_id=f.id, label=label, value_text=value, value_numeric=numeric, unit=f.unit, sort_order=f.sort_order * 100 + si))
            pairs.append((label, value))
        p.search_text = build_search_text(name=p.name, brand=it["brand"], sku=p.sku, model_number=p.model_number, mpn=p.mpn, category_names=[cname], specs=pairs)

        imgs = list(data.TYPE_IMAGES[it["type"]])
        if it["type"] == "battery" and "4S" not in it["name"]:
            imgs.reverse()
        if it["type"] == "drone" and "Camera" in it["name"]:
            imgs.reverse()
        gallery = [(imgs[0], "front"), (imgs[1] if len(imgs) > 1 else imgs[0], "detail")]
        for gi, (fn, view) in enumerate(gallery):
            url = f"static/images/{fn}" + ("" if gi == 0 or len(imgs) > 1 else "?view=detail")
            m = get_media(url, it["name"])
            session.flush()
            session.add(ProductImage(product_id=p.id, media_id=m.id, alt=it["name"], is_primary=gi == 0, sort_order=gi))

        session.add(InventoryLevel(product_id=p.id, on_hand=it["stock"], reserved=0, threshold=it["threshold"]))
        if it["stock"] > 0:
            session.add(StockLedger(id=new_id("ledger"), product_id=p.id, type="receipt", delta=it["stock"], balance_after=it["stock"], reason="opening_stock", actor_type="system"))
        session.add(ProductSalesStat(product_id=p.id, units_30d=it["units"]))

        rnd = random.Random(it["key"])
        for rating in ratings_for(it["rating"], it["reviews"], rnd):
            ts = now - timedelta(days=rnd.randint(1, 300), hours=rnd.randint(0, 23))
            review_rows.append(dict(
                id=new_id("review"), product_id=p.id, author_name=rnd.choice(data.REVIEW_NAMES), rating=rating, title=rnd.choice(data.REVIEW_TITLES[min(rating, 5) if rating >= 3 else 3]),
                body=rnd.choice(data.REVIEW_BODIES[rating if rating in data.REVIEW_BODIES else 3]), verified_purchase=True, status="published", created_at=ts, published_at=ts,
            ))
    session.flush()

    # related products: 4 others from the same type (wrap-around) — "attached on product upload" (FR-016)
    for typ, keys in by_type.items():
        for pos, k in enumerate(keys):
            others = [keys[(pos + d) % len(keys)] for d in range(1, min(5, len(keys)))]
            for order_i, o in enumerate(others):
                session.add(ProductRelated(product_id=products[k].id, related_product_id=products[o].id, sort_order=order_i))

    for i in range(0, len(review_rows), 2000):
        session.execute(insert(Review), review_rows[i : i + 2000])
    session.execute(text("UPDATE products p SET rating_avg = r.avg, rating_count = r.n FROM (SELECT product_id, round(avg(rating)::numeric, 2) AS avg, count(*) AS n FROM reviews WHERE status = 'published' GROUP BY product_id) r WHERE r.product_id = p.id"))

    # ── deals (relative to now so the countdown is live) ──
    def deal(name, placement, key, kind, value, days_from, days_to):
        session.add(Deal(id=new_id("deal"), name=name, placement=placement, product_id=products[key].id, discount_type=kind, value=Decimal(str(value)),
                         starts_at=now + timedelta(days=days_from), ends_at=now + timedelta(days=days_to), active=True, ever_active=days_from <= 0, created_by="seed"))

    deal("Today's Deal · FPV racer", "todays_deal", 1, "percentage", 17, -0.25, 1.75)
    deal("Week deal · 4S battery", "week_deal", 2, "percentage", 10, -1, 6)
    deal("Week deal · 2207 motor", "week_deal", 3, "percentage", 8, -1, 6)
    deal("Week deal · Rover kit", "week_deal", 7, "percentage", 12, -1, 6)

    # ── sample coupons (owner edits these in the admin console) ──
    from schemas.commerce_schema import Coupon

    session.add(Coupon(id=new_id("coupon"), code="BUILD10", discount_type="percentage", value=Decimal("10"), min_order_paise=200000, active=True, created_by="seed"))
    session.add(Coupon(id=new_id("coupon"), code="FLAT500", discount_type="amount", value=Decimal("50000"), min_order_paise=1000000, per_customer_limit=1, active=True, created_by="seed"))

    # ── storefront ──
    session.add(StorefrontVersion(id=new_id("storefront"), type="hero", version=1, state="active", applied_by="seed", applied_at=now, content={
        "sectionTemplate": "classic",
        "cards": [{
            "id": "hrc_default", "eyebrow": "Innovation takes flight", "headline": "Explore. Discover.", "accent": "Innovate.",
            "description": "Premium drones, advanced components and power systems — all in one place.", "ctaLabel": "Shop the collection",
            "destination": {"type": "all", "value": ""}, "image": "aeroparthub-hero.jpg", "cardTemplate": "overlay", "enabled": True, "sortOrder": 0,
        }],
    }))
    session.add(SiteSetting(key="benefits", value=data.BENEFITS))
    session.flush()
    staff = seed_staff(session)
    from modules.assistant.assistant_knowledge_service import build_initial_snapshot

    from modules.compliance.compliance_service import install_starters

    install_starters(session)  # starter policy pages so footer/checkout links work in development; legal text replaces them
    knowledge = build_initial_snapshot(session)  # the assistant answers from this snapshot, so a fresh install needs one
    return {"skipped": False, "knowledge": knowledge, "categories": len(cats), "products": len(products), "reviews": len(review_rows), "staff": staff}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="truncate catalogue tables first")
    args = ap.parse_args()
    db = Database.get_instance()
    with db.session() as s:
        result = seed(s, reset=args.reset)
        s.commit()
    print(result)


if __name__ == "__main__":
    main()
