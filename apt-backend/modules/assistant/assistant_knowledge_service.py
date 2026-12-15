"""The assistant's knowledge: a snapshot of saleable products, rebuilt only when an admin runs a sync (FR-057).

The snapshot holds descriptive facts (name, brand, category path, use case, description, model, specifications). Price and stock are
never stored in it: the assistant reads them live, so it cannot quote a stale price or promise stock that is gone. A sync first shows
what is New, Updated or Removed; the job then applies exactly the version that was previewed.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

from sqlalchemy.orm import Session

from config import AppConfig
from clients.bedrock_client import BedrockClientFactory
from clients.db_client import UnitOfWork
from utils.id_util import new_id
from schemas.support_schema import KnowledgeItem, KnowledgeSyncItem, KnowledgeSyncJob
from modules.assistant.assistant_repo import AssistantRepo
from modules.assistant.assistant_exceptions import CatalogueChanged, JobNotFailed, JobNotFound, NothingToSync, SyncRunning
from modules.assistant.assistant_dto import PreviewOut

FIELD_KEYS = ("name", "brand", "category", "useCase", "description", "model", "specs")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def load_facts(session: Session) -> dict[str, dict[str, Any]]:
    """Every product a customer can buy today, as knowledge facts."""
    repo = AssistantRepo(session)
    rows = repo.saleable_products()
    if not rows:
        return {}
    ids = [r.id for r in rows]
    names = repo.category_names()
    extra = repo.product_details(ids)
    specs: dict[str, list[dict[str, str]]] = {}
    for r in repo.spec_rows(ids):
        specs.setdefault(r.product_id, []).append({"label": r.label, "value": r.value_text})
    facts = {}
    for r in rows:
        e = extra[r.id]
        facts[r.id] = {"sku": r.sku, "fields": {
            "name": r.name, "brand": r.brand_name, "category": [names[c] for c in r.category_path.strip("/").split("/") if c in names], "useCase": e.use_case or "",
            "description": e.description or "", "model": e.model_number or "", "specs": specs.get(r.id, []),
        }}
    return facts


def content_hash(fields: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(fields, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def compute_changes(session: Session, facts: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    known = {k.product_id: k for k in AssistantRepo(session).knowledge_items()}
    changes = []
    for pid, f in facts.items():
        k = known.get(pid)
        if k is None:
            changes.append({"productId": pid, "sku": f["sku"], "name": f["fields"]["name"], "changeType": "new", "changedFields": list(FIELD_KEYS), "payload": f})
        elif k.content_hash != content_hash(f["fields"]):
            changed = [key for key in FIELD_KEYS if k.fields.get(key) != f["fields"].get(key)]
            changes.append({"productId": pid, "sku": f["sku"], "name": f["fields"]["name"], "changeType": "updated", "changedFields": changed, "payload": f})
    for pid, k in known.items():
        if pid not in facts:
            changes.append({"productId": pid, "sku": k.sku, "name": k.fields.get("name", k.sku), "changeType": "removed", "changedFields": [], "payload": None})
    return changes


def catalogue_version(session: Session, facts: dict[str, dict[str, Any]], changes: list[dict[str, Any]]) -> str:
    """Identifies the catalogue as the sync would see it. It changes whenever anything a sync would apply changes."""
    parts = sorted([f"{pid}:{content_hash(f['fields'])}" for pid, f in facts.items()] + [f"-{c['productId']}" for c in changes if c["changeType"] == "removed"])
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:24]


class KnowledgeIndexer(Protocol):
    """Where the knowledge lives. `local` is a database table; an external search or vector service is another adapter."""

    def index(self, session: Session, product_id: str, sku: str, fields: dict[str, Any], content_hash: str, job_id: str) -> None: ...

    def remove(self, session: Session, product_id: str) -> None: ...


class LocalIndexer:
    def _upsert(self, session: Session, product_id: str, sku: str, fields: dict[str, Any], content_hash: str, job_id: str, embedding: list[float] | None) -> None:
        repo = AssistantRepo(session)
        item = repo.get_knowledge_item(product_id)
        if item is None:
            repo.add_knowledge_item(KnowledgeItem(product_id=product_id, sku=sku, fields=fields, embedding=embedding, content_hash=content_hash, sync_job_id=job_id))
        else:
            item.sku, item.fields, item.content_hash, item.sync_job_id, item.indexed_at = sku, fields, content_hash, job_id, utcnow()
            if embedding is not None:
                item.embedding = embedding
            repo.flush()

    def index(self, session: Session, product_id: str, sku: str, fields: dict[str, Any], content_hash: str, job_id: str) -> None:
        self._upsert(session, product_id, sku, fields, content_hash, job_id, None)

    def remove(self, session: Session, product_id: str) -> None:
        repo = AssistantRepo(session)
        item = repo.get_knowledge_item(product_id)
        if item is not None:
            repo.delete_knowledge_item(item)


def embedding_text(sku: str, fields: dict[str, Any]) -> str:
    """Canonical descriptive product text embedded by Titan Embeddings V2 (no price or stock)."""
    categories = " > ".join(fields.get("category") or [])
    specs = "; ".join(f"{spec['label']}: {spec['value']}" for spec in (fields.get("specs") or []) if spec.get("label") and spec.get("value"))
    parts = [
        f"Name: {fields.get('name', '')}",
        f"Brand: {fields.get('brand', '')}",
        f"SKU: {sku}",
        f"Model: {fields.get('model', '')}" if fields.get("model") else "",
        f"Category: {categories}" if categories else "",
        f"Use case: {fields.get('useCase', '')}" if fields.get("useCase") else "",
        f"Description: {fields.get('description', '')}" if fields.get("description") else "",
        f"Specifications: {specs}" if specs else "",
    ]
    return "\n".join(p for p in parts if p)


class PgVectorIndexer(LocalIndexer):
    """Stores product knowledge in PostgreSQL with a 1024-dim Titan V2 embedding in `knowledge_items.embedding`."""

    def index(self, session: Session, product_id: str, sku: str, fields: dict[str, Any], content_hash: str, job_id: str) -> None:
        cfg = AppConfig.get()
        vector = BedrockClientFactory.create().embed(embedding_text(sku, fields), dimensions=cfg.bedrock_embed_dimensions)
        self._upsert(session, product_id, sku, fields, content_hash, job_id, vector)


class KnowledgeIndexerFactory:
    _registry = {"local": lambda: LocalIndexer(), "pgvector": lambda: PgVectorIndexer()}

    @classmethod
    def create(cls) -> KnowledgeIndexer:
        key = AppConfig.get().knowledge_indexer.lower()
        if key not in cls._registry:
            raise RuntimeError(f"Unknown KNOWLEDGE_INDEXER '{key}'. Use one of: {', '.join(cls._registry)}.")
        return cls._registry[key]()

    @classmethod
    def register(cls, key: str, creator) -> None:
        cls._registry[key] = creator

    @classmethod
    def unregister(cls, key: str) -> None:
        cls._registry.pop(key, None)


def job_view(job: KnowledgeSyncJob, session: Session | None = None, *, with_items: bool = False) -> dict[str, Any]:
    view = {
        "id": job.id, "status": job.status, "catalogueVersion": job.catalogue_version, "retryOf": job.retry_of, "error": job.error,
        "counts": {"new": job.new_count, "updated": job.updated_count, "removed": job.removed_count, "indexed": job.indexed_count, "failed": job.failed_count},
        "createdAt": job.created_at, "startedAt": job.started_at, "finishedAt": job.finished_at,
    }
    if session is not None:
        rows = AssistantRepo(session).job_items(job.id)
        view["progress"] = {"total": len(rows), "done": sum(1 for r in rows if r.result != "pending")}
        if with_items:
            view["items"] = [{"productId": r.product_id, "sku": r.sku, "name": r.name, "changeType": r.change_type, "changedFields": r.changed_fields, "result": r.result, "error": r.error} for r in rows]
    return view


class KnowledgeSyncService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = AssistantRepo(session)

    def last_job(self) -> KnowledgeSyncJob | None:
        return self.repo.last_job()

    def preview(self) -> PreviewOut:
        facts = load_facts(self.s)
        changes = compute_changes(self.s, facts)
        last = self.repo.last_completed_job()
        active = self.repo.active_job()
        counts = {t: sum(1 for c in changes if c["changeType"] == t) for t in ("new", "updated", "removed")}
        return PreviewOut.of({
            "catalogueVersion": catalogue_version(self.s, facts, changes), "counts": counts, "upToDate": not changes, "snapshotSize": self.repo.knowledge_count(),
            "saleableProducts": len(facts), "items": [{k: v for k, v in c.items() if k != "payload"} for c in changes], "lastCompletedSync": job_view(last) if last else None,
            "activeJob": job_view(active, self.s) if active else None,
        })

    def _check_free(self) -> None:
        if self.repo.has_active_job():
            raise SyncRunning()

    def create_job(self, expected_version: str, requested_by: str | None) -> KnowledgeSyncJob:
        self._check_free()
        facts = load_facts(self.s)
        changes = compute_changes(self.s, facts)
        if catalogue_version(self.s, facts, changes) != expected_version:
            raise CatalogueChanged()
        if not changes:
            raise NothingToSync()
        job = KnowledgeSyncJob(
            id=new_id("knowledge_job"), status="queued", catalogue_version=expected_version, requested_by=requested_by,
            new_count=sum(c["changeType"] == "new" for c in changes), updated_count=sum(c["changeType"] == "updated" for c in changes), removed_count=sum(c["changeType"] == "removed" for c in changes),
        )
        if not self.repo.add_job(job):
            raise SyncRunning()
        for c in changes:
            self.repo.add_job_item(KnowledgeSyncItem(id=new_id("knowledge_item"), job_id=job.id, product_id=c["productId"], sku=c["sku"], name=c["name"], change_type=c["changeType"], changed_fields=c["changedFields"], payload=c["payload"]))
        self.repo.flush()
        return job

    def retry(self, job_id: str, requested_by: str | None) -> KnowledgeSyncJob:
        """Re-index only what the failed job did not finish."""
        old = self.repo.get_job(job_id)
        if old is None:
            raise JobNotFound()
        if old.status != "failed":
            raise JobNotFailed()
        self._check_free()
        todo = self.repo.unfinished_items(old.id)
        job = KnowledgeSyncJob(
            id=new_id("knowledge_job"), status="queued", catalogue_version=old.catalogue_version, requested_by=requested_by, retry_of=old.id,
            new_count=sum(i.change_type == "new" for i in todo), updated_count=sum(i.change_type == "updated" for i in todo), removed_count=sum(i.change_type == "removed" for i in todo),
        )
        if not self.repo.add_job(job):
            raise SyncRunning()
        for i in todo:
            self.repo.add_job_item(KnowledgeSyncItem(id=new_id("knowledge_item"), job_id=job.id, product_id=i.product_id, sku=i.sku, name=i.name, change_type=i.change_type, changed_fields=i.changed_fields, payload=i.payload))
        self.repo.flush()
        return job


def process_job(job_id: str) -> str:
    """Run a queued job (called after the request returns, or by `python -m cli run-knowledge-sync`). Returns the final status."""
    with UnitOfWork() as uow:
        job = AssistantRepo(uow.session).get_job(job_id, lock=True)
        if job is None or job.status != "queued":
            return job.status if job else "missing"
        job.status, job.started_at = "running", utcnow()
    with UnitOfWork() as uow:
        repo = AssistantRepo(uow.session)
        s = uow.session
        job = repo.get_job(job_id)
        indexer = KnowledgeIndexerFactory.create()
        indexed = failed = 0
        for item in repo.pending_items(job_id):
            try:
                with repo.savepoint():
                    if item.change_type == "removed":
                        indexer.remove(s, item.product_id)
                    else:
                        indexer.index(s, item.product_id, item.sku, item.payload["fields"], content_hash(item.payload["fields"]), job_id)
                item.result, item.error = "indexed", None
                indexed += 1
            except Exception as exc:  # one bad item must not stop the rest; it is retried later
                item.result, item.error = "failed", str(exc)[:300]
                failed += 1
        job.indexed_count, job.failed_count, job.finished_at = indexed, failed, utcnow()
        job.status = "failed" if failed else "completed"
        if failed:
            job.error = f"{failed} item(s) could not be indexed."
        return job.status


def fail_stale_jobs() -> int:
    """A job stuck in `running` (the process died) would block every later sync: mark it failed so it can be retried."""
    cutoff = utcnow() - timedelta(minutes=AppConfig.get().knowledge_stale_job_minutes)
    with UnitOfWork() as uow:
        stale = AssistantRepo(uow.session).stale_running_jobs(cutoff)
        for job in stale:
            job.status, job.finished_at, job.error = "failed", utcnow(), "Interrupted before it finished."
        return len(stale)


def run_queued_jobs() -> int:
    fail_stale_jobs()
    with UnitOfWork() as uow:
        ids = AssistantRepo(uow.session).queued_job_ids()
    for job_id in ids:
        process_job(job_id)
    return len(ids)


def build_initial_snapshot(session: Session) -> int:
    """Development and first-run helper: index every saleable product at once, recorded as a completed job."""
    facts = load_facts(session)
    changes = compute_changes(session, facts)
    if not changes:
        return 0
    job = KnowledgeSyncJob(id=new_id("knowledge_job"), status="completed", catalogue_version=catalogue_version(session, facts, changes), new_count=len(changes), indexed_count=len(changes), started_at=utcnow(), finished_at=utcnow())
    repo = AssistantRepo(session)
    repo.add_job(job)
    indexer = KnowledgeIndexerFactory.create()
    for c in changes:
        if c["changeType"] == "removed":
            indexer.remove(session, c["productId"])
        else:
            indexer.index(session, c["productId"], c["sku"], c["payload"]["fields"], content_hash(c["payload"]["fields"]), job.id)
        repo.add_job_item(KnowledgeSyncItem(id=new_id("knowledge_item"), job_id=job.id, product_id=c["productId"], sku=c["sku"], name=c["name"], change_type=c["changeType"], changed_fields=c["changedFields"], payload=None, result="indexed"))
    repo.flush()
    return len(changes)
