"""Database access for the shopping assistant (ORM): conversations, chat messages, the knowledge snapshot and sync jobs."""
from __future__ import annotations

from contextlib import AbstractContextManager
from datetime import date, datetime
from typing import Any

from sqlalchemy import Float, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from schemas.catalogue_schema import Category, Product, ProductSpec
from schemas.support_schema import ChatConversation, ChatMessage, KnowledgeItem, KnowledgeSyncItem, KnowledgeSyncJob, SupportTicket
from modules.catalogue.catalogue_repo import priced_cte
from utils.query_util import date_range


class AssistantRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def savepoint(self) -> AbstractContextManager:
        """`with repo.savepoint():` — a failure inside rolls back only this block."""
        return self.s.begin_nested()

    def flush(self) -> None:
        self.s.flush()

    # ── conversations ──
    def add_conversation(self, conv: ChatConversation) -> ChatConversation:
        self.s.add(conv)
        self.s.flush()
        return conv

    def get_conversation(self, conversation_id: str, lock: bool = False) -> ChatConversation | None:
        stmt = select(ChatConversation).where(ChatConversation.id == conversation_id)
        return self.s.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()

    def add_message(self, msg: ChatMessage) -> ChatMessage:
        self.s.add(msg)
        self.s.flush()
        return msg

    def messages(self, conversation_id: str) -> list[ChatMessage]:
        return list(self.s.execute(select(ChatMessage).where(ChatMessage.conversation_id == conversation_id).order_by(ChatMessage.seq)).scalars())

    def first_user_message(self, conversation_id: str) -> str | None:
        stmt = select(ChatMessage.text).where(ChatMessage.conversation_id == conversation_id, ChatMessage.role == "user").order_by(ChatMessage.seq).limit(1)
        return self.s.execute(stmt).scalar_one_or_none()

    def get_ticket(self, ticket_id: str) -> SupportTicket | None:
        return self.s.get(SupportTicket, ticket_id)

    def chat_export_rows(self, start: date, end: date, limit: int) -> list[tuple[ChatMessage, ChatConversation, str | None]]:
        stmt = (
            select(ChatMessage, ChatConversation, SupportTicket.reference).join(ChatConversation, ChatConversation.id == ChatMessage.conversation_id)
            .outerjoin(SupportTicket, SupportTicket.id == ChatConversation.ticket_id).where(*date_range(ChatMessage.created_at, start, end)).order_by(ChatMessage.created_at, ChatMessage.seq).limit(limit)
        )
        return [(m, c, ref) for m, c, ref in self.s.execute(stmt).all()]

    # ── knowledge snapshot ──
    def knowledge_items(self) -> list[KnowledgeItem]:
        return list(self.s.execute(select(KnowledgeItem)).scalars())

    def knowledge_count(self) -> int:
        return self.s.execute(select(func.count()).select_from(KnowledgeItem)).scalar_one()

    def get_knowledge_item(self, product_id: str) -> KnowledgeItem | None:
        return self.s.get(KnowledgeItem, product_id)

    def add_knowledge_item(self, item: KnowledgeItem) -> None:
        self.s.add(item)
        self.s.flush()

    def delete_knowledge_item(self, item: KnowledgeItem) -> None:
        self.s.delete(item)
        self.s.flush()

    def search_knowledge_by_embedding(
        self,
        embedding: list[float],
        limit: int = 8,
        max_distance: float | None = None,
    ) -> list[KnowledgeItem]:
        """Top knowledge items ordered by pgvector cosine distance (`<=>`)."""
        distance = KnowledgeItem.embedding.op("<=>", return_type=Float)(embedding)
        stmt = select(KnowledgeItem).where(KnowledgeItem.embedding.is_not(None))
        if max_distance is not None:
            stmt = stmt.where(distance <= max_distance)
        stmt = stmt.order_by(distance.asc()).limit(limit)
        return list(self.s.execute(stmt).scalars())

    # ── what the catalogue offers today (read only) ──
    def saleable_products(self) -> list[Any]:
        priced = priced_cte(True)
        return list(self.s.execute(select(priced.c.id, priced.c.sku, priced.c.name, priced.c.brand_name, priced.c.category_path).order_by(priced.c.id)).all())

    def product_details(self, ids: list[str]) -> dict[str, Any]:
        rows = self.s.execute(select(Product.id, Product.description, Product.use_case, Product.model_number).where(Product.id.in_(ids))).all()
        return {r.id: r for r in rows}

    def spec_rows(self, ids: list[str]) -> list[Any]:
        return list(self.s.execute(select(ProductSpec.product_id, ProductSpec.label, ProductSpec.value_text).where(ProductSpec.product_id.in_(ids)).order_by(ProductSpec.product_id, ProductSpec.sort_order, ProductSpec.spec_key)).all())

    def category_names(self) -> dict[str, str]:
        return {c.id: c.name for c in self.s.execute(select(Category.id, Category.name)).all()}

    # ── sync jobs ──
    def last_job(self) -> KnowledgeSyncJob | None:
        return self.s.execute(select(KnowledgeSyncJob).order_by(KnowledgeSyncJob.created_at.desc()).limit(1)).scalar_one_or_none()

    def last_completed_job(self) -> KnowledgeSyncJob | None:
        return self.s.execute(select(KnowledgeSyncJob).where(KnowledgeSyncJob.status == "completed").order_by(KnowledgeSyncJob.finished_at.desc()).limit(1)).scalar_one_or_none()

    def active_job(self) -> KnowledgeSyncJob | None:
        return self.s.execute(select(KnowledgeSyncJob).where(KnowledgeSyncJob.status.in_(("queued", "running")))).scalar_one_or_none()

    def has_active_job(self) -> bool:
        return self.s.execute(select(KnowledgeSyncJob.id).where(KnowledgeSyncJob.status.in_(("queued", "running")))).first() is not None

    def get_job(self, job_id: str, lock: bool = False) -> KnowledgeSyncJob | None:
        if lock:
            return self.s.execute(select(KnowledgeSyncJob).where(KnowledgeSyncJob.id == job_id).with_for_update()).scalar_one_or_none()
        return self.s.get(KnowledgeSyncJob, job_id)

    def jobs_page(self, limit: int, offset: int) -> list[KnowledgeSyncJob]:
        stmt = select(KnowledgeSyncJob).order_by(KnowledgeSyncJob.created_at.desc(), KnowledgeSyncJob.id.desc()).offset(offset).limit(limit + 1)
        return list(self.s.execute(stmt).scalars())

    def add_job(self, job: KnowledgeSyncJob) -> bool:
        """Insert in a savepoint; False if another job is already active (the one-active-job index refused it)."""
        try:
            with self.s.begin_nested():
                self.s.add(job)
                self.s.flush()
        except IntegrityError:
            return False
        return True

    def add_job_item(self, item: KnowledgeSyncItem) -> None:
        self.s.add(item)

    def job_items(self, job_id: str) -> list[KnowledgeSyncItem]:
        return list(self.s.execute(select(KnowledgeSyncItem).where(KnowledgeSyncItem.job_id == job_id).order_by(KnowledgeSyncItem.name)).scalars())

    def unfinished_items(self, job_id: str) -> list[KnowledgeSyncItem]:
        return list(self.s.execute(select(KnowledgeSyncItem).where(KnowledgeSyncItem.job_id == job_id, KnowledgeSyncItem.result != "indexed")).scalars())

    def pending_items(self, job_id: str) -> list[KnowledgeSyncItem]:
        return list(self.s.execute(select(KnowledgeSyncItem).where(KnowledgeSyncItem.job_id == job_id, KnowledgeSyncItem.result == "pending").order_by(KnowledgeSyncItem.id)).scalars())

    def stale_running_jobs(self, cutoff: datetime) -> list[KnowledgeSyncJob]:
        stmt = select(KnowledgeSyncJob).where(KnowledgeSyncJob.status == "running", KnowledgeSyncJob.started_at < cutoff).with_for_update(skip_locked=True)
        return list(self.s.execute(stmt).scalars())

    def queued_job_ids(self) -> list[str]:
        return list(self.s.execute(select(KnowledgeSyncJob.id).where(KnowledgeSyncJob.status == "queued").order_by(KnowledgeSyncJob.created_at)).scalars())
