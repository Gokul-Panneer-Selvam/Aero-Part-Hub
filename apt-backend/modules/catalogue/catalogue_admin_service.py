"""Admin catalogue writes: products, categories (+spec templates), brands. Every mutation is audited."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from utils.id_util import new_id, slugify
from utils.pagination_util import clamp_limit, decode_cursor, page_info
from utils.security_util import AdminContext
from schemas.catalogue_schema import Brand, Category, CategorySpecField, InventoryLevel, MediaAsset, Product, ProductImage, ProductSpec, StockLedger
from modules.inventory.inventory_stock_service import refresh_alert
from modules.audit.audit_service import AuditService
from modules.catalogue import catalogue_repo as q
from modules.catalogue.catalogue_repo import CatalogueRepo
from modules.catalogue.catalogue_service import CatalogueService
from modules.catalogue.catalogue_specs_util import build_search_text, parse_numeric
from modules.catalogue.catalogue_dto import BrandCreate, BrandUpdate, CategoryCreate, CategoryOrderIn, CategoryUpdate, ProductAdminOut, ProductCreate, ProductImageIn, ProductUpdate, SpecFieldIn
from modules.catalogue.catalogue_exceptions import AlreadyOnSale, BrandInUse, BrandNotFound, BrandRecordNotFound, CategoryNotEmpty, CategoryNotFound, CategoryRecordNotFound, DuplicateSpecKey, ImageNotFound, ImageRequired, ProductImageMissing, InvalidIfMatch, InvalidMove, InvalidOrder, InvalidPrice, InvalidProducts, InvalidPublication, InvalidRelated, InvalidSpecValue, MediaNotFound, NotOnSale, NotReady, PreconditionFailed, PreconditionRequired, ProductInUse, SkuTaken, SpecTypeInUse, TooManyImages, UnknownSpec
from utils.exceptions import ProductNotFound
from modules.catalogue.catalogue_dto import ListProductsOut


def parse_if_match(header: str | None) -> int:
    """ETag/If-Match carries the integer record version, e.g. '"3"' or 'W/"3"'."""
    if not header:
        raise PreconditionRequired()
    m = re.fullmatch(r'\s*(?:W/)?"?(\d+)"?\s*', header)
    if not m:
        raise InvalidIfMatch()
    return int(m.group(1))


def check_version(header: str | None, current: int) -> None:
    if parse_if_match(header) != current:
        raise PreconditionFailed()


def _snap(obj: Any, fields: list[str]) -> dict[str, Any]:
    out = {}
    for f in fields:
        v = getattr(obj, f)
        out[f] = v.isoformat() if isinstance(v, (datetime,)) else (float(v) if isinstance(v, Decimal) else v)
    return out


PRODUCT_AUDIT_FIELDS = ["name", "sku", "slug", "brand_id", "category_id", "selling_paise", "mrp_paise", "gst_rate_percent", "hsn", "publication", "best_seller", "pre_order", "version"]


class AdminCatalogueService:
    def __init__(self, ctx: AdminContext) -> None:
        self.ctx = ctx
        self.s: Session = ctx.uow.session
        self.repo = CatalogueRepo(self.s)
        self.audit = AuditService(self.s)
        self.public = CatalogueService(self.s)

    # ═════════════════════════ helpers ═════════════════════════
    def _unique_slug(self, model, base: str, exclude_id: str | None = None) -> str:
        slug, n = base, 2
        while True:
            hit = self.repo.slug_owner(model, slug)
            if hit is None or hit == exclude_id:
                return slug
            slug = f"{base}-{n}"
            n += 1

    def _category(self, category_id: str) -> Category:
        cat = self.repo.get_category(category_id)
        if not cat:
            raise CategoryNotFound(details=[{"field": "categoryId", "code": "NOT_FOUND", "message": category_id}])
        return cat

    def _brand(self, brand_id: str) -> Brand:
        b = self.repo.get_brand(brand_id)
        if not b:
            raise BrandNotFound(details=[{"field": "brandId", "code": "NOT_FOUND", "message": brand_id}])
        return b

    def _fields_for(self, category: Category) -> list[CategorySpecField]:
        """Spec fields defined on the category and its ancestors (a category path is '/a/b/c/')."""
        return self.repo.spec_fields_for_path(category.path)

    def _category_names(self, category: Category) -> list[str]:
        ids = [i for i in category.path.strip("/").split("/") if i]
        names = self.repo.category_names_by_id(ids)
        return [names[i] for i in ids if i in names]

    def _write_specs(self, product: Product, category: Category, specs: dict[str, str]) -> list[tuple[str, str]]:
        fields = {f.key: f for f in self._fields_for(category)}
        unknown = [k for k in specs if k not in fields]
        if unknown:
            raise UnknownSpec(details=[{"field": f"specs.{k}", "code": "UNKNOWN_SPEC", "message": f"'{k}' is not a spec of this category."} for k in unknown])
        self.repo.delete_specs(product.id)
        pairs: list[tuple[str, str]] = []
        for i, (key, raw) in enumerate(specs.items()):
            value = (raw or "").strip()
            if not value:
                continue
            f = fields[key]
            numeric = None
            if f.type == "numeric":
                numeric = parse_numeric(value)
                if numeric is None:
                    raise InvalidSpecValue(f"'{f.label}' must be a number (e.g. 1500mAh).", details=[{"field": f"specs.{key}", "code": "NOT_NUMERIC", "message": "Expected a number with optional unit."}])
            self.repo.add(ProductSpec(product_id=product.id, spec_key=key, spec_field_id=f.id, label=f.label, value_text=value, value_numeric=numeric, unit=f.unit, sort_order=f.sort_order * 100 + i))
            pairs.append((f.label, value))
        return pairs

    def _refresh_search_text(self, product: Product) -> None:
        category = self.repo.get_category(product.category_id)
        brand = self.repo.get_brand(product.brand_id)
        pairs = [(r.label, r.value_text) for r in self.repo.product_specs(product.id)]
        product.search_text = build_search_text(
            name=product.name, brand=brand.name if brand else "", sku=product.sku, model_number=product.model_number, mpn=product.mpn,
            category_names=self._category_names(category) if category else [], specs=pairs,
        )

    def _attach_images(self, product_id: str, images: list[ProductImageIn], start_order: int = 0) -> None:
        existing = self.repo.image_count(product_id)
        if existing + len(images) > 5:
            raise TooManyImages(details=[{"field": "images", "code": "MAX_5", "message": "1–5 images per product."}])
        has_primary = bool(self.repo.image_count(product_id, primary_only=True))
        for i, img in enumerate(images):
            if img.media_id:
                media = self.repo.get_media(img.media_id)
                if not media:
                    raise MediaNotFound(details=[{"field": "images", "code": "NOT_FOUND", "message": img.media_id}])
            elif img.url:
                media = MediaAsset(id=new_id("media"), purpose="product_image", url=img.url, alt=img.alt)
                self.repo.add_flush(media)
            else:
                raise ProductImageMissing()
            primary = img.is_primary or (not has_primary and i == 0)
            if primary:
                self.repo.clear_primary_image(product_id)
                has_primary = True
            self.repo.add_flush(ProductImage(product_id=product_id, media_id=media.id, alt=img.alt or media.alt, is_primary=primary, sort_order=existing + start_order + i))

    def _set_related(self, product_id: str, ids: list[str]) -> None:
        ids = list(dict.fromkeys(ids))
        if product_id in ids:
            raise InvalidRelated(details=[{"field": "relatedProductIds", "code": "SELF", "message": product_id}])
        found = self.repo.existing_product_ids(ids)
        missing = [i for i in ids if i not in found]
        if missing:
            raise InvalidRelated("Some related products do not exist.", details=[{"field": "relatedProductIds", "code": "NOT_FOUND", "message": m} for m in missing])
        self.repo.replace_related(product_id, ids)

    def _readiness(self, product: Product) -> dict[str, Any]:
        category = self.repo.get_category(product.category_id)
        missing: list[str] = []
        if not self.repo.image_count(product.id):
            missing.append("images")
        if product.selling_paise <= 0:
            missing.append("price")
        if not product.hsn:
            missing.append("hsn")
        if product.gst_rate_percent is None:
            missing.append("gstRatePercent")
        if not product.description.strip():
            missing.append("description")
        have = self.repo.spec_keys(product.id)
        for f in self._fields_for(category):
            if f.required and f.key not in have:
                missing.append(f"specs.{f.key}")
        return {"canStartSale": not missing, "missing": missing}

    def _admin_out(self, product_id: str) -> ProductAdminOut:
        row = q.fetch_row(self.s, product_id, public=False)
        if not row:
            raise ProductNotFound()
        product = self.repo.get_product(product_id)
        self.repo.refresh(product)
        detail = self.public.detail_from_row(row)
        inv = self.repo.get_inventory(product_id)
        data = detail.model_dump()
        data.update(
            publication=product.publication, cost_paise=product.cost_paise, weight_grams=product.weight_grams, length_cm=product.length_cm, width_cm=product.width_cm, height_cm=product.height_cm, best_seller=product.best_seller, pre_order=product.pre_order,
            pre_order_expected_on=product.pre_order_expected_on, needs_review=product.needs_review, version=product.version, updated_at=product.updated_at,
            inventory={"onHand": inv.on_hand if inv else 0, "reserved": inv.reserved if inv else 0, "available": (inv.on_hand - inv.reserved) if inv else 0, "threshold": inv.threshold if inv else 0},
            readiness=self._readiness(product),
        )
        return ProductAdminOut(**data)

    def _load_product(self, product_id: str) -> Product:
        product = self.repo.get_product(product_id)
        if not product:
            raise ProductNotFound()
        return product

    # ═════════════════════════ products ═════════════════════════
    def list_products(self, params: dict[str, list[str]]) -> ListProductsOut:
        f = q.ProductFilters()
        qtext = (params.get("q") or [""])[-1].strip()
        if qtext:
            f.q = qtext[:100]
        f.categories = [c for v in params.get("category", []) for c in v.split(",") if c]
        f.brands = [c for v in params.get("brand", []) for c in v.split(",") if c]
        publication = (params.get("publication") or [None])[-1]
        if publication and publication not in ("draft", "on_sale", "stopped"):
            raise InvalidPublication()
        low_stock = (params.get("lowStock") or ["false"])[-1].lower() in ("1", "true")
        limit = clamp_limit(int(params["limit"][-1]) if params.get("limit") and params["limit"][-1].isdigit() else None)
        offset = decode_cursor((params.get("cursor") or [None])[-1])
        rows, total = q.admin_product_ids(self.s, f, publication=publication, low_stock=low_stock, limit=limit, offset=offset)
        return ListProductsOut.of(ListProductsOut.of({"data": [self._admin_out(i) for i in rows[:limit]], "page": page_info(limit, offset, len(rows), total)}))

    def get_product(self, product_id: str) -> ProductAdminOut:
        return self._admin_out(product_id)

    def create_product(self, dto: ProductCreate) -> ProductAdminOut:
        brand, category = self._brand(dto.brand_id), self._category(dto.category_id)
        if self.repo.sku_taken(dto.sku):
            raise SkuTaken(details=[{"field": "sku", "code": "TAKEN", "message": dto.sku}])
        mrp = dto.mrp_paise if dto.mrp_paise is not None else dto.selling_paise
        if mrp < dto.selling_paise:
            raise InvalidPrice(details=[{"field": "mrpPaise", "code": "LT_SELLING", "message": "mrpPaise >= sellingPaise"}])
        product = Product(
            id=new_id("product"), sku=dto.sku, slug=self._unique_slug(Product, slugify(dto.name)), name=dto.name.strip(), brand_id=brand.id,
            category_id=category.id, model_number=dto.model_number, mpn=dto.mpn, description=dto.description, use_case=dto.use_case,
            selling_paise=dto.selling_paise, mrp_paise=mrp, cost_paise=dto.cost_paise,
            gst_rate_percent=Decimal(str(dto.gst_rate_percent)) if dto.gst_rate_percent is not None else None, hsn=dto.hsn,
            publication="draft", best_seller=dto.best_seller, pre_order=dto.pre_order, pre_order_expected_on=dto.pre_order_expected_on,
            replacement_window_days=dto.replacement_window_days, weight_grams=dto.weight_grams, length_cm=dto.length_cm, width_cm=dto.width_cm, height_cm=dto.height_cm, compliance_notes=dto.compliance_notes, version=1,
        )
        self.repo.add_flush(product)
        self._write_specs(product, category, dto.specs)
        self._attach_images(product.id, dto.images)
        self._set_related(product.id, dto.related_product_ids)
        self.repo.add(InventoryLevel(product_id=product.id, on_hand=dto.opening_stock, reserved=0, threshold=dto.stock_threshold))
        if dto.opening_stock > 0:  # stock is only ever created through the ledger
            self.repo.add(StockLedger(id=new_id("ledger"), product_id=product.id, type="receipt", delta=dto.opening_stock, balance_after=dto.opening_stock, reason="opening_stock", actor_type="staff", actor_id=self.ctx.staff.id, request_id=self.ctx.request_id))
        self.repo.flush()
        self._refresh_search_text(product)
        self.audit.record(self.ctx, module="catalogue", action="product.created", entity_type="product", entity_id=product.id, entity_ref=product.sku, after=_snap(product, PRODUCT_AUDIT_FIELDS))
        self.repo.flush()
        return self._admin_out(product.id)

    def update_product(self, product_id: str, dto: ProductUpdate, if_match: str | None) -> ProductAdminOut:
        product = self._load_product(product_id)
        check_version(if_match, product.version)
        before = _snap(product, PRODUCT_AUDIT_FIELDS)
        data = dto.model_dump(exclude_unset=True)
        if "sku" in data and data["sku"].lower() != product.sku.lower():
            if self.repo.sku_taken(data["sku"], exclude_id=product.id):
                raise SkuTaken(details=[{"field": "sku", "code": "TAKEN", "message": data["sku"]}])
            product.sku = data["sku"]
        if "brand_id" in data:
            product.brand_id = self._brand(data["brand_id"]).id
        category = self.repo.get_category(product.category_id)
        category_changed = False
        if "category_id" in data and data["category_id"] != product.category_id:
            category = self._category(data["category_id"])
            product.category_id = category.id
            category_changed = True
        if "name" in data and data["name"].strip() != product.name:
            old = product.slug
            product.name = data["name"].strip()
            new_slug = self._unique_slug(Product, slugify(product.name), exclude_id=product.id)
            if new_slug != old:
                self.repo.retire_slug(old, product.id, new_slug)
                product.slug = new_slug
        for f in ("model_number", "mpn", "description", "use_case", "hsn", "compliance_notes", "pre_order_expected_on", "replacement_window_days", "best_seller", "pre_order", "cost_paise", "weight_grams", "length_cm", "width_cm", "height_cm"):
            if f in data:
                setattr(product, f, data[f])
        if "gst_rate_percent" in data:
            product.gst_rate_percent = Decimal(str(data["gst_rate_percent"])) if data["gst_rate_percent"] is not None else None
        selling = data.get("selling_paise", product.selling_paise)
        mrp = data.get("mrp_paise", product.mrp_paise)
        if "selling_paise" in data and "mrp_paise" not in data and mrp < selling:
            mrp = selling  # keep invariant when only the selling price is raised
        if mrp < selling:
            raise InvalidPrice(details=[{"field": "mrpPaise", "code": "LT_SELLING", "message": "mrpPaise >= sellingPaise"}])
        product.selling_paise, product.mrp_paise = selling, mrp
        if "specs" in data and data["specs"] is not None:
            self._write_specs(product, category, data["specs"])
            product.needs_review = False
        elif category_changed:
            # Existing specs belong to the old category's template: keep values that still map, flag the rest for review.
            keys = {f.key for f in self._fields_for(category)}
            self.repo.delete_specs(product.id, keep_keys=keys)
            product.needs_review = True
        product.version += 1
        self.repo.flush()
        self._refresh_search_text(product)
        self.audit.record(self.ctx, module="catalogue", action="product.updated", entity_type="product", entity_id=product.id, entity_ref=product.sku, before=before, after=_snap(product, PRODUCT_AUDIT_FIELDS))
        self.repo.flush()
        return self._admin_out(product.id)

    def start_sale(self, product_id: str) -> ProductAdminOut:
        product = self._load_product(product_id)
        if product.publication == "on_sale":
            raise AlreadyOnSale()
        readiness = self._readiness(product)
        if not readiness["canStartSale"]:
            raise NotReady(details=[{"field": m, "code": "MISSING", "message": f"{m} is required to start sale"} for m in readiness["missing"]])
        before = product.publication
        product.publication, product.version = "on_sale", product.version + 1
        product.published_at = product.published_at or datetime.now(timezone.utc)
        self.audit.record(self.ctx, module="catalogue", action="product.sale_started", entity_type="product", entity_id=product.id, entity_ref=product.sku, before={"publication": before}, after={"publication": "on_sale"})
        self.repo.flush()
        refresh_alert(self.s, product.id)  # a product that goes on sale already low needs its alert
        return self._admin_out(product.id)

    def stop_sale(self, product_id: str) -> ProductAdminOut:
        product = self._load_product(product_id)
        if product.publication != "on_sale":
            raise NotOnSale()
        product.publication, product.version = "stopped", product.version + 1
        self.audit.record(self.ctx, module="catalogue", action="product.sale_stopped", entity_type="product", entity_id=product.id, entity_ref=product.sku, before={"publication": "on_sale"}, after={"publication": "stopped"})
        self.repo.flush()
        refresh_alert(self.s, product.id)  # nothing to restock for a product that is no longer sold
        return self._admin_out(product.id)

    def delete_product(self, product_id: str) -> None:
        product = self._load_product(product_id)
        in_use = product.publication != "draft" or self.repo.has_deals(product_id)
        if in_use:
            raise ProductInUse()
        self.audit.record(self.ctx, module="catalogue", action="product.deleted", entity_type="product", entity_id=product.id, entity_ref=product.sku, before=_snap(product, PRODUCT_AUDIT_FIELDS))
        self.repo.delete_ledger(product_id)
        self.repo.delete(product)
        self.repo.flush()

    def add_image(self, product_id: str, dto: ProductImageIn) -> ProductAdminOut:
        product = self._load_product(product_id)
        self._attach_images(product_id, [dto])
        self.audit.record(self.ctx, module="catalogue", action="product.image_added", entity_type="product", entity_id=product_id, entity_ref=product.sku, after={"url": dto.url, "mediaId": dto.media_id})
        return ProductAdminOut.of(ProductAdminOut.of(self._admin_out(product_id)))

    def reorder_images(self, product_id: str, ordered: list[str]) -> ProductAdminOut:
        product = self._load_product(product_id)
        current = self.repo.image_media_ids(product_id)
        if sorted(current) != sorted(ordered):
            raise InvalidOrder()
        for i, mid in enumerate(ordered):
            self.repo.set_image_position(product_id, mid, i)
        self.audit.record(self.ctx, module="catalogue", action="product.images_reordered", entity_type="product", entity_id=product_id, entity_ref=product.sku, after={"order": ordered})
        return ProductAdminOut.of(ProductAdminOut.of(self._admin_out(product_id)))

    def remove_image(self, product_id: str, media_id: str) -> ProductAdminOut:
        product = self._load_product(product_id)
        removed = self.repo.remove_image(product_id, media_id)
        if not removed:
            raise ImageNotFound()
        first = self.repo.first_image(product_id)
        if first and not self.repo.image_count(product_id, primary_only=True):
            first.is_primary = True
        if product.publication == "on_sale" and first is None:
            raise ImageRequired()
        self.audit.record(self.ctx, module="catalogue", action="product.image_removed", entity_type="product", entity_id=product_id, entity_ref=product.sku, before={"mediaId": media_id})
        return ProductAdminOut.of(ProductAdminOut.of(self._admin_out(product_id)))

    def set_related(self, product_id: str, ids: list[str]) -> ProductAdminOut:
        product = self._load_product(product_id)
        self._set_related(product_id, ids)
        self.audit.record(self.ctx, module="catalogue", action="product.related_set", entity_type="product", entity_id=product_id, entity_ref=product.sku, after={"relatedProductIds": ids})
        return ProductAdminOut.of(ProductAdminOut.of(self._admin_out(product_id)))

    def set_popular_order(self, ordered_ids: list[str]) -> list[str]:
        """Manual override for the homepage 'Popular products' (FR-003). Empty list clears the override."""
        ids = list(dict.fromkeys(ordered_ids))
        found = self.repo.existing_product_ids(ids, on_sale_only=True)
        missing = [i for i in ids if i not in found]
        if missing:
            raise InvalidProducts(details=[{"field": "orderedProductIds", "code": "NOT_ON_SALE", "message": m} for m in missing])
        self.repo.set_popular_order(ids)
        self.audit.record(self.ctx, module="storefront", action="popular.override_set", entity_type="storefront", entity_id="popular_products", after={"orderedProductIds": ids})
        return ids

    # ═════════════════════════ categories ═════════════════════════
    def _subtree(self, cat: Category) -> list[Category]:
        return self.repo.subtree(cat.path)

    def _recompute_visibility(self, root: Category) -> None:
        parent_visible = True
        if root.parent_id:
            parent = self.repo.get_category(root.parent_id)
            parent_visible = parent.visible if parent else True
        by_id: dict[str, bool] = {}
        for node in self._subtree(root):
            pv = parent_visible if node.id == root.id else by_id.get(node.parent_id, True)
            node.visible = bool(node.enabled and pv)
            by_id[node.id] = node.visible

    def _category_out(self, cat_id: str):
        tree = CatalogueService(self.s).categories_tree(include_hidden=True)

        def find(nodes):
            for n in nodes:
                if n.id == cat_id:
                    return n
                hit = find(n.children)
                if hit:
                    return hit

        return find(tree)

    def list_categories(self):
        return CatalogueService(self.s).categories_tree(include_hidden=True)

    def create_category(self, dto: CategoryCreate):
        parent = self._category(dto.parent_id) if dto.parent_id else None
        sibling_max = self.repo.max_sort_order(dto.parent_id)
        cid = new_id("category")
        cat = Category(
            id=cid, parent_id=dto.parent_id, name=dto.name.strip(), slug=self._unique_slug(Category, slugify(dto.name)), image_url=dto.image_url,
            path=(parent.path if parent else "/") + cid + "/", sort_order=dto.sort_order if dto.sort_order is not None else (sibling_max or 0) + 1,
            enabled=True, visible=parent.visible if parent else True, show_on_home=dto.show_on_home, description=dto.description, version=1,
        )
        self.repo.add(cat)
        self.repo.flush()
        self.audit.record(self.ctx, module="catalogue", action="category.created", entity_type="category", entity_id=cid, entity_ref=cat.slug, after=_snap(cat, ["name", "slug", "parent_id", "sort_order", "enabled"]))
        return self._category_out(cid)

    def update_category(self, category_id: str, dto: CategoryUpdate, if_match: str | None):
        cat = self.repo.get_category(category_id)
        if not cat:
            raise CategoryRecordNotFound()
        check_version(if_match, cat.version)
        before = _snap(cat, ["name", "parent_id", "enabled", "show_on_home", "version"])
        data = dto.model_dump(exclude_unset=True)
        if "name" in data:
            cat.name = data["name"].strip()  # slug stays stable so links keep working
        for f in ("image_url", "show_on_home", "description"):
            if f in data:
                setattr(cat, f, data[f])
        moved = "parent_id" in data and data["parent_id"] != cat.parent_id
        if moved:
            new_parent = self._category(data["parent_id"]) if data["parent_id"] else None
            if new_parent and (new_parent.id == cat.id or new_parent.path.startswith(cat.path)):
                raise InvalidMove()
            old_path = cat.path
            new_path = (new_parent.path if new_parent else "/") + cat.id + "/"
            for node in self._subtree(cat):
                node.path = new_path + node.path[len(old_path):]
            cat.parent_id = data["parent_id"]
        if "enabled" in data:
            cat.enabled = data["enabled"]
        if moved or "enabled" in data:
            self._recompute_visibility(cat)
        cat.version += 1
        self.repo.flush()
        self.audit.record(self.ctx, module="catalogue", action="category.updated", entity_type="category", entity_id=cat.id, entity_ref=cat.slug, before=before, after=_snap(cat, ["name", "parent_id", "enabled", "show_on_home", "version"]))
        return self._category_out(cat.id)

    def delete_category(self, category_id: str) -> None:
        cat = self.repo.get_category(category_id)
        if not cat:
            raise CategoryRecordNotFound()
        has_children = self.repo.count_children(category_id)
        has_products = self.repo.count_products_in_category(category_id)
        if has_children or has_products:
            raise CategoryNotEmpty(details=[{"field": "category", "code": "CHILDREN" if has_children else "products", "message": str(has_children or has_products)}])
        self.audit.record(self.ctx, module="catalogue", action="category.deleted", entity_type="category", entity_id=cat.id, entity_ref=cat.slug, before=_snap(cat, ["name", "slug", "parent_id"]))
        self.repo.delete(cat)
        self.repo.flush()

    def reorder_categories(self, dto: CategoryOrderIn) -> None:
        siblings = self.repo.sibling_ids(dto.parent_id)
        if sorted(siblings) != sorted(dto.ordered_ids):
            raise InvalidOrder("orderedIds must list exactly the categories under this parent.")
        for i, cid in enumerate(dto.ordered_ids):
            self.repo.bump_sort_order(cid, i)
        self.audit.record(self.ctx, module="catalogue", action="category.reordered", entity_type="category", entity_id=dto.parent_id, after={"orderedIds": dto.ordered_ids})

    def set_spec_fields(self, category_id: str, fields: list[SpecFieldIn], if_match: str | None):
        cat = self.repo.get_category(category_id)
        if not cat:
            raise CategoryRecordNotFound()
        check_version(if_match, cat.version)
        keys = [f.key for f in fields]
        if len(set(keys)) != len(keys):
            raise DuplicateSpecKey()
        existing = self.repo.spec_fields_of(category_id)
        new_required = False
        for i, f in enumerate(fields):
            row = existing.get(f.key)
            if row:
                if row.type != f.type:
                    in_use = self.repo.count_spec_values(row.id)
                    if in_use:
                        raise SpecTypeInUse(f"'{f.key}' has values on products; its type cannot change.", details=[{"field": f.key, "code": "TYPE_LOCKED", "message": row.type}])
                row.label, row.type, row.unit, row.required, row.filterable, row.sort_order = f.label, f.type, f.unit, f.required, f.filterable, f.sort_order or i
                if row.required != f.required and f.required:
                    new_required = True
            else:
                self.repo.add(CategorySpecField(id=new_id("spec_field"), category_id=category_id, key=f.key, label=f.label, type=f.type, unit=f.unit, required=f.required, filterable=f.filterable, sort_order=f.sort_order or i))
                new_required = new_required or f.required
        for key, row in existing.items():
            if key not in keys:
                self.repo.delete(row)
        if new_required:
            self.repo.flag_subtree_for_review(cat.path)
        cat.version += 1
        self.repo.flush()
        self.audit.record(self.ctx, module="catalogue", action="category.spec_fields_set", entity_type="category", entity_id=cat.id, entity_ref=cat.slug, after={"fields": keys})
        return self._category_out(category_id)

    # ═════════════════════════ brands ═════════════════════════
    def create_brand(self, dto: BrandCreate) -> Brand:
        brand = Brand(id=new_id("brand"), name=dto.name.strip(), slug=self._unique_slug(Brand, slugify(dto.name)), enabled=True, version=1)
        self.repo.add(brand)
        self.repo.flush()
        self.audit.record(self.ctx, module="catalogue", action="brand.created", entity_type="brand", entity_id=brand.id, entity_ref=brand.name, after={"name": brand.name})
        return brand

    def update_brand(self, brand_id: str, dto: BrandUpdate, if_match: str | None) -> Brand:
        brand = self.repo.get_brand(brand_id)
        if not brand:
            raise BrandRecordNotFound()
        check_version(if_match, brand.version)
        before = {"name": brand.name, "enabled": brand.enabled}
        data = dto.model_dump(exclude_unset=True)
        if "name" in data:
            brand.name = data["name"].strip()
        if "enabled" in data:
            brand.enabled = data["enabled"]
        brand.version += 1
        self.repo.flush()
        # brand name is part of the search haystack of its products
        for p in self.repo.products_of_brand(brand.id):
            self._refresh_search_text(p)
        self.audit.record(self.ctx, module="catalogue", action="brand.updated", entity_type="brand", entity_id=brand.id, entity_ref=brand.name, before=before, after={"name": brand.name, "enabled": brand.enabled})
        return brand

    def delete_brand(self, brand_id: str) -> None:
        brand = self.repo.get_brand(brand_id)
        if not brand:
            raise BrandRecordNotFound()
        if self.repo.count_products_of_brand(brand_id):
            raise BrandInUse()
        self.audit.record(self.ctx, module="catalogue", action="brand.deleted", entity_type="brand", entity_id=brand.id, entity_ref=brand.name, before={"name": brand.name})
        self.repo.delete(brand)
        self.repo.flush()
