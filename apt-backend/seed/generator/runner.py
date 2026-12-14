"""One run of the generator: safety check, plan, write in a single transaction, validate, commit, report."""
from __future__ import annotations

import logging
import os
import secrets
import time
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import not_, select, text, update
from sqlalchemy.orm import Session

from clients.db_client import UnitOfWork
from clients.shipping_client import RateCardCarrier, ShippingSettingsService
from clients.storage_client import get_storage
from config import AppConfig
from modules.order.order_invoice_service import ist_today
from schemas import auth_schema as au, catalogue_schema as cs
from utils.password_util import get_hasher, password_problems

from seed.generator import accounts, catalogue, commerce, engagement
from seed.generator.config import DEFAULT_PROFILE, DEFAULT_RANDOM_SEED, IMAGE_PREFIX, MANIFEST_KEY, PROFILES, SeedConfig, like_seed
from seed.generator.people_fixtures import PERSONAS
from seed.generator.persist import Writer
from seed.generator.reset import reset
from seed.generator.safety import SeedRefused, check_environment
from seed.generator.validate import validate

log = logging.getLogger("aeroparthub.seed")
PASSWORD_ENV = "SEED_ACCOUNT_PASSWORD"


def _allow_long_statements(session: Session) -> None:
    """Bulk inserts and whole-dataset checks can outlast the request timeout. Applies to this transaction only."""
    session.execute(text("SET LOCAL statement_timeout = 0"))


class SeedError(Exception):
    """The run failed and was rolled back."""


@dataclass
class Existing:
    """Names and slugs already taken by rows the generator does not own."""

    categories: dict = field(default_factory=dict)  # (parent id or "", lower name) -> (id, path)
    category_slugs: set = field(default_factory=set)
    brands: dict = field(default_factory=dict)  # lower name -> id
    brand_slugs: set = field(default_factory=set)

    @classmethod
    def load(cls, session: Session) -> "Existing":
        out = cls()
        for c in session.execute(select(cs.Category).where(not_(like_seed(cs.Category.id)))).scalars():
            out.categories[(c.parent_id or "", c.name.lower())] = (c.id, c.path)
            out.category_slugs.add(c.slug)
        for b in session.execute(select(cs.Brand).where(not_(like_seed(cs.Brand.id)))).scalars():
            out.brands[b.name.lower()] = b.id
            out.brand_slugs.add(b.slug)
        return out


@dataclass
class Report:
    action: str
    target: str
    profile: str = ""
    random_seed: int = 0
    reference_date: str = ""
    seconds: float = 0.0
    generated: dict = field(default_factory=dict)
    inserted: dict = field(default_factory=dict)
    updated: dict = field(default_factory=dict)
    removed: dict = field(default_factory=dict)
    validation: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    accounts: list = field(default_factory=list)  # (email, role)
    password: str | None = None
    password_note: str = ""
    scenarios: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(r["passed"] for r in self.validation)

    def text(self) -> str:
        lines = [f"Seed {self.action}", f"  target         {self.target}"]
        if self.profile:
            lines += [f"  profile        {self.profile}", f"  random seed    {self.random_seed}", f"  reference date {self.reference_date}"]
        lines.append(f"  duration       {self.seconds:.1f}s")
        if self.generated:
            lines += ["", f"  {'entity':<28}{'generated':>11}{'inserted':>11}{'skipped':>11}"]
            for name in sorted(self.generated):
                made, new = self.generated[name], self.inserted.get(name, 0)
                skipped = "-" if self.action == "dry-run" else made - new
                lines.append(f"  {name:<28}{made:>11}{new if self.action != 'dry-run' else '-':>11}{skipped:>11}")
        for name, count in sorted(self.updated.items()):
            lines.append(f"  updated {name}: {count}")
        if self.removed:
            lines += ["", "  removed:"] + [f"    {name:<28}{count:>9}" for name, count in sorted(self.removed.items())]
        if self.validation:
            passed = sum(r["passed"] for r in self.validation)
            lines += ["", f"  validation     {passed}/{len(self.validation)} rules passed"]
            lines += [f"    FAILED: {r['rule']} ({r['failures']}, e.g. {r['examples']})" for r in self.validation if not r["passed"]]
        if self.warnings:
            lines += ["", "  warnings:"] + [f"    - {w}" for w in self.warnings]
        if self.accounts:
            lines += ["", "  test accounts (development and staging only):"] + [f"    {email:<40}{role}" for email, role in self.accounts]
            lines.append(f"    password: {self.password}" if self.password else f"    password: {self.password_note}")
        return "\n".join(lines)


def build_config(session: Session, profile: str | None, random_seed: int | None, reference_date: date | None) -> SeedConfig:
    """Anything not given comes from the loaded dataset, so a plain re-run reproduces it; on an empty database, from the defaults."""
    loaded = session.get(cs.SiteSetting, MANIFEST_KEY)
    last = loaded.value if loaded else {}
    if not profile and last.get("profile") == "stress":
        raise SeedError("The stress profile runs only when it is named: add --profile stress.")
    name = profile or last.get("profile", DEFAULT_PROFILE)
    seed_value = random_seed if random_seed is not None else last.get("randomSeed", DEFAULT_RANDOM_SEED)
    day = reference_date or (date.fromisoformat(last["referenceDate"]) if last else ist_today())
    cfg = SeedConfig(PROFILES[name], seed_value, day)
    if last and last != cfg.manifest():
        raise SeedError(
            f"A different dataset is already loaded (profile {last['profile']}, random seed {last['randomSeed']}, reference date {last['referenceDate']}, generator {last['generatorVersion']}). "
            "Run `python -m cli seed --reset --confirm-target <database>` first, or repeat the original options."
        )
    return cfg


def generate(session: Session, cfg: SeedConfig, writer: Writer, password_hash: str) -> tuple[catalogue.Catalogue, accounts.Accounts, commerce.Totals]:
    """Plan the whole dataset and hand every row to `writer`, parents before children. Reads the session, never writes to it itself."""
    settings = AppConfig.get()
    cat = catalogue.build(cfg, Existing.load(session))
    people = accounts.build(cfg, settings)
    shipping = ShippingSettingsService(session).get()
    # the rate card is used directly: a configured courier integration must never be called while seeding
    ctx = commerce.Context(cfg, settings, cat, people, commerce.coupons(cfg, cat), RateCardCarrier(shipping), shipping["volumetricDivisor"])
    staff_id, _name = people.staff_of("owner_admin")

    totals = commerce.Totals()  # first pass: what the order history implies for stock, ratings and coupons
    for _ in commerce.plan_orders(ctx, totals):
        pass
    for _ in commerce.unverified_reviews(ctx, totals):
        pass
    restock = list(engagement.restock_rows(ctx, totals))

    for model, rows in ((cs.MediaAsset, cat.media_rows), (cs.Category, cat.category_rows), (cs.Brand, cat.brand_rows), (cs.CategorySpecField, cat.spec_field_rows)):
        for row in rows:
            writer.add(model, row)
    writer.add_all(accounts.rows(cfg, people, password_hash))
    writer.add_all(commerce.coupon_rows(cfg, ctx.coupons, totals.coupon_uses, staff_id))
    for rec in cat.products:
        writer.add_all(catalogue.product_rows(cfg, cat, rec, tuple(totals.ratings.get(rec.index, (0, 0))), totals.sold_30d.get(rec.index, 0),
                                              engagement.stock_on_hand(rec, totals), totals.reserved.get(rec.index, 0)))
    writer.add_all(catalogue.related_rows(cat))
    writer.add_all(catalogue.deal_rows(cfg, cat, staff_id))
    again = commerce.Totals()
    writer.add_all(commerce.plan_orders(ctx, again))
    writer.add_all(commerce.unverified_reviews(ctx, again))
    writer.add_all(engagement.shopping_rows(ctx))
    writer.add_all(engagement.quote_rows(ctx))
    writer.add_all(engagement.ticket_rows(ctx))
    writer.add_all(restock)
    writer.add_all(engagement.ledger_rows(ctx, totals))
    writer.add(cs.SiteSetting, {"key": MANIFEST_KEY, "value": cfg.manifest(), "updated_at": cfg.now})
    writer.flush()
    return cat, people, totals


def _password(report: Report) -> tuple[str, bool]:
    given = os.environ.get(PASSWORD_ENV, "")
    if given:
        if password_problems(given):
            raise SeedError(f"{PASSWORD_ENV} does not meet the password rules (8+ characters, an uppercase letter, a digit and a special character).")
        return given, True
    return f"Sd!{secrets.token_urlsafe(9)}7", False


def run(*, profile: str | None = None, random_seed: int | None = None, reference_date: date | None = None, dry_run: bool = False,
        confirm_target: str | None = None, allow_r2_upload: bool = False) -> Report:
    settings = AppConfig.get()
    target = check_environment(settings, confirm_target=confirm_target, allow_r2_upload=allow_r2_upload)
    started = time.monotonic()
    report = Report("dry-run" if dry_run else "run", str(target))
    password, chosen = _password(report)
    with UnitOfWork() as uow:
        session = uow.session
        _allow_long_statements(session)
        cfg = build_config(session, profile, random_seed, reference_date)
        report.profile, report.random_seed, report.reference_date = cfg.profile.name, cfg.random_seed, cfg.reference_date.isoformat()
        log.info("seed %s: profile=%s random_seed=%s reference_date=%s %s", report.action, report.profile, report.random_seed, report.reference_date, target)
        writer = Writer(None if dry_run else session)
        cat, people, totals = generate(session, cfg, writer, "" if dry_run else get_hasher().hash(password))
        report.generated, report.inserted, report.scenarios = dict(writer.generated), dict(writer.inserted), totals.scenarios
        if cat.reused_categories or cat.reused_brands:
            report.warnings.append(f"reused {cat.reused_categories} categories and {cat.reused_brands} brands that already existed; they were not changed and keep their own spec fields")
        if not dry_run:
            new_accounts = writer.inserted.get("staff_members", 0) + writer.inserted.get("customers", 0)
            if chosen:
                hashed = get_hasher().hash(password)
                for model in (au.Customer, au.StaffMember):
                    changed = session.execute(update(model).where(like_seed(model.id), model.password_hash.is_not(None)).values(password_hash=hashed)).rowcount
                    if changed and not new_accounts:
                        report.updated[f"{model.__tablename__} passwords"] = changed
                report.password_note = f"the value of {PASSWORD_ENV}"
            elif new_accounts:
                report.password = password
            else:
                report.password_note = f"unchanged since the accounts were created (set {PASSWORD_ENV} and run again to change it)"
            report.accounts = [(f"seed.{key}@{people.customers[0].email.split('@')[1]}", f"customer: {purpose}") for key, _name, purpose in PERSONAS[: cfg.profile.customers]]
            report.accounts += [(email, f"staff: {role}") for _id, role, email, _name in people.staff]
            report.validation = validate(session)
            if not report.ok:
                report.seconds = time.monotonic() - started
                log.error("seed validation failed; rolling back\n%s", report.text())
                raise SeedError("Validation failed; nothing was written.\n" + report.text())
            storage = get_storage()
            for key, (render, content_type, _w, _h) in cat.image_files.items():
                storage.put(f"{IMAGE_PREFIX}/{key}", render(), content_type, private=False)
    report.seconds = time.monotonic() - started
    log.info("seed %s finished in %.1fs: %s rows inserted", report.action, report.seconds, sum(report.inserted.values()))
    return report


def run_validate(*, confirm_target: str | None = None) -> Report:
    target = check_environment(AppConfig.get(), confirm_target=confirm_target, allow_r2_upload=True)
    started = time.monotonic()
    with UnitOfWork() as uow:
        _allow_long_statements(uow.session)
        loaded = uow.session.get(cs.SiteSetting, MANIFEST_KEY)
        if not loaded:
            raise SeedError("No seeded dataset is loaded here.")
        value = loaded.value
        report = Report("validation", str(target), value["profile"], value["randomSeed"], value["referenceDate"], validation=validate(uow.session))
    report.seconds = time.monotonic() - started
    return report


def run_reset(*, confirm_target: str | None = None, purge_dependents: bool = False, allow_r2_upload: bool = False) -> Report:
    target = check_environment(AppConfig.get(), confirm_target=confirm_target, destructive=True, allow_r2_upload=allow_r2_upload)
    started = time.monotonic()
    with UnitOfWork() as uow:
        _allow_long_statements(uow.session)
        report = Report("reset", str(target), removed=reset(uow.session, purge_dependents=purge_dependents))
    get_storage().delete_prefix(IMAGE_PREFIX, private=False)
    report.seconds = time.monotonic() - started
    log.info("seed reset removed %s rows from %s", sum(report.removed.values()), target)
    return report


__all__ = ["run", "run_validate", "run_reset", "generate", "build_config", "Report", "SeedError", "SeedRefused"]
