"""M08 tables: assistant conversations, support tickets, and the catalogue knowledge snapshot the assistant answers from."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import UserDefinedType

from schemas.base_schema import Base
from schemas.catalogue_schema import TZ


class ChatConversation(Base):
    __tablename__ = "chat_conversations"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id", ondelete="SET NULL"))
    guest_token_hash: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="open")  # open | handed_off
    ticket_id: Mapped[str | None] = mapped_column(Text)
    context: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)  # what the assistant has learnt so far (category, budget, ...)
    message_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    last_activity_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        CheckConstraint("status IN ('open','handed_off')", name="status_valid"),
        Index("uq_chat_guest_token", "guest_token_hash", unique=True, postgresql_where=text("guest_token_hash IS NOT NULL")),
        Index("ix_chat_customer", "customer_id", "last_activity_at"),
    )


class ChatMessage(Base):
    """Retained for audit. Staff reach a transcript only through the ticket it is linked to."""

    __tablename__ = "chat_messages"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("chat_conversations.id", ondelete="CASCADE"), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)  # user | assistant
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="text")  # text | clarify | recommend | no_answer | handoff
    text: Mapped[str] = mapped_column(Text, nullable=False)
    product_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.clock_timestamp())

    __table_args__ = (
        CheckConstraint("role IN ('user','assistant')", name="role_valid"),
        UniqueConstraint("conversation_id", "seq", name="uq_chat_messages_conversation_seq"),
    )


class SupportTicket(Base):
    __tablename__ = "support_tickets"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    reference: Mapped[str] = mapped_column(Text, nullable=False, unique=True)  # TKT-####
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(ForeignKey("chat_conversations.id", ondelete="SET NULL"))
    order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    source: Mapped[str] = mapped_column(Text, nullable=False)  # assistant | order
    category: Mapped[str] = mapped_column(Text, nullable=False, default="other")
    subject: Mapped[str] = mapped_column(Text, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(Text, nullable=False, default="new")  # new | resolved
    assigned_to: Mapped[str | None] = mapped_column(Text)
    assigned_name: Mapped[str | None] = mapped_column(Text)
    resolution_note: Mapped[str | None] = mapped_column(Text)
    resolved_by: Mapped[str | None] = mapped_column(Text)  # staff id
    resolved_by_name: Mapped[str | None] = mapped_column(Text)
    resolved_at: Mapped[datetime | None] = mapped_column(TZ)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __table_args__ = (
        CheckConstraint("status IN ('new','resolved')", name="status_valid"),
        CheckConstraint("source IN ('assistant','order')", name="source_valid"),
        CheckConstraint("category IN ('order_help','product_question','payment','shipping','replacement','account','other')", name="category_valid"),
        Index("ix_tickets_status_created", "status", "created_at"),
        Index("ix_tickets_customer", "customer_id", "created_at"),
        Index("ix_tickets_assigned", "assigned_to", "status"),
    )


class TicketNote(Base):
    """Internal notes: never shown to the customer."""

    __tablename__ = "ticket_notes"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    ticket_id: Mapped[str] = mapped_column(ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False)
    staff_id: Mapped[str] = mapped_column(Text, nullable=False)
    staff_name: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="note")  # note | resolution | reopened
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.clock_timestamp())

    __table_args__ = (Index("ix_ticket_notes_ticket", "ticket_id", "created_at"),)


class Vector(UserDefinedType):
    """PostgreSQL `pgvector` column (`vector(dim)`) without requiring an external Python package."""

    cache_ok = True

    def __init__(self, dim: int = 1024) -> None:
        self.dim = dim

    def get_col_spec(self, **kw: Any) -> str:
        return f"vector({self.dim})"

    def bind_processor(self, dialect: Any):
        def process(value: Any) -> str | None:
            if value is None or isinstance(value, str):
                return value
            return "[" + ",".join(f"{float(x):.8g}" for x in value) + "]"

        return process

    def result_processor(self, dialect: Any, coltype: Any):
        def process(value: Any) -> Any:
            if value is None or isinstance(value, list):
                return value
            s = str(value).strip()
            if s.startswith("[") and s.endswith("]"):
                inner = s[1:-1].strip()
                return [float(x) for x in inner.split(",")] if inner else []
            return value

        return process


class KnowledgeItem(Base):
    """The assistant's snapshot of one saleable product: descriptive facts + optional 1024-dim embedding. Price and stock are always read live."""

    __tablename__ = "knowledge_items"
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    sku: Mapped[str] = mapped_column(Text, nullable=False)
    fields: Mapped[dict] = mapped_column(JSONB, nullable=False)  # name, brand, category, useCase, description, model, specs
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024), nullable=True)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    sync_job_id: Mapped[str | None] = mapped_column(Text)
    indexed_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())

    __table_args__ = (
        Index("ix_knowledge_items_embedding_hnsw", "embedding", postgresql_using="hnsw", postgresql_ops={"embedding": "vector_cosine_ops"}),
    )


class KnowledgeSyncJob(Base):
    __tablename__ = "knowledge_sync_jobs"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="queued")  # queued | running | completed | failed
    catalogue_version: Mapped[str] = mapped_column(Text, nullable=False)
    requested_by: Mapped[str | None] = mapped_column(Text)
    retry_of: Mapped[str | None] = mapped_column(Text)
    new_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    removed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    indexed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(TZ)
    finished_at: Mapped[datetime | None] = mapped_column(TZ)

    __table_args__ = (
        CheckConstraint("status IN ('queued','running','completed','failed')", name="status_valid"),
        Index("uq_knowledge_one_active_job", text("(1)"), unique=True, postgresql_where=text("status IN ('queued','running')")),  # at most one sync at a time
        Index("ix_knowledge_jobs_created", "created_at"),
    )


class KnowledgeSyncItem(Base):
    __tablename__ = "knowledge_sync_items"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("knowledge_sync_jobs.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[str] = mapped_column(Text, nullable=False)
    sku: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    change_type: Mapped[str] = mapped_column(Text, nullable=False)  # new | updated | removed
    changed_fields: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    payload: Mapped[dict | None] = mapped_column(JSONB)  # exactly what will be indexed, so a job always applies the version that was previewed
    result: Mapped[str] = mapped_column(Text, nullable=False, default="pending")  # pending | indexed | failed
    error: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        CheckConstraint("change_type IN ('new','updated','removed')", name="change_valid"),
        CheckConstraint("result IN ('pending','indexed','failed')", name="result_valid"),
        UniqueConstraint("job_id", "product_id", name="uq_knowledge_items_job_product"),
        Index("ix_knowledge_sync_items_job", "job_id", "result"),
    )
