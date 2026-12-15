"""enable pgvector and store 1024-dim Titan embeddings on knowledge_items

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

from schemas.support_schema import Vector

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column("knowledge_items", sa.Column("embedding", Vector(1024), nullable=True))
    op.create_index(
        "ix_knowledge_items_embedding_hnsw",
        "knowledge_items",
        ["embedding"],
        unique=False,
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_knowledge_items_embedding_hnsw", table_name="knowledge_items")
    op.drop_column("knowledge_items", "embedding")
