"""Product bulk upload (FR-064), in two steps and then a commit:

1. Upload a CSV: every row is checked exactly as if it were created by hand (a dry run that is rolled back), and the errors are reported per row.
2. Upload a ZIP of images: files are matched to rows by filename; files nobody asked for and rows whose image is missing are reported as warnings.
3. Commit: each valid row becomes a draft product (start the sale separately); a row that fails does not stop the others.

Images go to object storage (R2 in production, a local folder in development) under `products/imports/<import id>/`; the database keeps the key.
"""
from __future__ import annotations

import csv
import io
import re
import shutil
import zipfile
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from clients.storage_client import get_storage
from config import AppConfig
from utils.id_util import new_id
from utils.security_util import AdminContext
from schemas.inventory_schema import ProductImport
from modules.audit.audit_service import AuditService
from modules.catalogue import catalogue_repo as q
from modules.catalogue.catalogue_admin_service import AdminCatalogueService
from modules.order.order_replacement_service import sniff_image
from modules.order.order_workflow_service import utcnow
from modules.catalogue.catalogue_dto import ProductCreate
from modules.catalogue.catalogue_exceptions import EmptyFile, ImportCommitted, ImportNotFound, InvalidFile, MissingColumns, TooManyRows, ZipTooLarge
from utils.exceptions import AppException
from modules.catalogue.catalogue_dto import PreviewOut
from modules.catalogue.catalogue_dto import ImagesOut

APP_ROOT = Path(__file__).resolve().parents[3]
COLUMNS = ["name", "sku", "brand", "category", "sellingPaise", "mrpPaise", "costPaise", "gstRatePercent", "hsn", "description", "useCase", "modelNumber", "weightGrams", "lengthCm", "widthCm", "heightCm",
           "stock", "stockThreshold", "preOrder", "expectedOn", "specs", "images"]
REQUIRED = ("name", "sku", "brand", "category", "sellingpaise")
EXAMPLE = {"name": "Example 4S 1500mAh Battery", "sku": "EXAMPLE-001", "brand": "Existing brand name", "category": "Existing category name or slug", "sellingPaise": "249000", "mrpPaise": "299000", "costPaise": "150000",
           "gstRatePercent": "18", "hsn": "8507", "description": "Short description", "useCase": "FPV racing", "modelNumber": "EX-4S-1500", "weightGrams": "180", "lengthCm": "10", "widthCm": "4", "heightCm": "3",
           "stock": "20", "stockThreshold": "5", "preOrder": "false", "expectedOn": "", "specs": "capacity=1500mAh|voltage=14.8V", "images": "EXAMPLE-001-1.jpg|EXAMPLE-001-2.jpg"}
FILENAME = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")
INT_FIELDS = {"sellingpaise": "sellingPaise", "mrppaise": "mrpPaise", "costpaise": "costPaise", "weightgrams": "weightGrams", "lengthcm": "lengthCm", "widthcm": "widthCm", "heightcm": "heightCm",
              "stock": "openingStock", "stockthreshold": "stockThreshold"}
TRUE, FALSE = {"true", "yes", "1", "y"}, {"false", "no", "0", "n", ""}


def template_csv() -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    writer.writerow([EXAMPLE[c] for c in COLUMNS])
    return out.getvalue()


def _error(field: str, message: str) -> dict[str, str]:
    return {"field": field, "message": message}


class BulkImportService:
    def __init__(self, ctx: AdminContext) -> None:
        self.ctx = ctx
        self.s: Session = ctx.uow.session

    # ── step 1: the CSV ──────────────────────────────────────────────────────
    def _lookups(self) -> tuple[dict[str, str], dict[str, list[str]]]:
        brands = {b.name.lower(): b.id for b in q.enabled_brands(self.s)}
        cats: dict[str, list[str]] = {}
        for c in q.all_categories(self.s):
            for key in (c.name.lower(), c.slug.lower()):
                cats.setdefault(key, [])
                if c.id not in cats[key]:
                    cats[key].append(c.id)
        return brands, cats

    def _row_payload(self, raw: dict[str, str], brands: dict[str, str], cats: dict[str, list[str]]) -> tuple[dict[str, Any], list[dict[str, str]], list[str]]:
        errors: list[dict[str, str]] = []
        payload: dict[str, Any] = {"name": raw.get("name", ""), "sku": raw.get("sku", "")}
        brand = raw.get("brand", "").strip().lower()
        if brand not in brands:
            errors.append(_error("brand", f"Brand '{raw.get('brand', '')}' does not exist or is disabled. Create it first."))
        else:
            payload["brandId"] = brands[brand]
        category = raw.get("category", "").strip().lower()
        matches = cats.get(category, [])
        if len(matches) != 1:
            errors.append(_error("category", f"Category '{raw.get('category', '')}' " + ("is ambiguous: use its slug." if matches else "does not exist.")))
        else:
            payload["categoryId"] = matches[0]
        for column, field in INT_FIELDS.items():
            value = raw.get(column, "").strip()
            if value:
                try:
                    payload[field] = int(value)
                except ValueError:
                    errors.append(_error(field, f"'{value}' is not a whole number."))
        if raw.get("gstratepercent", "").strip():
            try:
                payload["gstRatePercent"] = float(raw["gstratepercent"])
            except ValueError:
                errors.append(_error("gstRatePercent", f"'{raw['gstratepercent']}' is not a number."))
        for column, field in (("hsn", "hsn"), ("description", "description"), ("usecase", "useCase"), ("modelnumber", "modelNumber")):
            if raw.get(column, "").strip():
                payload[field] = raw[column].strip()
        flag = raw.get("preorder", "").strip().lower()
        if flag in TRUE | FALSE:
            payload["preOrder"] = flag in TRUE
        else:
            errors.append(_error("preOrder", "Use true or false."))
        if raw.get("expectedon", "").strip():
            try:
                payload["preOrderExpectedOn"] = date.fromisoformat(raw["expectedon"].strip()).isoformat()
            except ValueError:
                errors.append(_error("expectedOn", "Use a date like 2026-12-31."))
        specs: dict[str, str] = {}
        for part in filter(None, (p.strip() for p in raw.get("specs", "").split("|"))):
            key, sep, value = part.partition("=")
            if not sep or not key.strip():
                errors.append(_error("specs", f"'{part}' should look like key=value."))
            else:
                specs[key.strip()] = value.strip()
        payload["specs"] = specs
        names = [n.strip() for n in raw.get("images", "").split("|") if n.strip()]
        if len(names) > 5:
            errors.append(_error("images", "A product can have at most 5 images."))
        for n in names:
            if not FILENAME.match(n) or not n.lower().endswith(IMAGE_EXT):
                errors.append(_error("images", f"'{n}' is not a valid image filename (letters, numbers, . _ - and .jpg .png .webp)."))
        return payload, errors, names

    def _dry_run(self, payload: dict[str, Any]) -> list[dict[str, str]]:
        """Run the real create inside a savepoint that is always rolled back: the same rules as adding the product by hand."""
        try:
            dto = ProductCreate.model_validate(payload)
        except ValidationError as exc:
            return [_error(".".join(str(p) for p in e["loc"]) or "row", e["msg"]) for e in exc.errors()]
        savepoint = self.s.begin_nested()
        try:
            AdminCatalogueService(self.ctx).create_product(dto)
            return []
        except AppException as exc:
            details = exc.details or [{"field": "row", "message": exc.message}]
            return [_error(d.get("field", "row"), d.get("message") or exc.message) for d in details]
        finally:
            savepoint.rollback()

    def preview(self, raw: bytes) -> PreviewOut:
        cfg = AppConfig.get()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise InvalidFile("The file must be a UTF-8 CSV.")
        reader = csv.DictReader(io.StringIO(text))
        headers = [h.strip() for h in (reader.fieldnames or [])]
        lower = [h.lower() for h in headers]
        missing = [c for c in REQUIRED if c not in lower]
        if missing:
            raise MissingColumns("The file is missing required columns: " + ", ".join(missing) + ". Download the template for the exact layout.")
        known = {c.lower() for c in COLUMNS}
        warnings = [{"type": "unknown_column", "column": h} for h in headers if h.lower() not in known]
        brands, cats = self._lookups()
        rows, seen = [], set()
        for line, record in enumerate(reader, start=2):
            normal = {(k or "").strip().lower(): (v or "").strip() for k, v in record.items()}
            if not any(normal.values()):
                continue
            if len(rows) >= cfg.import_max_rows:
                raise TooManyRows(f"At most {cfg.import_max_rows} products per upload.")
            payload, errors, names = self._row_payload(normal, brands, cats)
            sku = normal.get("sku", "").lower()
            if sku and sku in seen:
                errors.append(_error("sku", f"SKU '{normal['sku']}' appears more than once in this file."))
            seen.add(sku)
            if not errors:
                errors = self._dry_run(payload)
            rows.append({"line": line, "sku": normal.get("sku", ""), "name": normal.get("name", ""), "ok": not errors, "errors": errors, "payload": payload, "imageNames": names})
        if not rows:
            raise EmptyFile()
        imp = ProductImport(id=new_id("product_import"), rows=rows, images={}, warnings=warnings, created_by=self.ctx.staff.id)
        q.add_import(self.s, imp)
        return PreviewOut.of(self.view(imp))

    # ── step 2: the images ───────────────────────────────────────────────────
    def _get(self, import_id: str, lock: bool = False) -> ProductImport:
        imp = q.get_import(self.s, import_id, lock)
        if imp is None:
            raise ImportNotFound()
        return imp

    def attach_images(self, import_id: str, data: bytes) -> ImagesOut:
        cfg = AppConfig.get()
        imp = self._get(import_id, lock=True)
        if imp.status != "previewed":
            raise ImportCommitted()
        if not zipfile.is_zipfile(io.BytesIO(data)):
            raise InvalidFile()
        found: dict[str, tuple[str, bytes]] = {}
        skipped: list[dict[str, str]] = []
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = [i for i in zf.infolist() if not i.is_dir()]
            if len(infos) > 2000 or sum(i.file_size for i in infos) > cfg.import_zip_max_bytes * 2:
                raise ZipTooLarge()
            for info in infos:
                name = PurePosixPath(info.filename.replace("\\", "/")).name  # folders inside the zip are ignored; the name alone matters
                if "__MACOSX" in info.filename or name.startswith("."):
                    continue
                if not FILENAME.match(name):
                    skipped.append({"type": "unsafe_filename", "file": name[:100]})
                    continue
                if info.file_size > cfg.import_image_max_bytes:
                    skipped.append({"type": "image_too_large", "file": name})
                    continue
                with zf.open(info) as handle:
                    blob = handle.read(cfg.import_image_max_bytes + 1)
                if len(blob) > cfg.import_image_max_bytes or sniff_image(blob) is None:
                    skipped.append({"type": "not_an_image", "file": name})
                    continue
                found[name.lower()] = (name, blob)
        storage = get_storage()
        storage.delete_prefix(f"products/imports/{import_id}")  # a second upload replaces the first
        stored = {}
        for key, (name, blob) in found.items():
            object_key = f"products/imports/{import_id}/{name}"
            storage.put(object_key, blob, sniff_image(blob) or "application/octet-stream")  # public bucket, served through the CDN
            stored[key] = object_key  # the database keeps the key; the API turns it into a CDN URL
        imp.images = stored
        wanted = {n.lower() for r in imp.rows for n in r["imageNames"]}
        warnings = [w for w in imp.warnings if w["type"] == "unknown_column"] + skipped
        warnings += [{"type": "missing_image", "line": r["line"], "sku": r["sku"], "file": n} for r in imp.rows for n in r["imageNames"] if n.lower() not in stored]
        warnings += [{"type": "unmatched_image", "file": found[k][0]} for k in sorted(found) if k not in wanted]
        imp.warnings = warnings
        self.s.flush()
        return ImagesOut.of({**self.view(imp), "matchedImages": len(wanted & set(stored)), "imagesInZip": len(found)})

    # ── step 3: commit ───────────────────────────────────────────────────────
    def commit(self, import_id: str) -> tuple[dict[str, Any], bool]:
        imp = self._get(import_id, lock=True)
        if imp.status == "committed":
            return {**self.view(imp), "result": imp.result}, False
        service = AdminCatalogueService(self.ctx)
        results = []
        for row in imp.rows:
            base = {"line": row["line"], "sku": row["sku"], "name": row["name"]}
            if not row["ok"]:
                results.append({**base, "status": "skipped", "errors": row["errors"]})
                continue
            images = [{"url": imp.images[n.lower()], "alt": row["name"]} for n in row["imageNames"] if n.lower() in imp.images]
            try:
                dto = ProductCreate.model_validate({**row["payload"], "images": images})
                with self.s.begin_nested():
                    product = service.create_product(dto)
                results.append({**base, "status": "created", "productId": product.id})
            except (AppException, ValidationError) as exc:
                message = exc.message if isinstance(exc, AppException) else "; ".join(e["msg"] for e in exc.errors())
                results.append({**base, "status": "failed", "errors": [_error("row", message)]})
        created = sum(r["status"] == "created" for r in results)
        imp.status, imp.committed_at = "committed", utcnow()
        imp.result = {"created": created, "failed": sum(r["status"] == "failed" for r in results), "skipped": sum(r["status"] == "skipped" for r in results), "rows": results}
        AuditService(self.s).record(self.ctx, module="catalogue", action="product.import_committed", entity_type="product_import", entity_id=imp.id, after={k: v for k, v in imp.result.items() if k != "rows"})
        self.s.flush()
        return {**self.view(imp), "result": imp.result}, True

    def view(self, imp: ProductImport) -> dict[str, Any]:
        valid = sum(1 for r in imp.rows if r["ok"])
        return {
            "importId": imp.id, "status": imp.status, "counts": {"rows": len(imp.rows), "valid": valid, "invalid": len(imp.rows) - valid},
            "rows": [{"line": r["line"], "sku": r["sku"], "name": r["name"], "status": "ok" if r["ok"] else "error", "errors": r["errors"], "imageNames": r["imageNames"]} for r in imp.rows],
            "warnings": imp.warnings, "imagesUploaded": len(imp.images), "createdAt": imp.created_at,
        }

