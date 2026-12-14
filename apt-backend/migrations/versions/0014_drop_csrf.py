"""drop the unused CSRF hash from sessions (the API uses bearer tokens, nothing checks it)

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

revision = '0014'
down_revision = '0013'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column('sessions', 'csrf_hash')


def downgrade() -> None:
    op.add_column('sessions', sa.Column('csrf_hash', sa.Text(), nullable=False, server_default=''))
    op.alter_column('sessions', 'csrf_hash', server_default=None)
