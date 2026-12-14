"""object storage: evidence photos keep a storage key instead of bytes

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa

revision = '0013'
down_revision = '0012'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('replacement_evidence', sa.Column('storage_key', sa.Text(), nullable=True))
    op.alter_column('replacement_evidence', 'data', existing_type=sa.LargeBinary(), nullable=True)


def downgrade() -> None:
    op.alter_column('replacement_evidence', 'data', existing_type=sa.LargeBinary(), nullable=False)
    op.drop_column('replacement_evidence', 'storage_key')
